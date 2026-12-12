"""Block references. Complex arrays have a final axis [I, Q] of int16 codes."""
import numpy as np


def round_even(value, divisor):
    """Exact signed nearest rounding, including negative ties."""
    q, r = divmod(int(value), int(divisor))
    return q + int(2*r > divisor or (2*r == divisor and q % 2))


def narrow(value, shift, bits):
    limit = 1 << (bits - 1)
    return min(limit-1, max(-limit, round_even(value, 1 << shift)))


def pack(i, q):
    if not (-32768 <= i <= 32767 and -32768 <= q <= 32767):
        raise ValueError("I/Q code outside signed 16 bits")
    return (int(i) & 65535) | ((int(q) & 65535) << 16)


def output_words(y):
    """Serialize one antenna group per beat, time first."""
    for t in range(y.shape[1]):
        for base in range(0, 16, 4):
            yield sum(pack(*y[base+j, t]) << (32*j) for j in range(4))


def monitor(samples):
    """Input pairs have 36 fractional bits, prior to DAC quantization."""
    y, power, clips = [], [], 0
    for i, q in samples:
        clips += int(any(v < (-32768 << 21) or v > (32767 << 21) for v in (i, q)))
        a, b = narrow(i, 21, 16), narrow(q, 21, 16)
        y.append((a, b))
        power.append(a*a + b*b)
    return y, (round_even(sum(power), len(power)), max(power), clips)


def validate(s, w, h, g):
    if s.ndim != 3 or s.shape[2] != 2:
        raise ValueError("S must have shape (L,N,2)")
    l, n, _ = s.shape
    if not (1 <= l <= 4 and 1 <= n <= 1024):
        raise ValueError("invalid active stream count or block length")
    if w.shape != (16, l, 2) or h.shape != (17,) or g.shape != (16, 2):
        raise ValueError("invalid coefficient shape")
    if any(a.dtype != np.int16 for a in (s, w, h, g)):
        raise TypeError("expected signed int16 codes")


def fixed(s, w, h, g):
    """Return DAC codes [16,2N,2] and unsigned [mean,peak,count] per antenna."""
    validate(s, w, h, g)
    l, n, _ = s.shape
    taps = h.tolist() + h[-2::-1].tolist()
    streams = s.tolist()
    outputs, stats = [], []
    for weights, (gi, gq) in zip(w.tolist(), g.tolist()):
        u = [(0, 0)] * (2*n)
        for t in range(n):
            i = q = 0
            for lane in range(l):
                a, b = weights[lane]
                c, d = streams[lane][t]
                i += a*c - b*d
                q += a*d + b*c
            u[2*t] = narrow(i, 12, 24), narrow(q, 12, 24)
        # Direct zero-stuffed convolution, independent of hardware folding.
        calibrated = []
        for t in range(2*n):
            i = q = 0
            for k in range(min(t+1, 33)):
                a, b = u[t-k]
                i += taps[k]*a
                q += taps[k]*b
            i, q = narrow(i, 11, 32), narrow(q, 11, 32)
            calibrated.append((gi*i - gq*q, gi*q + gq*i))
        y, record = monitor(calibrated)
        outputs.append(y)
        stats.append(record)
    return np.array(outputs, dtype=np.int16), np.array(stats, dtype=np.uint32)


def floating(s, w, h, g):
    """Complex128 reference in physical units, prior to DAC rounding."""
    validate(s, w, h, g)
    def decode(a, frac):
        return (a[..., 0] + 1j*a[..., 1]) / (1 << frac)
    u = np.zeros((16, 2*s.shape[1]), dtype=np.complex128)
    u[:, ::2] = decode(w, 15) @ decode(s, 15)
    taps = np.r_[h, h[-2::-1]] / 32768
    z = np.array([np.convolve(row, taps)[:len(row)] for row in u])
    v = decode(g, 14)[:, None] * z
    return np.clip(v.real, -1, 32767/32768) + 1j*np.clip(v.imag, -1, 32767/32768)
