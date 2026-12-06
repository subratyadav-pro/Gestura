
import unittest

from plugins.plugin_metadata import PluginMetadata
from plugins.plugin_registry import PluginRegistry


class TestPluginRegistry(unittest.TestCase):

    def setUp(self):
        self.registry = PluginRegistry()

        self.camera = PluginMetadata(
            plugin_id="camera",
            name="Camera Module",
            version="1.0.0",
            api_version=1,
            entry_point="core.camera:CameraModule",
            capabilities=("frame_capture",)
        )

        self.hand = PluginMetadata(
            plugin_id="hand",
            name="Hand Detector",
            version="1.0.0",
            api_version=1,
            entry_point="hand.hand_detector:HandDetector",
            capabilities=("hand_tracking", "landmark_detection")
        )

        self.eye = PluginMetadata(
            plugin_id="eye",
            name="Eye Detector",
            version="1.0.0",
            api_version=1,
            entry_point="eye.eye_detector:EyeDetector",
            capabilities=("eye_tracking", "landmark_detection")
        )

        self.overlay = PluginMetadata(
            plugin_id="overlay",
            name="Screen Overlay",
            version="1.0.0",
            api_version=1,
            entry_point="ui.overlay:ScreenStatus",
            capabilities=("frame_display",)
        )

    def register_all(self):
        self.registry.register(self.camera)
        self.registry.register(self.hand)
        self.registry.register(self.eye)
        self.registry.register(self.overlay)

    # ==========================================
    # 1. CONSTRUCTOR
    # ==========================================

    def test_empty_registry(self):
        self.assertEqual(self.registry.count(), 0)
        self.assertEqual(self.registry.get_all(), ())

    def test_registry_instance_isolation(self):
        another_registry = PluginRegistry()

        self.registry.register(self.camera)

        self.assertEqual(self.registry.count(), 1)
        self.assertEqual(another_registry.count(), 0)

    # ==========================================
    # 2. REGISTER
    # ==========================================

    def test_register_single_plugin(self):
        result = self.registry.register(self.camera)

        self.assertIsNone(result)
        self.assertEqual(self.registry.count(), 1)
        self.assertTrue(self.registry.contains("camera"))

    def test_register_multiple_plugins(self):
        self.register_all()

        self.assertEqual(self.registry.count(), 4)

    def test_register_invalid_metadata(self):
        values = [
            None,
            123,
            True,
            "camera",
            [],
            {},
            PluginMetadata
        ]

        for value in values:
            with self.subTest(metadata=value):
                with self.assertRaises(TypeError):
                    self.registry.register(value)

        self.assertEqual(self.registry.count(), 0)

    def test_register_duplicate_plugin(self):
        self.registry.register(self.camera)

        with self.assertRaises(ValueError):
            self.registry.register(self.camera)

        self.assertEqual(self.registry.count(), 1)

    def test_register_duplicate_id_different_version(self):
        self.registry.register(self.camera)

        new_camera = PluginMetadata(
            plugin_id="camera",
            name="New Camera Module",
            version="2.0.0",
            api_version=1,
            entry_point="core.camera:CameraModule"
        )

        with self.assertRaises(ValueError):
            self.registry.register(new_camera)

        self.assertIs(
            self.registry.get("camera"),
            self.camera
        )

    def test_register_unknown_dependency(self):
        metadata = PluginMetadata(
            plugin_id="future",
            name="Future Plugin",
            version="1.0.0",
            api_version=1,
            entry_point="future.module:FuturePlugin",
            dependencies=("unknown_plugin",)
        )

        self.registry.register(metadata)

        self.assertTrue(self.registry.contains("future"))

    def test_register_different_api_version(self):
        metadata = PluginMetadata(
            plugin_id="future",
            name="Future Plugin",
            version="1.0.0",
            api_version=100,
            entry_point="future.module:FuturePlugin"
        )

        self.registry.register(metadata)

        self.assertEqual(
            self.registry.get("future").api_version,
            100
        )

    def test_register_nonexistent_entry_point(self):
        metadata = PluginMetadata(
            plugin_id="fake",
            name="Fake Plugin",
            version="1.0.0",
            api_version=1,
            entry_point="nonexistent.module:FakePlugin"
        )

        self.registry.register(metadata)

        self.assertTrue(self.registry.contains("fake"))

    # ==========================================
    # 3. UNREGISTER
    # ==========================================

    def test_unregister_existing_plugin(self):
        self.registry.register(self.camera)

        result = self.registry.unregister("camera")

        self.assertIsNone(result)
        self.assertFalse(self.registry.contains("camera"))
        self.assertEqual(self.registry.count(), 0)

    def test_unregister_unknown_plugin(self):
        with self.assertRaises(KeyError):
            self.registry.unregister("unknown")

    def test_unregister_invalid_plugin_id_type(self):
        values = [None, 123, True, [], {}, ()]

        for value in values:
            with self.subTest(plugin_id=value):
                with self.assertRaises(TypeError):
                    self.registry.unregister(value)

    def test_unregister_twice(self):
        self.registry.register(self.camera)
        self.registry.unregister("camera")

        with self.assertRaises(KeyError):
            self.registry.unregister("camera")

    def test_unregister_preserves_other_plugins(self):
        self.register_all()

        self.registry.unregister("hand")

        self.assertEqual(
            self.registry.get_all(),
            (self.camera, self.eye, self.overlay)
        )

    def test_reregister_removed_plugin(self):
        self.registry.register(self.camera)
        self.registry.unregister("camera")

        self.registry.register(self.camera)

        self.assertTrue(self.registry.contains("camera"))
        self.assertEqual(self.registry.count(), 1)

    def test_unregister_does_not_remove_dependents(self):
        dependent = PluginMetadata(
            plugin_id="dependent",
            name="Dependent Plugin",
            version="1.0.0",
            api_version=1,
            entry_point="plugins.example:ExamplePlugin",
            dependencies=("camera",)
        )

        self.registry.register(self.camera)
        self.registry.register(dependent)

        self.registry.unregister("camera")

        self.assertTrue(self.registry.contains("dependent"))
        self.assertFalse(self.registry.contains("camera"))

    # ==========================================
    # 4. GET
    # ==========================================

    def test_get_existing_plugin(self):
        self.registry.register(self.camera)

        metadata = self.registry.get("camera")

        self.assertEqual(metadata, self.camera)
        self.assertIsInstance(metadata, PluginMetadata)

    def test_get_returns_original_metadata(self):
        self.registry.register(self.camera)

        self.assertIs(
            self.registry.get("camera"),
            self.camera
        )

    def test_get_unknown_plugin(self):
        with self.assertRaises(KeyError):
            self.registry.get("unknown")

    def test_get_invalid_plugin_id_type(self):
        values = [None, 123, True, [], {}, ()]

        for value in values:
            with self.subTest(plugin_id=value):
                with self.assertRaises(TypeError):
                    self.registry.get(value)

    def test_get_empty_plugin_id(self):
        with self.assertRaises(KeyError):
            self.registry.get("")

    def test_get_case_sensitive(self):
        self.registry.register(self.camera)

        with self.assertRaises(KeyError):
            self.registry.get("Camera")

    # ==========================================
    # 5. CONTAINS
    # ==========================================

    def test_contains_registered_plugin(self):
        self.registry.register(self.camera)

        self.assertIs(
            self.registry.contains("camera"),
            True
        )

    def test_contains_unknown_plugin(self):
        self.assertIs(
            self.registry.contains("unknown"),
            False
        )

    def test_contains_invalid_plugin_id_type(self):
        values = [None, 123, True, [], {}, ()]

        for value in values:
            with self.subTest(plugin_id=value):
                with self.assertRaises(TypeError):
                    self.registry.contains(value)

    def test_contains_empty_plugin_id(self):
        self.assertFalse(self.registry.contains(""))
        self.assertFalse(self.registry.contains("   "))

    def test_contains_case_sensitive(self):
        self.registry.register(self.camera)

        self.assertFalse(self.registry.contains("CAMERA"))
        self.assertTrue(self.registry.contains("camera"))

    def test_contains_after_unregister(self):
        self.registry.register(self.camera)
        self.registry.unregister("camera")

        self.assertFalse(self.registry.contains("camera"))

    # ==========================================
    # 6. GET ALL
    # ==========================================

    def test_get_all_empty_registry(self):
        self.assertEqual(self.registry.get_all(), ())

    def test_get_all_single_plugin(self):
        self.registry.register(self.camera)

        self.assertEqual(
            self.registry.get_all(),
            (self.camera,)
        )

    def test_get_all_multiple_plugins(self):
        self.register_all()

        self.assertEqual(
            self.registry.get_all(),
            (
                self.camera,
                self.hand,
                self.eye,
                self.overlay
            )
        )

    def test_get_all_returns_tuple(self):
        self.register_all()

        self.assertIsInstance(
            self.registry.get_all(),
            tuple
        )

    def test_get_all_preserves_registration_order(self):
        self.registry.register(self.overlay)
        self.registry.register(self.hand)
        self.registry.register(self.camera)

        self.assertEqual(
            self.registry.get_all(),
            (self.overlay, self.hand, self.camera)
        )

    def test_get_all_snapshot_independence(self):
        self.registry.register(self.camera)

        snapshot = self.registry.get_all()

        self.registry.register(self.hand)

        self.assertEqual(snapshot, (self.camera,))
        self.assertEqual(
            self.registry.get_all(),
            (self.camera, self.hand)
        )

    def test_get_all_snapshot_immutable(self):
        self.registry.register(self.camera)

        snapshot = self.registry.get_all()

        with self.assertRaises(TypeError):
            snapshot[0] = self.hand

        self.assertIs(
            self.registry.get("camera"),
            self.camera
        )

    def test_get_all_after_unregister(self):
        self.register_all()
        self.registry.unregister("eye")

        self.assertEqual(
            self.registry.get_all(),
            (self.camera, self.hand, self.overlay)
        )

    # ==========================================
    # 7. FIND BY CAPABILITY
    # ==========================================

    def test_find_single_matching_plugin(self):
        self.register_all()

        result = self.registry.find_by_capability(
            "frame_capture"
        )

        self.assertEqual(result, (self.camera,))

    def test_find_multiple_matching_plugins(self):
        self.register_all()

        result = self.registry.find_by_capability(
            "landmark_detection"
        )

        self.assertEqual(result, (self.hand, self.eye))

    def test_find_unknown_capability(self):
        self.register_all()

        self.assertEqual(
            self.registry.find_by_capability("unknown"),
            ()
        )

    def test_find_in_empty_registry(self):
        self.assertEqual(
            self.registry.find_by_capability("hand_tracking"),
            ()
        )

    def test_find_invalid_capability_types(self):
        values = [None, 123, True, [], {}, ()]

        for value in values:
            with self.subTest(capability=value):
                with self.assertRaises(TypeError):
                    self.registry.find_by_capability(value)

    def test_find_empty_capabilities(self):
        values = ["", " ", "\t", "\n", "   "]

        for value in values:
            with self.subTest(capability=value):
                with self.assertRaises(ValueError):
                    self.registry.find_by_capability(value)

    def test_find_case_sensitive(self):
        self.register_all()

        self.assertEqual(
            self.registry.find_by_capability("HAND_TRACKING"),
            ()
        )

    def test_find_exact_match(self):
        self.register_all()

        values = [
            "hand",
            "tracking",
            " hand_tracking",
            "hand_tracking "
        ]

        for value in values:
            with self.subTest(capability=value):
                self.assertEqual(
                    self.registry.find_by_capability(value),
                    ()
                )

    def test_find_returns_tuple(self):
        self.register_all()

        self.assertIsInstance(
            self.registry.find_by_capability(
                "landmark_detection"
            ),
            tuple
        )

    def test_find_preserves_registration_order(self):
        self.registry.register(self.eye)
        self.registry.register(self.hand)

        self.assertEqual(
            self.registry.find_by_capability(
                "landmark_detection"
            ),
            (self.eye, self.hand)
        )

    def test_find_after_unregister(self):
        self.register_all()

        self.registry.unregister("hand")

        self.assertEqual(
            self.registry.find_by_capability(
                "landmark_detection"
            ),
            (self.eye,)
        )

    def test_find_plugin_without_capabilities(self):
        metadata = PluginMetadata(
            plugin_id="simple",
            name="Simple Plugin",
            version="1.0.0",
            api_version=1,
            entry_point="plugins.simple:SimplePlugin"
        )

        self.registry.register(metadata)

        self.assertEqual(
            self.registry.find_by_capability("anything"),
            ()
        )

    # ==========================================
    # 8. COUNT
    # ==========================================

    def test_count_empty_registry(self):
        self.assertEqual(self.registry.count(), 0)

    def test_count_after_registration(self):
        self.registry.register(self.camera)
        self.assertEqual(self.registry.count(), 1)

        self.registry.register(self.hand)
        self.assertEqual(self.registry.count(), 2)

        self.registry.register(self.eye)
        self.assertEqual(self.registry.count(), 3)

    def test_count_after_unregister(self):
        self.register_all()

        self.registry.unregister("camera")
        self.assertEqual(self.registry.count(), 3)

        self.registry.unregister("hand")
        self.assertEqual(self.registry.count(), 2)

    def test_count_after_removing_all(self):
        self.register_all()

        for metadata in self.registry.get_all():
            self.registry.unregister(metadata.plugin_id)

        self.assertEqual(self.registry.count(), 0)
        self.assertEqual(self.registry.get_all(), ())

    def test_count_after_failed_operations(self):
        self.registry.register(self.camera)

        with self.assertRaises(ValueError):
            self.registry.register(self.camera)

        with self.assertRaises(KeyError):
            self.registry.unregister("unknown")

        with self.assertRaises(TypeError):
            self.registry.register(None)

        self.assertEqual(self.registry.count(), 1)

    # ==========================================
    # 9. REGISTRY INTEGRATION
    # ==========================================

    def test_complete_registry_workflow(self):
        self.assertEqual(self.registry.count(), 0)

        self.register_all()

        self.assertEqual(self.registry.count(), 4)

        self.assertTrue(self.registry.contains("hand"))

        self.assertIs(
            self.registry.get("hand"),
            self.hand
        )

        self.assertEqual(
            self.registry.find_by_capability(
                "landmark_detection"
            ),
            (self.hand, self.eye)
        )

        self.registry.unregister("hand")

        self.assertFalse(self.registry.contains("hand"))

        self.assertEqual(self.registry.count(), 3)

        self.registry.register(self.hand)

        self.assertEqual(self.registry.count(), 4)

        self.assertEqual(
            self.registry.get_all(),
            (
                self.camera,
                self.eye,
                self.overlay,
                self.hand
            )
        )

    def test_read_operations_do_not_modify_registry(self):
        self.register_all()

        original_snapshot = self.registry.get_all()

        self.registry.get("camera")
        self.registry.contains("hand")
        self.registry.count()
        self.registry.get_all()
        self.registry.find_by_capability("landmark_detection")

        self.assertEqual(
            self.registry.get_all(),
            original_snapshot
        )

    def test_failed_operations_preserve_registry(self):
        self.register_all()

        original_snapshot = self.registry.get_all()

        with self.assertRaises(ValueError):
            self.registry.register(self.camera)

        with self.assertRaises(KeyError):
            self.registry.unregister("unknown")

        with self.assertRaises(KeyError):
            self.registry.get("unknown")

        with self.assertRaises(ValueError):
            self.registry.find_by_capability("")

        with self.assertRaises(TypeError):
            self.registry.register(None)

        self.assertEqual(
            self.registry.get_all(),
            original_snapshot
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
