
import unittest
from unittest.mock import Mock

from app.module_loader import ModuleLoader
from app.mode import GesturaMode
from core.base_module import BaseModule

# ==========================================
# FAKE MODULE FOR TESTING
# ==========================================

class FakeModule(BaseModule):

    def __init__(
        self,
        name="fake",
        events=None,
        init_result=True,
        cleanup_result=True,
        init_error=False,
        cleanup_error=False
    ):
        self.name = name
        self.events = events if events is not None else []
        self.init_result = init_result
        self.cleanup_result = cleanup_result
        self.init_error = init_error
        self.cleanup_error = cleanup_error

        self.initialize_calls = 0
        self.cleanup_calls = 0

    def initialize(self):
        self.initialize_calls += 1
        self.events.append(f"initialize:{self.name}")

        if self.init_error:
            raise RuntimeError("Initialization exception")

        return self.init_result

    def cleanup(self):
        self.cleanup_calls += 1
        self.events.append(f"cleanup:{self.name}")

        if self.cleanup_error:
            raise RuntimeError("Cleanup exception")

        return self.cleanup_result

# ==========================================
# MODULE LOADER TESTS
# ==========================================

class TestModuleLoader(unittest.TestCase):

    def setUp(self):
        self.loader = ModuleLoader()
        self.events = []

    def tearDown(self):
        self.loader.unload_modules()

    def register_fake(self, name, **kwargs):
        module = FakeModule(
            name=name,
            events=self.events,
            **kwargs
        )

        factory = Mock(return_value=module)

        self.loader.register_module(name, factory)

        return module, factory

    # ======================================
    # GROUP 1: CONSTRUCTOR AND REGISTRATION
    # ======================================

    def test_01_default_registry(self):
        expected = {
            "camera",
            "hand",
            "interaction",
            "overlay"
        }

        self.assertEqual(
            set(self.loader.module_registry),
            expected
        )

        for factory in self.loader.module_registry.values():
            self.assertTrue(callable(factory))

    def test_02_initial_loaded_modules_empty(self):
        self.assertEqual(self.loader.loaded_modules, {})

    def test_03_register_valid_factory(self):
        self.loader.register_module("fake", FakeModule)

        self.assertIs(
            self.loader.module_registry["fake"],
            FakeModule
        )

    def test_04_duplicate_registration(self):
        with self.assertRaises(ValueError):
            self.loader.register_module("camera", FakeModule)

    def test_05_empty_module_name(self):
        with self.assertRaises(ValueError):
            self.loader.register_module("", FakeModule)

    def test_06_whitespace_module_name(self):
        with self.assertRaises(ValueError):
            self.loader.register_module("   ", FakeModule)

    def test_07_invalid_module_name_type(self):
        for name in [None, 123, [], {}]:
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    self.loader.register_module(
                        name, FakeModule
                    )

    def test_08_non_callable_factory(self):
        with self.assertRaises(TypeError):
            self.loader.register_module("fake", 123)

    # ======================================
    # GROUP 2: MODE REQUIREMENTS
    # ======================================

    def test_09_hand_gesture_requirements(self):
        self.assertEqual(
            self.loader.get_required_modules(
                GesturaMode.HAND_GESTURE
            ),
            ["camera", "hand", "overlay"]
        )

    def test_10_virtual_mouse_requirements(self):
        self.assertEqual(
            self.loader.get_required_modules(
                GesturaMode.VIRTUAL_MOUSE
            ),
            ["camera", "hand", "overlay"]
        )

    def test_11_eye_gaze_requirements(self):
        self.assertEqual(
            self.loader.get_required_modules(
                GesturaMode.EYE_GAZE
            ),
            ["camera", "eye", "overlay"]
        )

    def test_12_smart_screen_requirements(self):
        self.assertEqual(
            self.loader.get_required_modules(
                GesturaMode.SMART_SCREEN
            ),
            ["camera", "eye", "screen", "overlay"]
        )

    def test_13_gesture_command_requirements(self):
        self.assertEqual(
            self.loader.get_required_modules(
                GesturaMode.GESTURE_COMMAND
            ),
            [
                "camera", "hand", "gesture",
                "interaction", "overlay"
            ]
        )

    def test_14_combined_requirements(self):
        self.assertEqual(
            self.loader.get_required_modules(
                GesturaMode.COMBINED
            ),
            [
                "camera", "hand", "eye",
                "screen", "gesture",
                "interaction", "overlay"
            ]
        )

    def test_15_invalid_mode(self):
        with self.assertRaises(ValueError):
            self.loader.get_required_modules("INVALID")

    # ======================================
    # GROUP 3: MODULE LOADING
    # ======================================

    def test_16_successful_loading(self):
        first, factory1 = self.register_fake("first")
        second, factory2 = self.register_fake("second")

        result = self.loader.load_modules(
            ["first", "second"]
        )

        self.assertIsNotNone(result)
        self.assertEqual(len(result), 2)

        self.assertIs(result["first"], first)
        self.assertIs(result["second"], second)

        factory1.assert_called_once_with()
        factory2.assert_called_once_with()

        self.assertEqual(first.initialize_calls, 1)
        self.assertEqual(second.initialize_calls, 1)

    def test_17_initialization_order(self):
        self.register_fake("first")
        self.register_fake("second")
        self.register_fake("third")

        self.loader.load_modules(
            ["first", "second", "third"]
        )

        self.assertEqual(
            self.events,
            [
                "initialize:first",
                "initialize:second",
                "initialize:third"
            ]
        )

    def test_18_empty_requirements(self):
        result = self.loader.load_modules([])

        self.assertIsNone(result)
        self.assertEqual(self.loader.loaded_modules, {})

    def test_19_duplicate_requirements(self):
        module, factory = self.register_fake("first")

        result = self.loader.load_modules(
            ["first", "first"]
        )

        self.assertIsNone(result)
        factory.assert_not_called()
        self.assertEqual(self.loader.loaded_modules, {})

    def test_20_missing_module_preflight(self):
        module, factory = self.register_fake("first")

        result = self.loader.load_modules(
            ["first", "missing"]
        )

        self.assertIsNone(result)
        factory.assert_not_called()
        self.assertEqual(module.initialize_calls, 0)
        self.assertEqual(self.loader.loaded_modules, {})

    def test_21_repeated_loading_rejected(self):
        module, factory = self.register_fake("first")

        first_result = self.loader.load_modules(["first"])
        second_result = self.loader.load_modules(["first"])

        self.assertIsNotNone(first_result)
        self.assertIsNone(second_result)

        factory.assert_called_once_with()
        self.assertEqual(module.initialize_calls, 1)
        self.assertIs(
            self.loader.loaded_modules["first"],
            module
        )

    def test_22_dictionary_ownership(self):
        module, _ = self.register_fake("first")

        result = self.loader.load_modules(["first"])

        self.assertIsNotNone(result)
        self.assertIsNot(
            result,
            self.loader.loaded_modules
        )

        result.clear()

        self.assertIn("first", self.loader.loaded_modules)

        copied = self.loader.get_loaded_modules()

        self.assertIsNot(
            copied,
            self.loader.loaded_modules
        )

        self.assertIs(copied["first"], module)

        copied.clear()

        self.assertIn("first", self.loader.loaded_modules)

    # ======================================
    # GROUP 4: FAILURE ROLLBACK
    # ======================================

    def test_23_factory_exception(self):
        first, _ = self.register_fake("first")

        broken_factory = Mock(
            side_effect=RuntimeError("Factory failed")
        )

        self.loader.register_module(
            "broken", broken_factory
        )

        result = self.loader.load_modules(
            ["first", "broken"]
        )

        self.assertIsNone(result)
        self.assertEqual(first.initialize_calls, 0)
        self.assertEqual(first.cleanup_calls, 1)
        self.assertEqual(self.loader.loaded_modules, {})

    def test_24_invalid_module_instance(self):
        first, _ = self.register_fake("first")

        self.loader.register_module(
            "invalid",
            lambda: object()
        )

        result = self.loader.load_modules(
            ["first", "invalid"]
        )

        self.assertIsNone(result)
        self.assertEqual(first.cleanup_calls, 1)
        self.assertEqual(self.loader.loaded_modules, {})

    def test_25_initialization_returns_false(self):
        first, _ = self.register_fake("first")

        second, _ = self.register_fake(
            "second",
            init_result=False
        )

        result = self.loader.load_modules(
            ["first", "second"]
        )

        self.assertIsNone(result)
        self.assertEqual(first.cleanup_calls, 1)
        self.assertEqual(second.cleanup_calls, 1)
        self.assertEqual(self.loader.loaded_modules, {})

    def test_26_invalid_initialization_results(self):
        for invalid_result in [None, 1, "success"]:
            with self.subTest(result=invalid_result):
                loader = ModuleLoader()

                module = FakeModule(
                    init_result=invalid_result
                )

                loader.register_module(
                    "fake", lambda: module
                )

                result = loader.load_modules(["fake"])

                self.assertIsNone(result)
                self.assertEqual(module.cleanup_calls, 1)
                self.assertEqual(loader.loaded_modules, {})

    def test_27_initialization_exception(self):
        first, _ = self.register_fake("first")

        second, _ = self.register_fake(
            "second",
            init_error=True
        )

        third, _ = self.register_fake("third")

        result = self.loader.load_modules(
            ["first", "second", "third"]
        )

        self.assertIsNone(result)

        self.assertEqual(first.cleanup_calls, 1)
        self.assertEqual(second.cleanup_calls, 1)
        self.assertEqual(third.cleanup_calls, 1)

        self.assertEqual(third.initialize_calls, 0)
        self.assertEqual(self.loader.loaded_modules, {})

    def test_28_rollback_reverse_order(self):
        self.register_fake("first")
        self.register_fake("second")

        self.register_fake(
            "third",
            init_result=False
        )

        result = self.loader.load_modules(
            ["first", "second", "third"]
        )

        self.assertIsNone(result)

        self.assertEqual(
            self.events,
            [
                "initialize:first",
                "initialize:second",
                "initialize:third",
                "cleanup:third",
                "cleanup:second",
                "cleanup:first"
            ]
        )

    def test_29_failed_rollback_retains_module(self):
        first, _ = self.register_fake("first")

        broken, _ = self.register_fake(
            "broken",
            init_result=False,
            cleanup_result=False
        )

        result = self.loader.load_modules(
            ["first", "broken"]
        )

        self.assertIsNone(result)

        self.assertNotIn(
            "first", self.loader.loaded_modules
        )

        self.assertIs(
            self.loader.loaded_modules["broken"],
            broken
        )

        self.assertEqual(first.cleanup_calls, 1)
        self.assertEqual(broken.cleanup_calls, 1)

        # Simulate successful cleanup on retry.
        broken.cleanup_result = True

        self.assertTrue(self.loader.unload_modules())
        self.assertEqual(self.loader.loaded_modules, {})

    # ======================================
    # GROUP 5: RESOURCE CLEANUP
    # ======================================

    def test_30_cleanup_returns_true(self):
        module, _ = self.register_fake("first")

        self.loader.load_modules(["first"])

        result = self.loader.unload_modules()

        self.assertTrue(result)
        self.assertEqual(module.cleanup_calls, 1)
        self.assertEqual(self.loader.loaded_modules, {})

    def test_31_cleanup_returns_none(self):
        module, _ = self.register_fake(
            "first",
            cleanup_result=None
        )

        self.loader.load_modules(["first"])

        self.assertTrue(self.loader.unload_modules())
        self.assertEqual(module.cleanup_calls, 1)
        self.assertEqual(self.loader.loaded_modules, {})

    def test_32_cleanup_returns_false(self):
        module, _ = self.register_fake(
            "first",
            cleanup_result=False
        )

        self.loader.load_modules(["first"])

        result = self.loader.unload_modules()

        self.assertFalse(result)
        self.assertEqual(module.cleanup_calls, 1)

        self.assertIs(
            self.loader.loaded_modules["first"],
            module
        )

        module.cleanup_result = True

    def test_33_cleanup_exception(self):
        module, _ = self.register_fake(
            "first",
            cleanup_error=True
        )

        self.loader.load_modules(["first"])

        result = self.loader.unload_modules()

        self.assertFalse(result)
        self.assertEqual(module.cleanup_calls, 1)

        self.assertIs(
            self.loader.loaded_modules["first"],
            module
        )

        module.cleanup_error = False

    def test_34_continue_cleanup_after_failure(self):
        first, _ = self.register_fake("first")

        second, _ = self.register_fake(
            "second",
            cleanup_result=False
        )

        third, _ = self.register_fake("third")

        self.loader.load_modules(
            ["first", "second", "third"]
        )

        self.events.clear()

        result = self.loader.unload_modules()

        self.assertFalse(result)

        self.assertEqual(
            self.events,
            [
                "cleanup:third",
                "cleanup:second",
                "cleanup:first"
            ]
        )

        self.assertEqual(
            set(self.loader.loaded_modules),
            {"second"}
        )

        self.assertEqual(first.cleanup_calls, 1)
        self.assertEqual(second.cleanup_calls, 1)
        self.assertEqual(third.cleanup_calls, 1)

        second.cleanup_result = True

    def test_35_unload_empty_dictionary(self):
        self.assertTrue(self.loader.unload_modules())
        self.assertEqual(self.loader.loaded_modules, {})

    def test_36_reload_after_cleanup(self):
        factory = Mock(
            side_effect=lambda: FakeModule(
                name="reload",
                events=self.events
            )
        )

        self.loader.register_module("reload", factory)

        first_result = self.loader.load_modules(["reload"])

        self.assertIsNotNone(first_result)
        first_instance = first_result["reload"]

        self.assertTrue(self.loader.unload_modules())

        second_result = self.loader.load_modules(["reload"])

        self.assertIsNotNone(second_result)
        second_instance = second_result["reload"]

        self.assertIsNot(first_instance, second_instance)
        self.assertEqual(factory.call_count, 2)

        self.assertEqual(first_instance.cleanup_calls, 1)
        self.assertEqual(second_instance.initialize_calls, 1)

if __name__ == "__main__":
    unittest.main(verbosity=2)