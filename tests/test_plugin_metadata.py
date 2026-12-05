
import unittest
from dataclasses import FrozenInstanceError

from plugins.plugin_metadata import PluginMetadata


class TestPluginMetadata(unittest.TestCase):

    def setUp(self):
        self.valid_data = {
            "plugin_id": "hand",
            "name": "Hand Detector",
            "version": "1.0.0",
            "api_version": 1,
            "entry_point": "hand.hand_detector:HandDetector"
        }

    def create_metadata(self, **kwargs):
        data = self.valid_data.copy()
        data.update(kwargs)
        return PluginMetadata(**data)

    # ==========================================
    # 1. OBJECT CREATION AND IMMUTABILITY
    # ==========================================

    def test_valid_metadata(self):
        metadata = self.create_metadata()

        self.assertEqual(metadata.plugin_id, "hand")
        self.assertEqual(metadata.name, "Hand Detector")
        self.assertEqual(metadata.version, "1.0.0")
        self.assertEqual(metadata.api_version, 1)
        self.assertEqual(
            metadata.entry_point,
            "hand.hand_detector:HandDetector"
        )

    def test_default_values(self):
        metadata = self.create_metadata()

        self.assertEqual(metadata.description, "")
        self.assertEqual(metadata.dependencies, ())
        self.assertEqual(metadata.capabilities, ())

    def test_complete_metadata(self):
        metadata = self.create_metadata(
            description="Real-time hand detection",
            dependencies=("camera",),
            capabilities=("hand_tracking", "landmark_detection")
        )

        self.assertEqual(
            metadata.description,
            "Real-time hand detection"
        )
        self.assertEqual(metadata.dependencies, ("camera",))
        self.assertEqual(
            metadata.capabilities,
            ("hand_tracking", "landmark_detection")
        )

    def test_immutable_metadata(self):
        metadata = self.create_metadata()

        with self.assertRaises(FrozenInstanceError):
            metadata.plugin_id = "camera"

    # ==========================================
    # 2. PLUGIN ID VALIDATION
    # ==========================================

    def test_valid_plugin_ids(self):
        values = [
            "camera",
            "hand",
            "gestura.hand",
            "eye_tracker",
            "hand-detector",
            "camera2",
            "a"
        ]

        for value in values:
            with self.subTest(plugin_id=value):
                metadata = self.create_metadata(plugin_id=value)
                self.assertEqual(metadata.plugin_id, value)

    def test_invalid_plugin_id_types(self):
        values = [123, None, True, [], {}, 1.5]

        for value in values:
            with self.subTest(plugin_id=value):
                with self.assertRaises(TypeError):
                    self.create_metadata(plugin_id=value)

    def test_empty_plugin_ids(self):
        values = ["", " ", "   ", "\t", "\n"]

        for value in values:
            with self.subTest(plugin_id=value):
                with self.assertRaises(ValueError):
                    self.create_metadata(plugin_id=value)

    def test_invalid_plugin_id_formats(self):
        values = [
            "Camera",
            "123camera",
            "camera module",
            "camera@123",
            "_camera",
            ".camera",
            "-camera",
            "camera!",
            " camera",
            "camera ",
            "camera\n"
        ]

        for value in values:
            with self.subTest(plugin_id=value):
                with self.assertRaises(ValueError):
                    self.create_metadata(plugin_id=value)

    # ==========================================
    # 3. NAME VALIDATION
    # ==========================================

    def test_valid_names(self):
        values = ["Camera Module", "Hand Detector", "Eye Tracker"]

        for value in values:
            with self.subTest(name=value):
                metadata = self.create_metadata(name=value)
                self.assertEqual(metadata.name, value)

    def test_invalid_name_types(self):
        values = [123, None, True, [], {}]

        for value in values:
            with self.subTest(name=value):
                with self.assertRaises(TypeError):
                    self.create_metadata(name=value)

    def test_empty_names(self):
        values = ["", " ", "\t", "\n"]

        for value in values:
            with self.subTest(name=value):
                with self.assertRaises(ValueError):
                    self.create_metadata(name=value)

    # ==========================================
    # 4. VERSION VALIDATION
    # ==========================================

    def test_valid_versions(self):
        values = [
            "1.0.0",
            "0.0.0",
            "0.0.1",
            "2.15.3",
            "12.25.100"
        ]

        for value in values:
            with self.subTest(version=value):
                metadata = self.create_metadata(version=value)
                self.assertEqual(metadata.version, value)

    def test_invalid_version_types(self):
        values = [1, 1.5, None, True, []]

        for value in values:
            with self.subTest(version=value):
                with self.assertRaises(TypeError):
                    self.create_metadata(version=value)

    def test_invalid_version_formats(self):
        values = [
            "",
            "1",
            "1.0",
            "1.0.0.0",
            "v1.0.0",
            "01.0.0",
            "1.01.0",
            "1.0.01",
            "-1.0.0",
            "1.a.0",
            "1.0.0-beta",
            "1.0.0+build",
            " 1.0.0",
            "1.0.0 ",
            "1.0.0\n"
        ]

        for value in values:
            with self.subTest(version=value):
                with self.assertRaises(ValueError):
                    self.create_metadata(version=value)

    # ==========================================
    # 5. API VERSION VALIDATION
    # ==========================================

    def test_valid_api_versions(self):
        for value in [1, 2, 10, 100]:
            with self.subTest(api_version=value):
                metadata = self.create_metadata(api_version=value)
                self.assertEqual(metadata.api_version, value)

    def test_invalid_api_version_types(self):
        values = ["1", 1.5, None, [], {}]

        for value in values:
            with self.subTest(api_version=value):
                with self.assertRaises(TypeError):
                    self.create_metadata(api_version=value)

    def test_boolean_api_versions(self):
        for value in [True, False]:
            with self.subTest(api_version=value):
                with self.assertRaises(TypeError):
                    self.create_metadata(api_version=value)

    def test_non_positive_api_versions(self):
        for value in [0, -1, -100]:
            with self.subTest(api_version=value):
                with self.assertRaises(ValueError):
                    self.create_metadata(api_version=value)

    # ==========================================
    # 6. ENTRY POINT VALIDATION
    # ==========================================

    def test_valid_entry_points(self):
        values = [
            "core.camera:CameraModule",
            "camera:CameraModule",
            "vision.hand.detector:HandDetector",
            "plugins.custom.detector:CustomPlugin",
            "ui.overlay:ScreenStatus",
            "module_name:create_plugin"
        ]

        for value in values:
            with self.subTest(entry_point=value):
                metadata = self.create_metadata(entry_point=value)
                self.assertEqual(metadata.entry_point, value)

    def test_invalid_entry_point_types(self):
        values = [123, None, True, [], {}]

        for value in values:
            with self.subTest(entry_point=value):
                with self.assertRaises(TypeError):
                    self.create_metadata(entry_point=value)

    def test_invalid_colon_count(self):
        values = [
            "",
            "core.camera",
            "core.camera:CameraModule:Extra",
            "::"
        ]

        for value in values:
            with self.subTest(entry_point=value):
                with self.assertRaises(ValueError):
                    self.create_metadata(entry_point=value)

    def test_invalid_module_paths(self):
        values = [
            ":CameraModule",
            "core..camera:CameraModule",
            ".core.camera:CameraModule",
            "core.camera.:CameraModule",
            "123camera:CameraModule",
            "core.camera-module:CameraModule",
            "core.camera module:CameraModule"
        ]

        for value in values:
            with self.subTest(entry_point=value):
                with self.assertRaises(ValueError):
                    self.create_metadata(entry_point=value)

    def test_invalid_attribute_names(self):
        values = [
            "core.camera:",
            "core.camera:123Camera",
            "core.camera:Camera-Module",
            "core.camera:Camera Module",
            "core.camera:Camera.Module",
            "core.camera:CameraModule "
        ]

        for value in values:
            with self.subTest(entry_point=value):
                with self.assertRaises(ValueError):
                    self.create_metadata(entry_point=value)

    def test_reserved_module_keywords(self):
        values = [
            "class.camera:CameraModule",
            "core.import:CameraModule",
            "core.for:CameraModule",
            "def:CameraModule"
        ]

        for value in values:
            with self.subTest(entry_point=value):
                with self.assertRaises(ValueError):
                    self.create_metadata(entry_point=value)

    def test_reserved_attribute_keywords(self):
        values = [
            "core.camera:class",
            "core.camera:import",
            "core.camera:def",
            "core.camera:True"
        ]

        for value in values:
            with self.subTest(entry_point=value):
                with self.assertRaises(ValueError):
                    self.create_metadata(entry_point=value)

    def test_nonexistent_entry_point_allowed(self):
        entry = "nonexistent_package.nonexistent_module:FakePlugin"

        metadata = self.create_metadata(entry_point=entry)

        self.assertEqual(metadata.entry_point, entry)

    # ==========================================
    # 7. DESCRIPTION VALIDATION
    # ==========================================

    def test_valid_descriptions(self):
        values = [
            "",
            " ",
            "Real-time hand detection",
            "Gestura plugin"
        ]

        for value in values:
            with self.subTest(description=value):
                metadata = self.create_metadata(description=value)
                self.assertEqual(metadata.description, value)

    def test_invalid_description_types(self):
        values = [123, None, True, [], {}, ()]

        for value in values:
            with self.subTest(description=value):
                with self.assertRaises(TypeError):
                    self.create_metadata(description=value)

    # ==========================================
    # 8. DEPENDENCIES VALIDATION
    # ==========================================

    def test_valid_dependencies(self):
        values = [
            (),
            ("camera",),
            ("camera", "overlay"),
            ("gestura.camera", "eye_tracker")
        ]

        for value in values:
            with self.subTest(dependencies=value):
                metadata = self.create_metadata(dependencies=value)
                self.assertEqual(metadata.dependencies, value)

    def test_invalid_dependencies_container(self):
        values = [
            ["camera"],
            "camera",
            None,
            123,
            {"camera"},
            {}
        ]

        for value in values:
            with self.subTest(dependencies=value):
                with self.assertRaises(TypeError):
                    self.create_metadata(dependencies=value)

    def test_invalid_dependency_element_types(self):
        values = [
            (123,),
            (None,),
            (True,),
            ("camera", []),
            ("camera", {})
        ]

        for value in values:
            with self.subTest(dependencies=value):
                with self.assertRaises(TypeError):
                    self.create_metadata(dependencies=value)

    def test_invalid_dependency_formats(self):
        values = [
            ("",),
            (" ",),
            ("Camera",),
            ("123camera",),
            ("camera module",),
            ("camera@",)
        ]

        for value in values:
            with self.subTest(dependencies=value):
                with self.assertRaises(ValueError):
                    self.create_metadata(dependencies=value)

    def test_duplicate_dependencies(self):
        values = [
            ("camera", "camera"),
            ("camera", "overlay", "camera")
        ]

        for value in values:
            with self.subTest(dependencies=value):
                with self.assertRaises(ValueError):
                    self.create_metadata(dependencies=value)

    def test_self_dependency(self):
        values = [
            ("hand",),
            ("camera", "hand")
        ]

        for value in values:
            with self.subTest(dependencies=value):
                with self.assertRaises(ValueError):
                    self.create_metadata(dependencies=value)

    def test_unknown_dependency_allowed(self):
        metadata = self.create_metadata(
            dependencies=("future_plugin",)
        )

        self.assertEqual(
            metadata.dependencies,
            ("future_plugin",)
        )

    # ==========================================
    # 9. CAPABILITIES VALIDATION
    # ==========================================

    def test_valid_capabilities(self):
        values = [
            (),
            ("hand_tracking",),
            ("hand_tracking", "landmark_detection")
        ]

        for value in values:
            with self.subTest(capabilities=value):
                metadata = self.create_metadata(capabilities=value)
                self.assertEqual(metadata.capabilities, value)

    def test_invalid_capabilities_container(self):
        values = [
            ["hand_tracking"],
            "hand_tracking",
            None,
            123,
            {}
        ]

        for value in values:
            with self.subTest(capabilities=value):
                with self.assertRaises(TypeError):
                    self.create_metadata(capabilities=value)

    def test_invalid_capability_element_types(self):
        values = [
            (123,),
            (None,),
            (True,),
            ("hand_tracking", []),
            ("hand_tracking", {})
        ]

        for value in values:
            with self.subTest(capabilities=value):
                with self.assertRaises(TypeError):
                    self.create_metadata(capabilities=value)

    def test_empty_capabilities(self):
        values = [
            ("",),
            (" ",),
            ("\t",),
            ("\n",)
        ]

        for value in values:
            with self.subTest(capabilities=value):
                with self.assertRaises(ValueError):
                    self.create_metadata(capabilities=value)

    def test_duplicate_capabilities(self):
        values = [
            ("hand_tracking", "hand_tracking"),
            ("tracking", "detection", "tracking")
        ]

        for value in values:
            with self.subTest(capabilities=value):
                with self.assertRaises(ValueError):
                    self.create_metadata(capabilities=value)


if __name__ == "__main__":
    unittest.main(verbosity=2)
