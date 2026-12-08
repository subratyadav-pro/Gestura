"""Unit and concurrency tests for Gestura's LatestFrameBuffer."""
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Event
import numpy as np
from core.frame_buffer import LatestFrameBuffer


def frame(value=0):
    return np.full((12, 16, 3), value, dtype=np.uint8)


class FrameBufferTests(unittest.TestCase):
    def setUp(self):
        self.b = LatestFrameBuffer()

    def test_initial_has_frame(self): self.assertFalse(self.b.has_frame())
    def test_initial_sequence(self): self.assertEqual(self.b.get_sequence(), 0)
    def test_initial_latest(self): self.assertEqual(self.b.get_latest(), (None, 0, None))

    def reject(self, value, error):
        with self.assertRaises(error): self.b.publish(value)
        self.assertEqual(self.b.get_latest(), (None, 0, None))

    def test_invalid_none(self): self.reject(None, TypeError)
    def test_invalid_list(self): self.reject([], TypeError)
    def test_invalid_empty(self): self.reject(np.empty((0, 16, 3), np.uint8), ValueError)
    def test_invalid_gray(self): self.reject(np.zeros((12, 16), np.uint8), ValueError)
    def test_invalid_channels(self): self.reject(np.zeros((12, 16, 4), np.uint8), ValueError)
    def test_invalid_dimensions(self): self.reject(np.zeros((1, 12, 16, 3), np.uint8), ValueError)
    def test_invalid_float(self): self.reject(np.zeros((12, 16, 3), np.float32), TypeError)
    def test_invalid_int(self): self.reject(np.zeros((12, 16, 3), np.int32), TypeError)

    def test_publish_first(self): self.assertEqual(self.b.publish(frame()), 1)
    def test_publish_available(self):
        self.b.publish(frame()); self.assertTrue(self.b.has_frame())
    def test_publish_sequence(self):
        self.assertEqual([self.b.publish(frame()) for _ in range(100)], list(range(1, 101)))
    def test_publish_replaces(self):
        self.b.publish(frame(1)); self.b.publish(frame(2)); self.assertTrue(np.all(self.b.get_latest()[0] == 2))
    def test_publish_timestamp(self):
        self.b.publish(frame()); t = self.b.get_latest()[2]; self.assertIsInstance(t, float)
        self.b.publish(frame()); self.assertGreaterEqual(self.b.get_latest()[2], t)

    def test_latest_shape_dtype(self):
        self.b.publish(frame()); f, s, t = self.b.get_latest(); self.assertEqual(f.shape, (12,16,3)); self.assertEqual(f.dtype, np.uint8); self.assertEqual(s, 1)
    def test_latest_repeat(self):
        self.b.publish(frame(9)); a,s,t = self.b.get_latest(); b,u,v = self.b.get_latest(); np.testing.assert_array_equal(a,b); self.assertEqual((s,t),(u,v))
    def test_new_available(self):
        self.b.publish(frame(7)); f,s,t = self.b.get_if_new(0); self.assertTrue(np.all(f==7)); self.assertEqual(s,1); self.assertIsNotNone(t)
    def test_new_same(self):
        self.b.publish(frame()); self.assertEqual(self.b.get_if_new(1),(None,1,self.b.get_latest()[2]))
    def test_new_future(self):
        self.b.publish(frame()); self.assertIsNone(self.b.get_if_new(100)[0])

    def test_sequence_negative(self):
        with self.assertRaises(ValueError): self.b.get_if_new(-1)
    def test_sequence_bool(self):
        with self.assertRaises(TypeError): self.b.get_if_new(True)
    def test_sequence_float(self):
        with self.assertRaises(TypeError): self.b.get_if_new(0.0)
    def test_sequence_string(self):
        with self.assertRaises(TypeError): self.b.get_if_new('0')
    def test_sequence_none(self):
        with self.assertRaises(TypeError): self.b.get_if_new(None)

    def test_source_isolation(self):
        f=frame(7); self.b.publish(f); f.fill(9); self.assertTrue(np.all(self.b.get_latest()[0]==7))
    def test_latest_isolation(self):
        self.b.publish(frame(7)); self.b.get_latest()[0].fill(9); self.assertTrue(np.all(self.b.get_latest()[0]==7))
    def test_new_isolation(self):
        self.b.publish(frame(7)); self.b.get_if_new(0)[0].fill(9); self.assertTrue(np.all(self.b.get_latest()[0]==7))
    def test_noncontiguous_source(self):
        f=frame(4)[:,::2,:]; self.b.publish(f); f.fill(8); self.assertTrue(np.all(self.b.get_latest()[0]==4))

    def test_clear_empty(self):
        self.b.clear(); self.assertEqual(self.b.get_latest(),(None,0,None))
    def test_clear_retains_sequence(self):
        self.b.publish(frame()); self.b.clear(); self.assertFalse(self.b.has_frame()); self.assertEqual(self.b.get_latest(),(None,1,None))
    def test_clear_new_unavailable(self):
        self.b.publish(frame()); self.b.clear(); self.assertEqual(self.b.get_if_new(0),(None,1,None))
    def test_clear_republish(self):
        self.b.publish(frame()); self.b.clear(); self.assertEqual(self.b.publish(frame(8)),2); self.assertTrue(np.all(self.b.get_if_new(1)[0]==8))

    def parallel(self, funcs):
        barrier=Barrier(len(funcs), timeout=5)
        def invoke(fn):
            barrier.wait(); return fn()
        with ThreadPoolExecutor(max_workers=len(funcs)) as pool:
            futures=[pool.submit(invoke, fn) for fn in funcs]
            return [f.result(timeout=10) for f in futures]

    def test_concurrent_publish_sequences(self):
        results=self.parallel([lambda: [self.b.publish(frame()) for _ in range(100)] for _ in range(4)])
        self.assertEqual(sorted(s for group in results for s in group),list(range(1,401)))
        self.assertEqual(self.b.get_sequence(),400)

    def test_concurrent_consistent_snapshot(self):
        def writer():
            for i in range(1,201): self.b.publish(frame(i))
        def reader():
            last=0
            for _ in range(500):
                f,s,t=self.b.get_latest(); self.assertGreaterEqual(s,last); last=s
                if f is not None: self.assertTrue(np.all(f==s)); self.assertIsNotNone(t)
        self.parallel([writer,reader,reader]); self.assertEqual(self.b.get_sequence(),200)

    def test_concurrent_get_if_new(self):
        published=Event(); read=Event()
        def writer():
            self.b.publish(frame(1)); published.set(); self.assertTrue(read.wait(5)); self.b.publish(frame(2))
        def reader():
            self.assertTrue(published.wait(5)); f,s,t=self.b.get_if_new(0); self.assertEqual(s,1); self.assertTrue(np.all(f==1)); self.assertIsNone(self.b.get_if_new(s)[0]); read.set()
        self.parallel([writer,reader]); self.assertEqual(self.b.get_if_new(1)[1],2)

    def test_concurrent_reader_isolation(self):
        self.b.publish(frame(12))
        def reader():
            for _ in range(100):
                f,_,_=self.b.get_latest(); self.assertTrue(np.all(f==12)); f.fill(255)
        self.parallel([reader]*4); self.assertTrue(np.all(self.b.get_latest()[0]==12))

    def test_concurrent_clear_publish(self):
        def writer():
            for _ in range(200): self.b.publish(frame(3))
        def clearer():
            for _ in range(200): self.b.clear()
        def reader():
            for _ in range(500):
                f,s,t=self.b.get_latest()
                if f is None: self.assertIsNone(t)
                else: self.assertTrue(np.all(f==3)); self.assertIsNotNone(t)
        self.parallel([writer,clearer,reader]); self.assertEqual(self.b.get_sequence(),200)

    def test_concurrent_final_frame_identity(self):
        def writer(value):
            return [(self.b.publish(frame(value)),value) for _ in range(100)]
        results=self.parallel([lambda v=v: writer(v) for v in (1,2,3,4)])
        expected=max(pair for group in results for pair in group)
        f,s,t=self.b.get_latest(); self.assertEqual(s,expected[0]); self.assertTrue(np.all(f==expected[1]))


if __name__ == '__main__':
    unittest.main()
