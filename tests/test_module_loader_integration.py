
import unittest
import time
import cv2

from app.module_loader import ModuleLoader
from app.mode import GesturaMode
from core.base_module import BaseModule


class TestModuleLoaderIntegration(unittest.TestCase):

    def setUp(self):
        self.loader = ModuleLoader()
        self.passed_checks = 0

    def tearDown(self):
        result = self.loader.unload_modules()
        self.assertTrue(result, "Final cleanup failed")

    def passed(self, message):
        self.passed_checks += 1
        print(f"[PASS {self.passed_checks:02d}] {message}")

    def test_real_module_integration(self):

        start_time = time.perf_counter()

        print("\n" + "=" * 60)
        print("GESTURA MODULE LOADER INTEGRATION TEST")
        print("=" * 60)

        # -----------------------------------------
        # 1. Verify module registrations
        # -----------------------------------------

        expected = {
            "camera", "hand", "interaction", "overlay"
        }

        self.assertEqual(
            set(self.loader.module_registry),
            expected
        )

        self.passed("Default module registrations")

        # -----------------------------------------
        # 2. Load HAND_GESTURE mode
        # -----------------------------------------

        required = self.loader.get_required_modules(
            GesturaMode.HAND_GESTURE
        )

        modules = self.loader.load_modules(required)

        self.assertIsNotNone(modules)
        self.assertEqual(set(modules), set(required))

        self.passed("HAND_GESTURE modules loaded")

        camera = modules["camera"]
        hand = modules["hand"]
        overlay = modules["overlay"]

        # -----------------------------------------
        # 3. Verify BaseModule inheritance
        # -----------------------------------------

        for name, module in modules.items():
            self.assertIsInstance(
                module,
                BaseModule,
                f"{name} does not inherit BaseModule"
            )

        self.passed("BaseModule interface compatibility")

        # -----------------------------------------
        # 4. Camera initialization
        # -----------------------------------------

        self.assertTrue(camera.is_opened())

        self.passed("Camera initialized")

        # -----------------------------------------
        # 5. Real frame capture
        # -----------------------------------------

        ret, frame = camera.read()

        self.assertTrue(ret)
        self.assertIsNotNone(frame)
        self.assertGreater(frame.size, 0)

        print(f"Camera resolution: {frame.shape}")

        self.passed("Real camera frame captured")

        # -----------------------------------------
        # 6. HandDetector initialization
        # -----------------------------------------

        self.assertIsNotNone(hand.hands)

        self.passed("MediaPipe Hands initialized")

        # -----------------------------------------
        # 7. Hand detection execution
        # -----------------------------------------

        hand.detect(frame)
        result = hand.get_result()

        self.assertIsNotNone(result)

        self.passed("Hand detection pipeline executed")

        # -----------------------------------------
        # 8. Overlay initialization
        # -----------------------------------------

        self.assertTrue(overlay.window_initialized)

        self.passed("Overlay initialized")

        # -----------------------------------------
        # 9. Real processing and display
        # -----------------------------------------

        print("\nStarting live processing test...")
        print("Show your hands to the camera.")
        print("The test runs for 10 seconds.")
        print("Press Q to finish early.\n")

        frames = 0
        detected_frames = 0
        total_hands = 0
        landmark_checks = 0
        processing_times = []

        loop_start = time.perf_counter()

        while time.perf_counter() - loop_start < 10:

            ret, frame = camera.read()

            self.assertTrue(ret)
            self.assertIsNotNone(frame)
            self.assertGreater(frame.size, 0)

            processing_start = time.perf_counter()

            frame = cv2.flip(frame, 1)

            hand.detect(frame)
            result = hand.get_result()

            self.assertIsNotNone(result)

            if result.multi_hand_landmarks:

                detected_frames += 1

                for landmarks in result.multi_hand_landmarks:

                    total_hands += 1

                    self.assertEqual(
                        len(landmarks.landmark),
                        21
                    )

                    landmark_checks += 1

                    overlay.draw_hand(frame, landmarks)

            processing_times.append(
                (time.perf_counter() - processing_start)
                * 1000
            )

            frames += 1

            elapsed = time.perf_counter() - loop_start
            fps = frames / elapsed

            cv2.putText(
                frame,
                f"FPS: {fps:.2f}",
                (10, 30),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.7,
                (0, 255, 0),
                2
            )

            self.assertTrue(overlay.show_frame(frame))

            if overlay.check_exit():
                print("Manual exit requested.")
                break

        duration = time.perf_counter() - loop_start

        self.assertGreater(frames, 0)

        self.passed("Live frame processing and display")

        # -----------------------------------------
        # 10. Duplicate loading prevention
        # -----------------------------------------

        duplicate = self.loader.load_modules(required)

        self.assertIsNone(duplicate)
        self.assertTrue(camera.is_opened())

        for name in required:
            self.assertIs(
                self.loader.get_loaded_modules()[name],
                modules[name]
            )

        self.passed("Duplicate loading rejected")

        # -----------------------------------------
        # 11. Unload all modules
        # -----------------------------------------

        unload_result = self.loader.unload_modules()

        self.assertTrue(unload_result)
        self.assertEqual(
            self.loader.get_loaded_modules(),
            {}
        )

        self.passed("All modules unloaded")

        # -----------------------------------------
        # 12. Camera cleanup
        # -----------------------------------------

        self.assertFalse(camera.is_opened())
        self.assertIsNone(camera.camera)

        self.passed("Camera resource released")

        # -----------------------------------------
        # 13. HandDetector cleanup
        # -----------------------------------------

        self.assertIsNone(hand.hands)
        self.assertIsNone(hand.result)
        self.assertIsNone(hand.frame)

        self.passed("HandDetector resources released")

        # -----------------------------------------
        # 14. Overlay cleanup
        # -----------------------------------------

        self.assertFalse(overlay.window_initialized)

        self.passed("Overlay cleanup completed")

        # -----------------------------------------
        # 15. Repeated unloading
        # -----------------------------------------

        self.assertTrue(self.loader.unload_modules())
        self.assertEqual(
            self.loader.get_loaded_modules(),
            {}
        )

        self.passed("Repeated unloading is safe")

        # -----------------------------------------
        # 16. Reload fresh instances
        # -----------------------------------------

        new_modules = self.loader.load_modules(required)

        self.assertIsNotNone(new_modules)

        for name in required:
            self.assertIsNot(
                modules[name],
                new_modules[name]
            )

        self.passed("Fresh module instances created")

        # -----------------------------------------
        # 17. Functionality after reloading
        # -----------------------------------------

        new_camera = new_modules["camera"]
        new_hand = new_modules["hand"]
        new_overlay = new_modules["overlay"]

        self.assertTrue(new_camera.is_opened())
        self.assertIsNotNone(new_hand.hands)
        self.assertTrue(new_overlay.window_initialized)

        reload_frames = 0

        for _ in range(10):

            ret, frame = new_camera.read()

            self.assertTrue(ret)
            self.assertIsNotNone(frame)

            frame = cv2.flip(frame, 1)

            new_hand.detect(frame)
            result = new_hand.get_result()

            self.assertIsNotNone(result)

            if result.multi_hand_landmarks:
                for landmarks in result.multi_hand_landmarks:
                    new_overlay.draw_hand(frame, landmarks)

            self.assertTrue(new_overlay.show_frame(frame))

            new_overlay.check_exit()

            reload_frames += 1

        self.assertEqual(reload_frames, 10)

        self.passed("Reloaded modules functioning correctly")

        self.assertTrue(self.loader.unload_modules())

        # -----------------------------------------
        # 18. Unsupported mode preflight
        # -----------------------------------------

        unsupported_modes = [
            GesturaMode.EYE_GAZE,
            GesturaMode.SMART_SCREEN,
            GesturaMode.GESTURE_COMMAND,
            GesturaMode.COMBINED
        ]

        # Track factory execution without changing
        # the original module implementations.

        from unittest.mock import Mock, patch

        for mode in unsupported_modes:

            with self.subTest(mode=mode.name):

                tracked_factories = {
                    name: Mock(wraps=factory)
                    for name, factory
                    in self.loader.module_registry.items()
                }

                with patch.dict(
                    self.loader.module_registry,
                    tracked_factories
                ):

                    required_modules = (
                        self.loader.get_required_modules(mode)
                    )

                    result = self.loader.load_modules(
                        required_modules
                    )

                    self.assertIsNone(result)

                    self.assertEqual(
                        self.loader.get_loaded_modules(),
                        {}
                    )

                    for factory in tracked_factories.values():
                        factory.assert_not_called()

                print(f"Correctly rejected: {mode.name}")

        self.passed(
            "Unsupported modes rejected before allocation"
        )

        # -----------------------------------------
        # 19. Final resource verification
        # -----------------------------------------

        self.assertTrue(self.loader.unload_modules())

        self.assertEqual(
            self.loader.get_loaded_modules(),
            {}
        )

        self.assertFalse(new_camera.is_opened())
        self.assertIsNone(new_camera.camera)

        self.assertIsNone(new_hand.hands)
        self.assertIsNone(new_hand.result)
        self.assertIsNone(new_hand.frame)

        self.assertFalse(new_overlay.window_initialized)

        self.passed("Final resource cleanup verified")

        # -----------------------------------------
        # PERFORMANCE REPORT
        # -----------------------------------------

        total_duration = time.perf_counter() - start_time

        avg_fps = frames / duration

        avg_processing = (
            sum(processing_times) / len(processing_times)
        )

        detection_percentage = (
            detected_frames / frames
        ) * 100

        print("\n" + "=" * 60)
        print("MODULE LOADER INTEGRATION REPORT")
        print("=" * 60)

        print(f"Passed checks       : {self.passed_checks}/19")
        print(f"Total test duration : {total_duration:.2f}s")
        print(f"Live loop duration  : {duration:.2f}s")
        print(f"Frames processed    : {frames}")
        print(f"Detected frames     : {detected_frames}")
        print(f"No-hand frames      : {frames - detected_frames}")
        print(f"Detection frequency : {detection_percentage:.2f}%")
        print(f"Total hands observed: {total_hands}")
        print(f"Landmark checks     : {landmark_checks}")
        print(f"Average FPS         : {avg_fps:.2f}")
        print(f"Average processing  : {avg_processing:.2f}ms")
        print(f"Minimum processing  : {min(processing_times):.2f}ms")
        print(f"Maximum processing  : {max(processing_times):.2f}ms")
        print(f"Reloaded frames     : {reload_frames}")
        print(f"Camera active       : {new_camera.is_opened()}")
        print(f"Hand detector active: {new_hand.hands is not None}")
        print(f"Overlay active      : {new_overlay.window_initialized}")
        print(f"Remaining modules   : {len(self.loader.loaded_modules)}")

        if detected_frames == 0:
            print(
                "WARNING: No hands detected. "
                "Landmark detection remains unverified."
            )

        print("=" * 60)

        self.assertEqual(self.passed_checks, 19)


if __name__ == "__main__":
    unittest.main(verbosity=2)
