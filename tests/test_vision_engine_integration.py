
import time
import unittest
from unittest.mock import MagicMock, patch

from app.application_state import (
    ApplicationState,
    get_state,
    set_state
)

from app.mode import GesturaMode
from core.camera import CameraModule
from core.frame_processor import FrameProcessor
from core.vision_engine import VisionEngine

from hand.hand_detector import HandDetector
from hand.landmark_tracker import LandmarkTracker
from ui.overlay import ScreenStatus


class TestVisionEngineIntegration(unittest.TestCase):

    def test_real_vision_engine(self):

        print("\n" + "=" * 70)
        print("GESTURA - VISION ENGINE INTEGRATION TEST")
        print("=" * 70)

        previous_state = get_state()

        camera = CameraModule()
        hand_detector = HandDetector()
        landmark_tracker = LandmarkTracker()
        overlay = ScreenStatus()

        # Prevent actual mouse movement
        cursor_controller = MagicMock()

        self.addCleanup(set_state, previous_state)
        self.addCleanup(camera.cleanup)
        self.addCleanup(hand_detector.cleanup)
        self.addCleanup(overlay.cleanup)

        results = []

        def passed(test_id, description):
            results.append(test_id)
            print(f"[PASS] {test_id} - {description}")

        # ==========================================
        # IT-01: MODULE INITIALIZATION
        # ==========================================

        print("\nInitializing modules...")

        self.assertTrue(camera.initialize())
        self.assertTrue(camera.is_opened())

        self.assertTrue(hand_detector.initialize())
        self.assertIsNotNone(hand_detector.hands)

        self.assertTrue(overlay.initialize())
        self.assertTrue(overlay.window_initialized)

        frame_processor = FrameProcessor(
            GesturaMode.HAND_GESTURE,
            hand_detector,
            landmark_tracker,
            cursor_controller,
            overlay
        )

        engine = VisionEngine(
            camera,
            frame_processor,
            overlay
        )

        self.assertFalse(engine.is_running())

        passed("IT-01", "Real modules initialized")

        # ==========================================
        # IT-02: APPLICATION STATE VALIDATION
        # ==========================================

        set_state(ApplicationState.PAUSED)

        self.assertFalse(engine.start())
        self.assertFalse(engine.is_running())

        set_state(ApplicationState.ACTIVE)

        self.assertEqual(
            get_state(),
            ApplicationState.ACTIVE
        )

        passed("IT-02", "Application state validated")

        # ==========================================
        # PERFORMANCE AND DETECTION STATISTICS
        # ==========================================

        stats = {
            "captured_frames": 0,
            "processed_frames": 0,
            "displayed_frames": 0,
            "detected_frames": 0,
            "no_hand_frames": 0,
            "one_hand_frames": 0,
            "two_hand_frames": 0,
            "landmark_checks": 0,
            "landmark_errors": 0,
            "running_checks": 0,
            "keyboard_exit": False,
            "timeout_exit": False,
            "processing_times": []
        }

        test_duration = 20
        start_time = None

        # Preserve original methods
        original_read = camera.read
        original_process = frame_processor.process_frame
        original_show = overlay.show_frame
        original_check_exit = overlay.check_exit

        # ==========================================
        # CAMERA MONITOR
        # ==========================================

        def monitored_read():

            ret, frame = original_read()

            if ret and frame is not None:

                self.assertGreater(frame.size, 0)

                stats["captured_frames"] += 1

            return ret, frame

        # ==========================================
        # FRAME PROCESSING MONITOR
        # ==========================================

        def monitored_process(frame):

            self.assertTrue(engine.is_running())

            stats["running_checks"] += 1

            processing_start = time.perf_counter()

            prepared_frame = original_process(frame)

            processing_end = time.perf_counter()

            latency = (
                processing_end - processing_start
            ) * 1000

            stats["processing_times"].append(latency)

            self.assertIsNotNone(prepared_frame)
            self.assertGreater(prepared_frame.size, 0)

            self.assertEqual(
                prepared_frame.shape,
                frame.shape
            )

            stats["processed_frames"] += 1

            result = hand_detector.get_result()

            if (
                result is not None
                and result.multi_hand_landmarks
            ):

                stats["detected_frames"] += 1

                number_of_hands = len(
                    result.multi_hand_landmarks
                )

                if number_of_hands == 1:
                    stats["one_hand_frames"] += 1

                elif number_of_hands == 2:
                    stats["two_hand_frames"] += 1

                for i, hand_landmarks in enumerate(
                    result.multi_hand_landmarks
                ):

                    stats["landmark_checks"] += 1

                    try:

                        self.assertEqual(
                            len(hand_landmarks.landmark),
                            21
                        )

                        hand, index = (
                            landmark_tracker.get_hand_position(
                                result,
                                i,
                                hand_landmarks
                            )
                        )

                        self.assertIn(
                            hand,
                            ["Left", "Right"]
                        )

                        self.assertIsNotNone(index)

                        self.assertTrue(
                            all(
                                isinstance(value, (int, float))
                                and float("-inf") < value
                                and value < float("inf")
                                for value in (
                                    index.x,
                                    index.y,
                                    index.z
                                )
                            )
                        )

                    except Exception:

                        stats["landmark_errors"] += 1
                        raise

            else:

                stats["no_hand_frames"] += 1

            return prepared_frame

        # ==========================================
        # OVERLAY MONITOR
        # ==========================================

        def monitored_show(frame):

            result = original_show(frame)

            if result:
                stats["displayed_frames"] += 1

            return result

        # ==========================================
        # EXIT MONITOR
        # ==========================================

        def monitored_check_exit():

            # Real keyboard exit
            if original_check_exit():

                stats["keyboard_exit"] = True

                return True

            # Automatic timeout
            elapsed = time.perf_counter() - start_time

            if elapsed >= test_duration:

                stats["timeout_exit"] = True

                return True

            return False

        # ==========================================
        # IT-03: START REAL VISION ENGINE
        # ==========================================

        print("\n" + "-" * 70)
        print("REAL CAMERA TEST STARTING")
        print("-" * 70)

        print("\nInstructions:")
        print("1. Show one hand to the camera.")
        print("2. Show both hands to the camera.")
        print("3. Remove both hands for a few seconds.")
        print("4. Move your hands in different directions.")
        print("5. Press Q near the end of the test.")
        print("6. Test automatically exits after 20 seconds.")
        print("\nStarting VisionEngine...\n")

        with patch.object(
            camera,
            "read",
            side_effect=monitored_read
        ), patch.object(
            frame_processor,
            "process_frame",
            side_effect=monitored_process
        ), patch.object(
            overlay,
            "show_frame",
            side_effect=monitored_show
        ), patch.object(
            overlay,
            "check_exit",
            side_effect=monitored_check_exit
        ):

            start_time = time.perf_counter()

            result = engine.start()

            end_time = time.perf_counter()

        elapsed_time = end_time - start_time

        self.assertTrue(
            result,
            "VisionEngine execution failed"
        )

        passed("IT-03", "VisionEngine executed successfully")

        # ==========================================
        # IT-04: CONTINUOUS CAMERA CAPTURE
        # ==========================================

        self.assertGreater(
            stats["captured_frames"],
            1
        )

        passed("IT-04", "Continuous camera capture")

        # ==========================================
        # IT-05: REAL HAND DETECTION
        # ==========================================

        self.assertGreater(
            stats["detected_frames"],
            0,
            "No hands detected during the test"
        )

        passed("IT-05", "Real hand detection")

        # ==========================================
        # IT-06: LANDMARK EXTRACTION
        # ==========================================

        self.assertGreater(
            stats["landmark_checks"],
            0
        )

        self.assertEqual(
            stats["landmark_errors"],
            0
        )

        passed("IT-06", "Hand landmark extraction")

        # ==========================================
        # IT-07: OVERLAY RENDERING
        # ==========================================

        self.assertGreater(
            stats["displayed_frames"],
            0
        )

        self.assertEqual(
            stats["displayed_frames"],
            stats["processed_frames"]
        )

        passed("IT-07", "Overlay frame display")

        # ==========================================
        # IT-08: MULTIPLE FRAME PROCESSING
        # ==========================================

        self.assertEqual(
            stats["captured_frames"],
            stats["processed_frames"]
        )

        self.assertEqual(
            stats["running_checks"],
            stats["processed_frames"]
        )

        self.assertGreater(
            stats["processed_frames"],
            1
        )

        # Verify mouse did not move
        cursor_controller.move_mouse.assert_not_called()

        cursor_controller.calculate_mouse_position.assert_not_called()

        passed("IT-08", "Multiple-frame processing")

        # ==========================================
        # IT-09: FPS MEASUREMENT
        # ==========================================

        fps = stats["processed_frames"] / elapsed_time

        self.assertGreater(fps, 0)

        passed("IT-09", "FPS measurement")

        # ==========================================
        # IT-10: PROCESSING LATENCY
        # ==========================================

        processing_times = stats["processing_times"]

        self.assertGreater(len(processing_times), 0)

        average_latency = (
            sum(processing_times)
            / len(processing_times)
        )

        minimum_latency = min(processing_times)
        maximum_latency = max(processing_times)

        self.assertGreater(average_latency, 0)

        passed("IT-10", "Processing latency measured")

        # ==========================================
        # IT-11: EXIT HANDLING
        # ==========================================

        self.assertTrue(
            stats["keyboard_exit"]
            or stats["timeout_exit"]
        )

        if stats["keyboard_exit"]:

            passed("IT-11", "Keyboard exit verified")

        else:

            print(
                "[PARTIAL] IT-11 - Automatic timeout verified; "
                "keyboard exit not tested"
            )

        # ==========================================
        # IT-12: RUNNING FLAG RESET
        # ==========================================

        self.assertFalse(engine.is_running())

        self.assertTrue(engine.stop())

        self.assertFalse(engine.is_running())

        passed("IT-12", "Running flag reset")

        # ==========================================
        # IT-13: RESTART VISION ENGINE
        # ==========================================

        print("\nTesting VisionEngine restart...")

        self.assertTrue(camera.is_opened())
        self.assertTrue(overlay.window_initialized)

        restart_stats = {"frames": 0}

        def restart_exit():

            # Process real window events
            original_check_exit()

            restart_stats["frames"] += 1

            # Stop after 10 frames
            return restart_stats["frames"] >= 10

        with patch.object(
            overlay,
            "check_exit",
            side_effect=restart_exit
        ):

            restart_result = engine.start()

        self.assertTrue(restart_result)

        self.assertEqual(
            restart_stats["frames"],
            10
        )

        self.assertFalse(engine.is_running())

        passed("IT-13", "VisionEngine restart successful")

        # ==========================================
        # IT-14: RESOURCE CLEANUP
        # ==========================================

        print("\nCleaning up resources...")

        self.assertTrue(engine.stop())

        # Engine must not own resource cleanup
        self.assertTrue(camera.is_opened())
        self.assertTrue(overlay.window_initialized)
        self.assertIsNotNone(hand_detector.hands)

        # External resource cleanup
        overlay.cleanup()
        hand_detector.cleanup()
        camera.cleanup()

        self.assertFalse(camera.is_opened())
        self.assertIsNone(camera.camera)

        self.assertIsNone(hand_detector.hands)
        self.assertIsNone(hand_detector.result)
        self.assertIsNone(hand_detector.frame)

        self.assertFalse(overlay.window_initialized)

        self.assertFalse(engine.is_running())

        set_state(ApplicationState.CLOSED)

        # Verify repeated cleanup
        overlay.cleanup()
        hand_detector.cleanup()
        camera.cleanup()

        passed("IT-14", "Resource cleanup successful")

        # ==========================================
        # FINAL PERFORMANCE REPORT
        # ==========================================

        print("\n" + "=" * 70)
        print("GESTURA - VISION ENGINE PERFORMANCE REPORT")
        print("=" * 70)

        print(f"Test duration         : {elapsed_time:.2f} seconds")

        print(f"Captured frames       : {stats['captured_frames']}")
        print(f"Processed frames      : {stats['processed_frames']}")
        print(f"Displayed frames      : {stats['displayed_frames']}")

        print("-" * 70)

        print(f"Hand detected frames  : {stats['detected_frames']}")
        print(f"No hand frames        : {stats['no_hand_frames']}")
        print(f"One hand frames       : {stats['one_hand_frames']}")
        print(f"Two hand frames       : {stats['two_hand_frames']}")

        print(f"Landmark checks       : {stats['landmark_checks']}")
        print(f"Landmark errors       : {stats['landmark_errors']}")

        print("-" * 70)

        print(f"Average FPS           : {fps:.2f}")
        print(f"Average latency       : {average_latency:.2f} ms")
        print(f"Minimum latency       : {minimum_latency:.2f} ms")
        print(f"Maximum latency       : {maximum_latency:.2f} ms")

        print("-" * 70)

        print(f"Keyboard exit         : {stats['keyboard_exit']}")
        print(f"Automatic exit        : {stats['timeout_exit']}")
        print(f"Restart frames        : {restart_stats['frames']}")
        print(f"Engine running        : {engine.is_running()}")
        print(f"Camera opened         : {camera.is_opened()}")
        print(f"Overlay initialized   : {overlay.window_initialized}")
        print(f"Mouse movements       : {cursor_controller.move_mouse.call_count}")

        print("=" * 70)

        print(f"Integration checks passed: {len(results)}/14")

        if len(results) == 14:

            print("RESULT: ALL INTEGRATION CHECKS PASSED")

        else:

            print("RESULT: INTEGRATION CHECKS PARTIALLY VERIFIED")

        print("=" * 70)


if __name__ == "__main__":
    unittest.main(verbosity=2)
