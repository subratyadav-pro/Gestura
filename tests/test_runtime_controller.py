"""RuntimeController integration tests: real Qt threads, simulated application.
Run alone from the Gestura root using unittest discovery.
"""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
import threading
import time
import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QThread
from app.application_state import ApplicationState, get_state, set_state
from app.mode import GesturaMode
from app.runtime_controller import RuntimeController


class FakeApplication:
    def __init__(self, mode, buffer, event, *, on_activated=None, fail_cleanup=False, fail_run=False):
        self.mode, self.buffer, self.event = mode, buffer, event
        self.on_activated = on_activated
        self.owner = threading.get_ident()
        self.run_thread = self.cleanup_thread = None
        self.running = False
        self.module_manager = self
        self.vision_engine = self.frame_processor = None
        self.retained = False
        self.fail_cleanup = fail_cleanup
        self.fail_run = fail_run
        self.stop_calls = 0

    def has_loaded_modules(self):
        return self.retained

    def start(self):
        self.run_thread = threading.get_ident()
        set_state(ApplicationState.LOADING)
        self.retained = True
        self.running = True
        set_state(ApplicationState.ACTIVE)
        if self.on_activated is not None:
            self.on_activated()
        self.event.wait(5)
        self.running = False
        if self.fail_cleanup:
            return False
        self.stop()
        if self.fail_run:
            raise RuntimeError('simulated runtime failure')
        return True

    def stop(self):
        self.cleanup_thread = threading.get_ident()
        self.stop_calls += 1
        self.retained = False
        set_state(ApplicationState.CLOSED)
        return True


