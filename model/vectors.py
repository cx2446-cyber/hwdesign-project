"""Generate or replay archived AXI payloads, all little endian."""
import hashlib
import json
from pathlib import Path
import sys
import numpy as np
from .beamformer import fixed, output_words

ROOT = Path(__file__).resolve().parents[1] / "vectors"


def generate(seed, l, n):
    rng = np.random.Generator(np.random.PCG64(seed))
    s = rng.choice([-24576,-8192,8192,24576], (n,4,2)).astype("<i2")
    w = rng.integers(-8192,8193,(16,4,2)).astype("<i2")
    h = rng.integers(-4096,4097,17).astype("<i2")
    g = rng.integers(-1024,1025,(16,2)).astype("<i2")
    g[:,0] += 16384
    return dict(s=s.tobytes(), w=w.tobytes(), h=h.tobytes(), g=g.tobytes())


def expected(data, l, n):
    def read(name, *shape):
        return np.frombuffer(data[name], "<i2").reshape(shape).astype(np.int16)
    s = read("s", n,4,2)[:,:l].transpose(1,0,2)
    y, stats = fixed(s,read("w",16,4,2)[:,:l],read("h",17),read("g",16,2))
    return dict(x=b"".join(v.to_bytes(16,"little") for v in output_words(y)),
                stat=stats.astype("<u4").tobytes())


def main(write=False):
    manifest = []
    for seed,l,n in [(6463,1,1),(6464,3,17),(6465,4,1024)]:
        folder = ROOT / str(seed)
        if write:
            folder.mkdir(parents=True,exist_ok=True)
            data = generate(seed,l,n)
        else:
            data = {k:(folder/(k+".bin")).read_bytes() for k in "swhg"}
        data.update(expected(data,l,n))
        for name, payload in data.items():
            path = folder/(name+".bin")
            if write:
                path.write_bytes(payload)
            elif path.read_bytes() != payload:
                raise ValueError(f"Mismatch in {path}")
        manifest.append(dict(seed=seed,L=l,N=n,sha256={
            k:hashlib.sha256(v).hexdigest() for k,v in data.items()}))
        print(seed, n, len(data["x"])//16, len(data["stat"])//4)
    path = ROOT/"manifest.json"
    if write:
        path.write_text(json.dumps(manifest, indent=2)+"\n")
    elif manifest != json.loads(path.read_text()):
        raise ValueError("Vector hashes changed")


if __name__ == "__main__":
    main(sys.argv[1:] == ["--generate"])
