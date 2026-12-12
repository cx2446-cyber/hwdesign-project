import unittest
import numpy as np
from model.beamformer import fixed, floating, monitor, output_words, round_even


def inputs(l=1, n=2):
    s = np.zeros((l, n, 2), np.int16)
    w = np.zeros((16, l, 2), np.int16)
    h = np.zeros(17, np.int16)
    g = np.zeros((16, 2), np.int16)
    g[:, 0] = 16384
    return s, w, h, g


class ReferenceTests(unittest.TestCase):
    def test_rounding_and_rails(self):
        self.assertEqual([round_even(v, 2) for v in (-5,-3,-1,1,3,5)], [-2,-2,0,0,2,2])
        lo, hi = -32768 << 21, 32767 << 21
        y, stats = monitor([(lo, hi), (lo-1, hi+1)])
        self.assertEqual(y, [(-32768, 32767)]*2)
        self.assertEqual(stats[2], 1)
        self.assertEqual(monitor([(lo-1, lo-1)]*2048)[1], (2**31, 2**31, 2048))

    def test_hand_vector(self):
        s, w, h, g = inputs()
        s[0, :, 0] = [16384, -8192]
        w[0, 0, 0] = h[0] = 16384
        y, stats = fixed(s, w, h, g)
        np.testing.assert_array_equal(y[0, :, 0], [4096, 0, -2048, 0])
        self.assertFalse(y[1:].any() or y[..., 1].any() or stats[1:].any())
        np.testing.assert_array_equal(stats[0], [5242880, 16777216, 0])

    def test_complex_and_group_order(self):
        s, w, h, g = inputs(n=1)
        s[0, 0, 1] = w[[3, 4, 15], 0, 1] = 16384
        h[:2] = [16384, 8192]
        y, _ = fixed(s, w, h, g)
        beats = list(output_words(y))
        self.assertEqual(beats, [0xf000 << 96, 0xf000, 0, 0xf000 << 96,
                                 0xf800 << 96, 0xf800, 0, 0xf800 << 96])
        np.testing.assert_array_equal(floating(s,w,h,g)[3], [-0.125,-0.0625])

    def test_impulse_and_reset(self):
        s,w,h,g = inputs(n=18)
        s[0,0,0] = w[0,0,0] = 16384
        h[:] = np.arange(1,18)*4
        y,_ = fixed(s,w,h,g)
        np.testing.assert_array_equal(y[0,:,0], list(range(1,18))+list(range(16,0,-1))+[0]*3)
        s.fill(0)
        self.assertFalse(fixed(s,w,h,g)[0].any())

    def test_max_block(self):
        rng = np.random.default_rng(6463)
        s,w,h,g = inputs(4,1024)
        for a in (s,w,h):
            a[:] = rng.integers(-8192,8192,size=a.shape)
        y, stats = fixed(s,w,h,g)
        self.assertEqual(y.shape, (16,2048,2))
        self.assertEqual(len(list(output_words(y))),8192)
        p = (y.astype(np.int64)**2).sum(axis=-1)
        np.testing.assert_array_equal(stats[:,0], np.rint(p.mean(axis=1)))
        np.testing.assert_array_equal(stats[:,1], p.max(axis=1))
        ref = floating(s,w,h,g)
        err = (y[...,0]+1j*y[...,1])/32768-ref
        self.assertLess(np.linalg.norm(err)/np.linalg.norm(ref),0.01)