class TestRuntimeController(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.qt = QApplication.instance() or QApplication([])
        cls.qt.setQuitOnLastWindowClosed(False)

    def setUp(self):
        set_state(ApplicationState.CLOSED)
        self.c = RuntimeController()
        self.events = []
        self.instances = []
        self.fail_cleanup = self.fail_run = False
        self.gui_thread = threading.get_ident()
        self.c.started.connect(lambda: self.events.append(('started',)))
        self.c.stopping.connect(lambda: self.events.append(('stopping',)))
        self.c.finished.connect(lambda r: self.events.append(('finished', r)))
        self.c.error.connect(lambda m: self.events.append(('error', m)))
        self.c.cleanup_failed.connect(lambda m: self.events.append(('cleanup_failed', m)))
        self.patcher = patch('app.runtime_worker.GesturaApplication', side_effect=self.factory)
        self.patcher.start()

    def factory(self, mode, buffer, event, *, on_activated=None):
        a = FakeApplication(mode, buffer, event, on_activated=on_activated, fail_cleanup=self.fail_cleanup, fail_run=self.fail_run)
        self.instances.append(a)
        return a

    def until(self, condition, timeout=8):
        end = time.monotonic() + timeout
        while not condition() and time.monotonic() < end:
            self.qt.processEvents()
            time.sleep(.005)
        self.qt.processEvents()
        return condition()

    def tearDown(self):
        try:
            if self.c.is_busy():
                self.c.request_stop()
                self.assertTrue(self.until(lambda: not self.c.is_busy() or self.c.is_cleanup_pending()))
                if self.c.is_cleanup_pending():
                    self.c.retry_cleanup()
                    self.assertTrue(self.until(lambda: not self.c.is_busy()))
            self.c.deleteLater()
            self.qt.processEvents()
            set_state(ApplicationState.CLOSED)
        finally:
            self.patcher.stop()

    def start_active(self, preview=False):
        self.assertTrue(self.c.start(GesturaMode.HAND_GESTURE, preview))
        self.assertTrue(self.until(lambda: get_state() is ApplicationState.ACTIVE))

    def stop_finished(self):
        self.assertTrue(self.c.request_stop())
        self.assertTrue(self.until(lambda: not self.c.is_busy()))

    def names(self):
        return [e[0] for e in self.events]

    def test_01_initial_state(self):
        self.assertFalse(self.c.is_busy())
        self.assertFalse(self.c.is_running())
        self.assertFalse(self.c.is_stopping())
        self.assertFalse(self.c.is_cleanup_pending())
        self.assertIsNone(self.c.get_mode())
        self.assertIs(self.c.get_state(), ApplicationState.CLOSED)

    def test_02_invalid_mode(self):
        with self.assertRaises(TypeError): self.c.start('HAND_GESTURE')

    def test_03_invalid_preview_flag(self):
        with self.assertRaises(TypeError): self.c.start(GesturaMode.HAND_GESTURE, 1)

    def test_04_idle_stop(self):
        self.assertFalse(self.c.request_stop())

    def test_05_idle_retry(self):
        self.assertFalse(self.c.retry_cleanup())

    def test_06_nonclosed_rejection(self):
        set_state(ApplicationState.ACTIVE)
        self.assertFalse(self.c.start(GesturaMode.HAND_GESTURE, False))
        self.assertFalse(self.c.is_busy())

    def test_07_active_status(self):
        self.start_active()
        self.assertTrue(self.c.is_running())
        self.assertIs(self.c.get_mode(), GesturaMode.HAND_GESTURE)

    def test_08_duplicate_start(self):
        self.start_active()
        self.assertFalse(self.c.start(GesturaMode.HAND_GESTURE, False))
        self.assertEqual(len(self.instances), 1)

    def test_09_worker_thread_ownership(self):
        self.start_active()
        self.stop_finished()
        a = self.instances[0]
        self.assertNotEqual(a.owner, self.gui_thread)
        self.assertEqual(a.owner, a.run_thread)
        self.assertEqual(a.owner, a.cleanup_thread)

    def test_10_stopping_signal_once(self):
        self.start_active()
        self.assertTrue(self.c.request_stop())
        self.assertTrue(self.c.request_stop())
        self.assertEqual(self.names().count('stopping'), 1)

    def test_11_completion_reset(self):
        self.start_active()
        thread = self.c._thread
        # Check from the completion callback, before deleteLater is processed.
        observations = []
        self.c.finished.connect(lambda r: observations.append((thread.isRunning(), self.c.is_busy())))
        self.stop_finished()
        self.assertEqual(observations, [(False, False)])
        self.assertIn(('finished', True), self.events)
        self.assertIsNone(self.c.get_mode())
        self.assertFalse(self.c.is_stopping())
        self.assertIs(self.c.get_state(), ApplicationState.CLOSED)

    def test_12_immediate_cancel(self):
        self.assertTrue(self.c.start(GesturaMode.HAND_GESTURE, False))
        self.stop_finished()
        self.assertIs(self.c.get_state(), ApplicationState.CLOSED)
        self.assertEqual(self.names().count('finished'), 1)

    def test_13_three_restarts(self):
        for _ in range(3):
            self.start_active()
            self.stop_finished()
        self.assertEqual(len(self.instances), 3)
        self.assertEqual(len({id(a.event) for a in self.instances}), 3)
        self.assertEqual(len({id(a.buffer) for a in self.instances}), 3)
        self.assertEqual(self.events.count(('finished', True)), 3)

    def test_14_error_forwarding(self):
        self.fail_run = True
        self.start_active()
        self.stop_finished()
        self.assertIn('error', self.names())
        self.assertIn(('finished', False), self.events)

    def test_15_cleanup_failure_retains_thread(self):
        self.fail_cleanup = True
        self.start_active()
        self.c.request_stop()
        self.assertTrue(self.until(self.c.is_cleanup_pending))
        self.assertTrue(self.c.is_busy())
        self.assertTrue(self.c._thread.isRunning())
        self.assertNotIn('finished', self.names())
        self.assertFalse(self.c.start(GesturaMode.HAND_GESTURE, False))

    def test_16_cleanup_retry_on_owner(self):
        self.fail_cleanup = True
        self.start_active()
        self.c.request_stop()
        self.assertTrue(self.until(self.c.is_cleanup_pending))
        self.assertTrue(self.c.retry_cleanup())
        self.assertTrue(self.until(lambda: not self.c.is_busy()))
        a = self.instances[0]
        self.assertEqual(a.cleanup_thread, a.owner)
        self.assertEqual(a.stop_calls, 1)
        self.assertIn(('finished', False), self.events)
        self.assertFalse(self.c.is_cleanup_pending())

    def test_17_preview_stop_signal(self):
        self.start_active(preview=True)
        self.c._preview.stop_requested.emit()
        self.assertTrue(self.until(lambda: not self.c.is_busy()))
        self.assertIn('stopping', self.names())
        self.assertIsNone(self.c._preview)

    def test_18_no_preview(self):
        self.start_active()
        self.assertIsNone(self.c._preview)


if __name__ == '__main__':
    unittest.main()
