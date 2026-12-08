
import unittest
from unittest.mock import MagicMock, patch

from core.vision_engine import VisionEngine
from app.application_state import ApplicationState


class TestVisionEngine(unittest.TestCase):

    def setUp(self):
        """Prepare mock dependencies before every test."""

        self.camera = MagicMock()
        self.frame_processor = MagicMock()
        self.overlay = MagicMock()

        self.frame = MagicMock(name="original_frame")
        self.prepared_frame = MagicMock(name="processed_frame")

        # Default successful conditions
        self.camera.is_opened.return_value = True
        self.camera.read.return_value = (True, self.frame)

        self.frame_processor.process_frame.return_value = (
            self.prepared_frame
        )

        self.overlay.window_initialized = True
        self.overlay.show_frame.return_value = True
        self.overlay.check_exit.return_value = True

        # Mock application state
        self.state_patcher = patch(
            "core.vision_engine.get_state"
        )

        self.mock_state = self.state_patcher.start()
        self.mock_state.return_value = ApplicationState.ACTIVE

        self.addCleanup(self.state_patcher.stop)

        # Create VisionEngine
        self.engine = VisionEngine(
            self.camera,
            self.frame_processor,
            self.overlay
        )

    # ==========================================
    # CONSTRUCTOR TESTS
    # ==========================================

    def test_01_constructor(self):
        self.assertIs(self.engine.camera, self.camera)

        self.assertIs(
            self.engine.frame_processor,
            self.frame_processor
        )

        self.assertIs(self.engine.overlay, self.overlay)

    def test_02_default_running_status(self):
        self.assertFalse(self.engine.running)
        self.assertFalse(self.engine.is_running())

    # ==========================================
    # START METHOD TESTS
    # ==========================================

    def test_03_already_running(self):
        with self.engine._state_lock:
            self.engine._running = True

        try:
            self.assertFalse(self.engine.start())
            self.assertTrue(self.engine.is_running())
        finally:
            with self.engine._state_lock:
                self.engine._running = False

    def test_04_inactive_application(self):
        for state in [
            ApplicationState.CLOSED,
            ApplicationState.PAUSED,
            ApplicationState.LOADING
        ]:
            with self.subTest(state=state):

                self.mock_state.return_value = state

                result = self.engine.start()

                self.assertFalse(result)
                self.assertFalse(self.engine.is_running())
                self.camera.read.assert_not_called()

    def test_05_camera_not_opened(self):
        self.camera.is_opened.return_value = False

        result = self.engine.start()

        self.assertFalse(result)
        self.assertFalse(self.engine.is_running())
        self.camera.read.assert_not_called()

    def test_06_overlay_not_initialized(self):
        self.overlay.window_initialized = False

        result = self.engine.start()

        self.assertFalse(result)
        self.assertFalse(self.engine.is_running())
        self.camera.read.assert_not_called()
        self.overlay.initialize.assert_not_called()

    def test_07_successful_start(self):
        result = self.engine.start()

        self.assertTrue(result)

        self.camera.read.assert_called_once()

        self.frame_processor.process_frame.assert_called_once_with(
            self.frame
        )

        self.overlay.show_frame.assert_called_once_with(
            self.prepared_frame
        )

        self.overlay.check_exit.assert_called_once()

    # ==========================================
    # RUN METHOD TESTS
    # ==========================================

    def test_08_camera_read_failure(self):
        self.camera.read.return_value = (False, self.frame)

        result = self.engine.start()

        self.assertFalse(result)
        self.assertFalse(self.engine.is_running())

        self.frame_processor.process_frame.assert_not_called()
        self.overlay.show_frame.assert_not_called()

    def test_09_empty_camera_frame(self):
        self.camera.read.return_value = (True, None)

        result = self.engine.start()

        self.assertFalse(result)
        self.assertFalse(self.engine.is_running())

        self.frame_processor.process_frame.assert_not_called()

    def test_10_correct_frame_processing(self):
        result = self.engine.start()

        self.assertTrue(result)

        self.frame_processor.process_frame.assert_called_once_with(
            self.frame
        )

        self.overlay.show_frame.assert_called_once_with(
            self.prepared_frame
        )

    def test_11_overlay_display_failure(self):
        self.overlay.show_frame.return_value = False

        result = self.engine.start()

        self.assertFalse(result)
        self.assertFalse(self.engine.is_running())

        self.overlay.check_exit.assert_not_called()

    def test_12_overlay_exit_requested(self):
        # Continue for two frames, exit after third frame
        self.overlay.check_exit.side_effect = [
            False,
            False,
            True
        ]

        result = self.engine.start()

        self.assertTrue(result)

        self.assertEqual(self.camera.read.call_count, 3)

        self.assertEqual(
            self.frame_processor.process_frame.call_count,
            3
        )

        self.assertEqual(
            self.overlay.show_frame.call_count,
            3
        )

        self.assertFalse(self.engine.is_running())

    def test_13_application_state_changes(self):
        self.mock_state.side_effect = [
            ApplicationState.ACTIVE,  # start()
            ApplicationState.ACTIVE,  # First iteration
            ApplicationState.PAUSED   # Second iteration
        ]

        self.overlay.check_exit.return_value = False

        result = self.engine.start()

        self.assertTrue(result)
        self.camera.read.assert_called_once()
        self.assertFalse(self.engine.is_running())

    def test_14_frame_processor_exception(self):
        self.frame_processor.process_frame.side_effect = (
            RuntimeError("Simulated processing error")
        )

        with patch("builtins.print") as mock_print:
            result = self.engine.start()

        self.assertFalse(result)
        self.assertFalse(self.engine.is_running())

        mock_print.assert_called()
        self.overlay.show_frame.assert_not_called()

    def test_15_running_flag_after_failure(self):
        self.camera.read.side_effect = RuntimeError(
            "Simulated camera error"
        )

        with patch("builtins.print"):
            result = self.engine.start()

        self.assertFalse(result)
        self.assertFalse(self.engine.running)
        self.assertFalse(self.engine.is_running())

    def test_16_running_flag_after_normal_exit(self):

        def check_running_during_execution():
            self.assertTrue(self.engine.is_running())
            return True

        self.overlay.check_exit.side_effect = (
            check_running_during_execution
        )

        result = self.engine.start()

        self.assertTrue(result)
        self.assertFalse(self.engine.running)
        self.assertFalse(self.engine.is_running())

    # ==========================================
    # STOP METHOD TESTS
    # ==========================================

    def test_17_stop_running_engine(self):

        def request_stop():
            self.assertTrue(self.engine.is_running())

            stop_result = self.engine.stop()

            self.assertTrue(stop_result)

            # No keyboard exit requested
            return False

        self.overlay.check_exit.side_effect = request_stop

        result = self.engine.start()

        self.assertTrue(result)
        self.assertFalse(self.engine.is_running())
        self.camera.read.assert_called_once()

    def test_18_stop_already_stopped(self):
        self.assertFalse(self.engine.is_running())

        result = self.engine.stop()

        self.assertTrue(result)
        self.assertFalse(self.engine.is_running())

        # Repeated stop request
        self.assertTrue(self.engine.stop())

    def test_19_repeated_start_and_stop(self):
        for cycle in range(5):

            with self.subTest(cycle=cycle):

                self.assertTrue(self.engine.start())
                self.assertFalse(self.engine.is_running())

                self.assertTrue(self.engine.stop())
                self.assertFalse(self.engine.is_running())

        self.assertEqual(self.camera.read.call_count, 5)

        self.assertEqual(
            self.frame_processor.process_frame.call_count,
            5
        )

    # ==========================================
    # ARCHITECTURE TESTS
    # ==========================================

    def test_20_resource_ownership(self):

        # Normal execution
        self.assertTrue(self.engine.start())

        # Stop request
        self.assertTrue(self.engine.stop())

        # Failed execution
        self.camera.read.return_value = (False, None)
        self.assertFalse(self.engine.start())

        # VisionEngine must not initialize resources
        self.camera.initialize.assert_not_called()
        self.camera.open.assert_not_called()
        self.overlay.initialize.assert_not_called()

        # VisionEngine must not release resources
        self.camera.release.assert_not_called()
        self.camera.cleanup.assert_not_called()
        self.overlay.cleanup.assert_not_called()
        self.frame_processor.cleanup.assert_not_called()

        self.assertFalse(self.engine.is_running())


if __name__ == "__main__":

    print("=" * 70)
    print("GESTURA - VISION ENGINE UNIT TESTING")
    print("=" * 70)

    unittest.main(verbosity=2)
