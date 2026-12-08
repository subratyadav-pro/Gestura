"""RuntimeWorker contract tests; no camera or actual QThread required."""
import unittest
from threading import Event, Thread
from unittest.mock import Mock, patch
import numpy as np
from PySide6.QtCore import QCoreApplication
from app.application_state import ApplicationState, get_state, set_state
from app.mode import GesturaMode
from app.runtime_worker import RuntimeWorker
from core.frame_buffer import LatestFrameBuffer


class TestRuntimeWorker(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt_app = QCoreApplication.instance() or QCoreApplication([])

    def setUp(self):
        set_state(ApplicationState.CLOSED)
        self.event = Event()
        self.buffer = LatestFrameBuffer()
        self.worker = RuntimeWorker(GesturaMode.HAND_GESTURE, self.buffer, self.event)
        self.signals = []
        self.worker.started.connect(lambda: self.signals.append(('started',)))
        self.worker.finished.connect(lambda result: self.signals.append(('finished', result)))
        self.worker.error.connect(lambda message: self.signals.append(('error', message)))
        self.worker.cleanup_failed.connect(lambda message: self.signals.append(('cleanup_failed', message)))
        self.worker.cleanup_completed.connect(lambda: self.signals.append(('cleanup_completed',)))
        self.app = Mock()
        self.app.running = False
        self.app.module_manager.has_loaded_modules.return_value = False
        self.app.vision_engine = None
        self.app.frame_processor = None
        self.app.start.return_value = True
        self.app.stop.return_value = True
        self.factory_patch = patch('app.runtime_worker.GesturaApplication', return_value=self.app)
        self.factory = self.factory_patch.start()
        self.addCleanup(self.factory_patch.stop)
        self.addCleanup(set_state, ApplicationState.CLOSED)

    def names(self):
        return [signal[0] for signal in self.signals]

    def retain_resources(self):
        def simulate_failed_cleanup():
            self.app.module_manager.has_loaded_modules.return_value = True
            set_state(ApplicationState.ACTIVE)
            return False

        self.app.start.side_effect = simulate_failed_cleanup

    def release_resources(self):
        self.app.module_manager.has_loaded_modules.return_value = False
        self.app.running = False
        self.app.vision_engine = None
        self.app.frame_processor = None
        set_state(ApplicationState.CLOSED)
        return True

    def test_01_constructor_does_not_create_application(self):
        self.factory.assert_not_called()
        self.assertFalse(self.event.is_set())

    def test_02_invalid_mode(self):
        with self.assertRaises(TypeError):
            RuntimeWorker('HAND_GESTURE', self.buffer, self.event)

    def test_03_invalid_buffer(self):
        with self.assertRaises(TypeError):
            RuntimeWorker(GesturaMode.HAND_GESTURE, None, self.event)

    def test_04_invalid_event(self):
        with self.assertRaises(TypeError):
            RuntimeWorker(GesturaMode.HAND_GESTURE, self.buffer, None)

    def test_05_stop_request(self):
        self.assertTrue(self.worker.request_stop())
        self.assertTrue(self.event.is_set())
        self.factory.assert_not_called()

    def test_06_repeated_stop_requests(self):
        for _ in range(10):
            self.assertTrue(self.worker.request_stop())
        self.assertTrue(self.event.is_set())

    def test_07_cross_thread_stop(self):
        thread = Thread(target=self.worker.request_stop)
        thread.start()
        thread.join(2)
        self.assertFalse(thread.is_alive())
        self.assertTrue(self.event.is_set())
        self.factory.assert_not_called()

    def test_08_pre_cancelled_start(self):
        self.event.set()
        self.worker.run()
        self.factory.assert_not_called()
        self.assertEqual(self.signals, [('finished', False)])
        self.assertTrue(self.event.is_set())

    def test_09_active_session_rejected(self):
        set_state(ApplicationState.ACTIVE)
        self.worker.run()
        self.factory.assert_not_called()
        self.assertEqual(self.names(), ['error', 'finished'])
        self.assertEqual(self.signals[-1], ('finished', False))
        self.assertIs(get_state(), ApplicationState.ACTIVE)

    def test_10_successful_execution(self):
        self.worker.activated.connect(lambda: self.signals.append(('activated', get_state())))

        def simulate_start():
            set_state(ApplicationState.ACTIVE)
            self.factory.call_args.kwargs['on_activated']()
            set_state(ApplicationState.CLOSED)
            return True

        self.app.start.side_effect = simulate_start
        self.worker.run()
        self.factory.assert_called_once()
        self.assertEqual(self.factory.call_args.args, (GesturaMode.HAND_GESTURE, self.buffer, self.event))
        self.assertEqual(set(self.factory.call_args.kwargs), {'on_activated'})
        self.assertTrue(callable(self.factory.call_args.kwargs['on_activated']))
        self.app.start.assert_called_once_with()
        self.assertEqual(self.signals, [('started',), ('activated', ApplicationState.ACTIVE), ('cleanup_completed',), ('finished', True)])

    def test_11_failed_execution_with_clean_resources(self):
        self.app.start.return_value = False
        self.worker.run()
        self.assertEqual(self.signals[-1], ('finished', False))
        self.assertIn('cleanup_completed', self.names())

    def test_12_constructor_exception(self):
        self.factory.side_effect = RuntimeError('constructor failed')
        self.worker.run()
        self.assertEqual(self.names(), ['error', 'cleanup_completed', 'finished'])
        self.assertEqual(self.signals[-1], ('finished', False))

    def test_13_start_exception(self):
        self.app.start.side_effect = RuntimeError('execution failed')
        self.worker.run()
        self.assertEqual(self.names(), ['started', 'error', 'cleanup_completed', 'finished'])
        self.assertEqual(self.signals[-1], ('finished', False))

    def test_14_single_use_worker(self):
        self.worker.run()
        self.worker.run()
        self.factory.assert_called_once()
        self.assertEqual(self.names().count('finished'), 1)
        self.assertEqual(self.names()[-1], 'error')

    def test_15_buffer_cleared_on_completion(self):
        self.buffer.publish(np.zeros((4, 4, 3), dtype=np.uint8))
        self.worker.run()
        self.assertFalse(self.buffer.has_frame())
        self.assertEqual(self.buffer.get_sequence(), 1)

    def test_16_retained_modules_prevent_completion(self):
        self.retain_resources()
        self.worker.run()
        self.assertEqual(self.names(), ['started', 'cleanup_failed'])
        self.assertIs(self.worker._application, self.app)

    def test_17_running_engine_prevents_completion(self):
        self.app.running = True
        self.worker.run()
        self.assertNotIn('finished', self.names())
        self.assertIn('cleanup_failed', self.names())

    def test_18_retained_engine_prevents_completion(self):
        self.app.vision_engine = object()
        self.worker.run()
        self.assertNotIn('finished', self.names())

    def test_19_retained_processor_prevents_completion(self):
        self.app.frame_processor = object()
        self.worker.run()
        self.assertNotIn('finished', self.names())

    def test_20_nonclosed_state_prevents_completion(self):
        self.app.start.side_effect = lambda: set_state(ApplicationState.LOADING)
        self.worker.run()
        self.assertNotIn('finished', self.names())
        self.assertIn('cleanup_failed', self.names())

    def test_21_successful_cleanup_retry(self):
        self.retain_resources()
        self.worker.run()
        self.app.stop.side_effect = self.release_resources
        self.worker.retry_cleanup()
        self.assertEqual(self.signals[-2:], [('cleanup_completed',), ('finished', False)])
        self.assertIsNone(self.worker._application)
        self.assertIs(get_state(), ApplicationState.CLOSED)

    def test_22_failed_cleanup_retry(self):
        self.retain_resources()
        self.worker.run()
        self.app.stop.return_value = False
        self.worker.retry_cleanup()
        self.assertEqual(self.names().count('cleanup_failed'), 2)
        self.assertNotIn('finished', self.names())
        self.assertIs(self.worker._application, self.app)

    def test_23_cleanup_retry_exception(self):
        self.retain_resources()
        self.worker.run()
        self.app.stop.side_effect = RuntimeError('cleanup failed')
        self.worker.retry_cleanup()
        self.assertEqual(self.names().count('cleanup_failed'), 2)
        self.assertNotIn('finished', self.names())

    def test_24_retry_without_pending_cleanup(self):
        self.worker.retry_cleanup()
        self.factory.assert_not_called()
        self.assertEqual(self.signals, [])

    def test_25_retry_after_completion_is_noop(self):
        self.worker.run()
        before = self.signals.copy()
        self.worker.retry_cleanup()
        self.app.stop.assert_not_called()
        self.assertEqual(self.signals, before)

    def test_26_retry_success_still_checks_resources(self):
        self.retain_resources()
        self.worker.run()
        self.app.stop.return_value = True
        self.worker.retry_cleanup()
        self.assertNotIn('finished', self.names())
        self.assertEqual(self.names().count('cleanup_failed'), 2)


if __name__ == '__main__':
    unittest.main(verbosity=2)
