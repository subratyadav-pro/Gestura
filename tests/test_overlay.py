"""Regression tests for Gestura's dual-mode ScreenStatus."""
import unittest
from unittest.mock import patch
import numpy as np
from core.frame_buffer import LatestFrameBuffer
from ui.overlay import ScreenStatus


class TestScreenStatus(unittest.TestCase):
    def setUp(self):
        self.buffer = LatestFrameBuffer()
        self.frame = np.zeros((12, 16, 3), dtype=np.uint8)
        self.legacy = ScreenStatus()
        self.buffered = ScreenStatus(self.buffer)
        self.gui = {}
        for name in ('namedWindow', 'imshow', 'waitKey', 'destroyWindow'):
            p = patch('ui.overlay.cv2.' + name)
            self.gui[name] = p.start()
            self.addCleanup(p.stop)
        self.gui['waitKey'].return_value = -1

    def assert_no_gui(self):
        for mock in self.gui.values():
            mock.assert_not_called()

    def test_01_default_mode(self):
        self.assertFalse(self.legacy.is_buffered())

    def test_02_buffered_mode(self):
        self.assertTrue(self.buffered.is_buffered())

    def test_03_invalid_buffer(self):
        with self.assertRaises(TypeError):
            ScreenStatus(object())

    def test_04_initial_readiness(self):
        self.assertFalse(self.legacy.window_initialized)
        self.assertFalse(self.buffered.window_initialized)

    def test_05_legacy_initialize(self):
        self.assertTrue(self.legacy.initialize())
        self.assertTrue(self.legacy.window_initialized)
        self.gui['namedWindow'].assert_called_once()

    def test_06_buffered_initialize(self):
        self.assertTrue(self.buffered.initialize())
        self.assertTrue(self.buffered.window_initialized)
        self.assert_no_gui()

    def test_07_legacy_initialize_twice(self):
        self.assertTrue(self.legacy.initialize())
        self.assertTrue(self.legacy.initialize())
        self.gui['namedWindow'].assert_called_once()

    def test_08_buffered_initialize_twice(self):
        self.assertTrue(self.buffered.initialize())
        self.assertTrue(self.buffered.initialize())
        self.assert_no_gui()

    def test_09_legacy_display_before_init(self):
        self.assertFalse(self.legacy.show_frame(self.frame))
        self.assert_no_gui()

    def test_10_buffered_display_before_init(self):
        self.assertFalse(self.buffered.show_frame(self.frame))
        self.assertFalse(self.buffer.has_frame())
        self.assert_no_gui()

    def test_11_legacy_display(self):
        self.legacy.initialize()
        self.assertTrue(self.legacy.show_frame(self.frame))
        self.gui['imshow'].assert_called_once()
        name, frame = self.gui['imshow'].call_args.args
        self.assertEqual(name, self.legacy.window_name)
        self.assertIs(frame, self.frame)

    def test_12_buffered_display(self):
        self.buffered.initialize()
        self.assertTrue(self.buffered.show_frame(self.frame))
        frame, seq, ts = self.buffer.get_latest()
        np.testing.assert_array_equal(frame, self.frame)
        self.assertEqual(seq, 1)
        self.assertIsNotNone(ts)
        self.assert_no_gui()

    def test_13_buffered_replaces_frame(self):
        self.buffered.initialize()
        self.buffered.show_frame(self.frame)
        self.buffered.show_frame(np.full_like(self.frame, 123))
        frame, seq, _ = self.buffer.get_latest()
        self.assertEqual(seq, 2)
        self.assertTrue(np.all(frame == 123))
        self.assert_no_gui()

    def test_14_exit_before_init(self):
        self.assertFalse(self.legacy.check_exit())
        self.assertFalse(self.buffered.check_exit())
        self.assert_no_gui()

    def test_15_lowercase_q(self):
        self.legacy.initialize()
        self.gui['waitKey'].return_value = ord('q')
        self.assertTrue(self.legacy.check_exit())
        self.gui['waitKey'].assert_called_once_with(1)

    def test_16_uppercase_q(self):
        self.legacy.initialize()
        self.gui['waitKey'].return_value = ord('Q')
        self.assertTrue(self.legacy.check_exit())

    def test_17_other_keys(self):
        self.legacy.initialize()
        for key in (-1, ord('a'), 27):
            with self.subTest(key=key):
                self.gui['waitKey'].return_value = key
                self.assertFalse(self.legacy.check_exit())

    def test_18_buffered_never_polls_keyboard(self):
        self.buffered.initialize()
        self.gui['waitKey'].return_value = ord('q')
        self.assertFalse(self.buffered.check_exit())
        self.assert_no_gui()

    def test_19_cleanup_before_initialize(self):
        self.assertTrue(self.legacy.cleanup())
        self.assertTrue(self.buffered.cleanup())
        self.assert_no_gui()

    def test_20_legacy_cleanup(self):
        self.legacy.initialize()
        self.assertTrue(self.legacy.cleanup())
        self.assertFalse(self.legacy.window_initialized)
        self.gui['destroyWindow'].assert_called_once_with(self.legacy.window_name)

    def test_21_buffered_cleanup(self):
        self.buffered.initialize()
        self.buffered.show_frame(self.frame)
        self.assertTrue(self.buffered.cleanup())
        self.assertFalse(self.buffered.window_initialized)
        self.assertEqual(self.buffer.get_latest(), (None, 1, None))
        self.assert_no_gui()

    def test_22_cleanup_twice(self):
        self.legacy.initialize()
        self.buffered.initialize()
        for _ in range(2):
            self.assertTrue(self.legacy.cleanup())
            self.assertTrue(self.buffered.cleanup())
        self.gui['destroyWindow'].assert_called_once()

    def test_23_cleanup_failure_retains_readiness_for_retry(self):
        self.legacy.initialize()
        self.gui['destroyWindow'].side_effect = RuntimeError('simulated failure')
        with self.assertRaises(RuntimeError):
            self.legacy.cleanup()
        self.assertTrue(self.legacy.window_initialized)
        self.gui['destroyWindow'].side_effect = None
        self.assertTrue(self.legacy.cleanup())
        self.assertFalse(self.legacy.window_initialized)

    def test_24_legacy_restart(self):
        for _ in range(2):
            self.assertTrue(self.legacy.initialize())
            self.assertTrue(self.legacy.show_frame(self.frame))
            self.assertTrue(self.legacy.cleanup())
        self.assertEqual(self.gui['namedWindow'].call_count, 2)
        self.assertEqual(self.gui['destroyWindow'].call_count, 2)

    def test_25_buffered_restart(self):
        for seq in (1, 2):
            self.assertTrue(self.buffered.initialize())
            self.assertTrue(self.buffered.show_frame(self.frame))
            self.assertEqual(self.buffer.get_sequence(), seq)
            self.assertTrue(self.buffered.cleanup())
            self.assertFalse(self.buffer.has_frame())
            self.assertFalse(self.buffered.show_frame(self.frame))
        self.assert_no_gui()

    def test_26_frame_isolation(self):
        self.buffered.initialize()
        self.buffered.show_frame(self.frame)
        self.frame.fill(255)
        retrieved, _, _ = self.buffer.get_latest()
        self.assertTrue(np.all(retrieved == 0))
        retrieved.fill(127)
        self.assertTrue(np.all(self.buffer.get_latest()[0] == 0))
        self.assert_no_gui()


if __name__ == '__main__':
    unittest.main(verbosity=2)
