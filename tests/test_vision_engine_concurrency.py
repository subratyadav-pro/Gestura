"""Cancellation and execution ownership tests; no hardware required."""
import unittest
from threading import Event, Thread
from unittest.mock import Mock
from app.application_state import ApplicationState, set_state, get_state
from core.vision_engine import VisionEngine


class VisionConcurrencyTests(unittest.TestCase):
    def setUp(self):
        self.previous = get_state()
        set_state(ApplicationState.ACTIVE)
        self.addCleanup(set_state, self.previous)
        self.camera = Mock()
        self.camera.is_opened.return_value = True
        self.camera.read.return_value = (True, object())
        self.processor = Mock()
        self.overlay = Mock()
        self.overlay.window_initialized = True
        self.overlay.show_frame.return_value = True
        self.overlay.check_exit.return_value = True
        self.engine = VisionEngine(self.camera, self.processor, self.overlay)

    def blocked(self, operation, result):
        entered, release = Event(), Event()
        def call(*args):
            entered.set()
            if not release.wait(5):
                raise TimeoutError('Test did not release operation')
            return result
        operation.side_effect = call
        results = []
        worker = Thread(target=lambda: results.append(self.engine.start()), daemon=True)
        worker.start()
        self.addCleanup(worker.join, 6)
        self.addCleanup(release.set)
        self.assertTrue(entered.wait(5), 'Worker did not enter operation')
        return worker, release, results

    def finish(self, worker, release, results):
        release.set()
        worker.join(6)
        self.assertFalse(worker.is_alive())
        self.assertEqual(results, [True])
        self.assertFalse(self.engine.is_running())

    def test_concurrent_start(self):
        worker, release, results = self.blocked(self.camera.read, (True, object()))
        self.assertFalse(self.engine.start())
        self.engine.stop()
        self.finish(worker, release, results)
        self.camera.read.assert_called_once()

    def test_stop_during_capture(self):
        worker, release, results = self.blocked(self.camera.read, (True, object()))
        self.assertTrue(self.engine.stop())
        self.assertTrue(self.engine.is_stop_requested())
        self.assertTrue(self.engine.is_running())
        self.finish(worker, release, results)
        self.processor.process_frame.assert_not_called()

    def test_stop_during_processing(self):
        worker, release, results = self.blocked(self.processor.process_frame, object())
        self.engine.stop()
        self.assertTrue(self.engine.is_running())
        self.finish(worker, release, results)
        self.overlay.show_frame.assert_not_called()

    def test_running_property(self):
        worker, release, results = self.blocked(self.camera.read, (True, object()))
        self.assertTrue(self.engine.running)
        self.engine.stop()
        self.assertTrue(self.engine.running)
        self.finish(worker, release, results)
        self.assertFalse(self.engine.running)

    def test_external_pre_cancel(self):
        event = Event()
        event.set()
        engine = VisionEngine(self.camera, self.processor, self.overlay, event)
        self.assertFalse(engine.start())
        self.assertTrue(event.is_set())
        self.camera.read.assert_not_called()

    def test_internal_restart(self):
        self.assertTrue(self.engine.start())
        self.assertTrue(self.engine.is_stop_requested())
        self.assertTrue(self.engine.start())
        self.assertEqual(self.camera.read.call_count, 2)

    def test_external_restart_preserves_event(self):
        event = Event()
        engine = VisionEngine(self.camera, self.processor, self.overlay, event)
        self.assertTrue(engine.start())
        self.assertTrue(event.is_set())
        self.assertFalse(engine.start())
        event.clear()
        self.assertTrue(engine.start())

    def test_processing_exception(self):
        self.processor.process_frame.side_effect = RuntimeError('intentional test failure')
        self.assertFalse(self.engine.start())
        self.assertFalse(self.engine.is_running())

    def test_camera_failure(self):
        self.camera.read.return_value = (False, None)
        self.assertFalse(self.engine.start())
        self.assertFalse(self.engine.is_running())

    def test_keyboard_exit(self):
        self.assertTrue(self.engine.start())
        self.assertTrue(self.engine.is_stop_requested())
        self.assertFalse(self.engine.is_running())
        self.overlay.check_exit.assert_called_once()

    def test_invalid_state(self):
        for state in (ApplicationState.CLOSED, ApplicationState.LOADING, ApplicationState.PAUSED):
            with self.subTest(state=state):
                set_state(state)
                self.assertFalse(self.engine.start())
        self.camera.read.assert_not_called()

    def test_repeated_stop(self):
        worker, release, results = self.blocked(self.camera.read, (True, object()))
        for _ in range(10):
            self.assertTrue(self.engine.stop())
            self.assertTrue(self.engine.is_running())
        self.finish(worker, release, results)
        self.assertTrue(self.engine.stop())

    def test_camera_not_open(self):
        self.camera.is_opened.return_value = False
        self.assertFalse(self.engine.start())
        self.camera.read.assert_not_called()

    def test_overlay_not_initialized(self):
        self.overlay.window_initialized = False
        self.assertFalse(self.engine.start())
        self.camera.read.assert_not_called()

    def test_overlay_failure(self):
        self.overlay.show_frame.return_value = False
        self.assertFalse(self.engine.start())
        self.assertFalse(self.engine.is_running())

    def test_external_stop_during_capture(self):
        event = Event()
        self.engine = VisionEngine(self.camera, self.processor, self.overlay, event)
        worker, release, results = self.blocked(self.camera.read, (True, object()))
        event.set()
        self.assertTrue(self.engine.is_running())
        self.finish(worker, release, results)
        self.assertTrue(event.is_set())


if __name__ == '__main__':
    unittest.main()
