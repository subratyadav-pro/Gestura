
import unittest
import importlib

from types import ModuleType
from unittest.mock import patch, Mock

from plugins.plugin_metadata import PluginMetadata
from plugins.plugin_loader import PluginLoader
from core.base_module import BaseModule


# ==========================================
# DUMMY PLUGIN IMPLEMENTATION
# ==========================================

class DummyPlugin(BaseModule):

    def __init__(self):
        self.initialized = False

    def initialize(self):
        self.initialized = True
        return True

    def cleanup(self):
        self.initialized = False
        return True


def dummy_factory():
    return DummyPlugin()


class TestPluginLoader(unittest.TestCase):

    def setUp(self):
        self.loader = PluginLoader()

        self.valid_data = {
            "plugin_id": "dummy",
            "name": "Dummy Plugin",
            "version": "1.0.0",
            "api_version": 1,
            "entry_point": "dummy_module:DummyPlugin"
        }

        self.fake_module = ModuleType("dummy_module")

        self.fake_module.DummyPlugin = DummyPlugin
        self.fake_module.dummy_factory = dummy_factory
        self.fake_module.number = 100
        self.fake_module.text = "Not callable"
        self.fake_module.empty = None

    def create_metadata(self, **kwargs):
        data = self.valid_data.copy()
        data.update(kwargs)
        return PluginMetadata(**data)

    # ==========================================
    # 1. CONSTRUCTOR
    # ==========================================

    def test_default_api_version(self):
        loader = PluginLoader()
        self.assertEqual(loader._supported_api_version, 1)

    def test_custom_api_version(self):
        loader = PluginLoader(2)
        self.assertEqual(loader._supported_api_version, 2)

    def test_valid_supported_api_versions(self):
        for version in [1, 2, 10, 100]:
            with self.subTest(version=version):
                loader = PluginLoader(version)
                self.assertEqual(
                    loader._supported_api_version,
                    version
                )

    def test_invalid_supported_api_version_types(self):
        values = ["1", None, 1.5, [], {}, ()]

        for value in values:
            with self.subTest(version=value):
                with self.assertRaises(TypeError):
                    PluginLoader(value)

    def test_boolean_supported_api_versions(self):
        for value in [True, False]:
            with self.subTest(version=value):
                with self.assertRaises(TypeError):
                    PluginLoader(value)

    def test_non_positive_supported_api_versions(self):
        for value in [0, -1, -100]:
            with self.subTest(version=value):
                with self.assertRaises(ValueError):
                    PluginLoader(value)

    # ==========================================
    # 2. API COMPATIBILITY
    # ==========================================

    def test_compatible_plugin(self):
        metadata = self.create_metadata()

        result = self.loader.validate_compatibility(metadata)

        self.assertIsNone(result)

    def test_incompatible_plugin(self):
        metadata = self.create_metadata(api_version=2)

        with self.assertRaises(ValueError):
            self.loader.validate_compatibility(metadata)

    def test_older_api_version_rejected(self):
        loader = PluginLoader(2)
        metadata = self.create_metadata(api_version=1)

        with self.assertRaises(ValueError):
            loader.validate_compatibility(metadata)

    def test_custom_api_compatibility(self):
        loader = PluginLoader(5)
        metadata = self.create_metadata(api_version=5)

        self.assertIsNone(
            loader.validate_compatibility(metadata)
        )

    def test_compatibility_invalid_metadata_type(self):
        values = [None, "dummy", 123, True, [], {}]

        for value in values:
            with self.subTest(metadata=value):
                with self.assertRaises(TypeError):
                    self.loader.validate_compatibility(value)

    def test_plugin_version_does_not_affect_compatibility(self):
        metadata = self.create_metadata(
            version="10.25.100",
            api_version=1
        )

        self.assertIsNone(
            self.loader.validate_compatibility(metadata)
        )

    # ==========================================
    # 3. ENTRY POINT PARSING
    # ==========================================

    def test_parse_simple_entry_point(self):
        metadata = self.create_metadata(
            entry_point="dummy_module:DummyPlugin"
        )

        result = self.loader.parse_entry_point(metadata)

        self.assertEqual(
            result,
            ("dummy_module", "DummyPlugin")
        )

    def test_parse_nested_module_path(self):
        metadata = self.create_metadata(
            entry_point="vision.hand.detector:HandDetector"
        )

        result = self.loader.parse_entry_point(metadata)

        self.assertEqual(
            result,
            ("vision.hand.detector", "HandDetector")
        )

    def test_parse_factory_function(self):
        metadata = self.create_metadata(
            entry_point="plugins.example:create_plugin"
        )

        result = self.loader.parse_entry_point(metadata)

        self.assertEqual(
            result,
            ("plugins.example", "create_plugin")
        )

    def test_parse_returns_tuple(self):
        metadata = self.create_metadata()

        self.assertIsInstance(
            self.loader.parse_entry_point(metadata),
            tuple
        )

    def test_parse_invalid_metadata_type(self):
        values = [None, 123, "module:Factory", [], {}]

        for value in values:
            with self.subTest(metadata=value):
                with self.assertRaises(TypeError):
                    self.loader.parse_entry_point(value)

    # ==========================================
    # 4. DYNAMIC MODULE IMPORTING
    # ==========================================

    def test_import_standard_library_module(self):
        module = self.loader.import_module("math")

        self.assertIsInstance(module, ModuleType)
        self.assertEqual(module.__name__, "math")
        self.assertEqual(module.sqrt(25), 5)

    def test_import_nested_module(self):
        module = self.loader.import_module(
            "collections.abc"
        )

        self.assertIsInstance(module, ModuleType)

    def test_import_returns_same_module_reference(self):
        module1 = self.loader.import_module("math")
        module2 = self.loader.import_module("math")

        self.assertIs(module1, module2)

    def test_import_invalid_module_path_type(self):
        values = [None, 123, True, [], {}, ()]

        for value in values:
            with self.subTest(module_path=value):
                with self.assertRaises(TypeError):
                    self.loader.import_module(value)

    def test_import_empty_module_path(self):
        values = ["", " ", "\t", "\n", "   "]

        for value in values:
            with self.subTest(module_path=value):
                with self.assertRaises(ValueError):
                    self.loader.import_module(value)

    def test_import_nonexistent_module(self):
        with self.assertRaises(ImportError):
            self.loader.import_module(
                "_gestura_nonexistent_test_module_987654"
            )

    def test_import_exception_chaining(self):
        original_error = ModuleNotFoundError(
            "Missing test dependency"
        )

        with patch.object(
            importlib,
            "import_module",
            side_effect=original_error
        ):
            with self.assertRaises(ImportError) as context:
                self.loader.import_module("dummy_module")

        self.assertIs(
            context.exception.__cause__,
            original_error
        )

    def test_import_non_import_error_propagates(self):
        with patch.object(
            importlib,
            "import_module",
            side_effect=RuntimeError("Plugin runtime failure")
        ):
            with self.assertRaises(RuntimeError):
                self.loader.import_module("dummy_module")

    # ==========================================
    # 5. FACTORY RESOLUTION
    # ==========================================

    def test_resolve_class_factory(self):
        factory = self.loader.resolve_factory(
            self.fake_module,
            "DummyPlugin"
        )

        self.assertIs(factory, DummyPlugin)
        self.assertTrue(callable(factory))

    def test_resolve_function_factory(self):
        factory = self.loader.resolve_factory(
            self.fake_module,
            "dummy_factory"
        )

        self.assertIs(factory, dummy_factory)

    def test_resolve_invalid_module_type(self):
        values = [None, 123, "dummy_module", [], {}]

        for value in values:
            with self.subTest(module=value):
                with self.assertRaises(TypeError):
                    self.loader.resolve_factory(
                        value,
                        "DummyPlugin"
                    )

    def test_resolve_invalid_attribute_type(self):
        values = [None, 123, True, [], {}]

        for value in values:
            with self.subTest(attribute=value):
                with self.assertRaises(TypeError):
                    self.loader.resolve_factory(
                        self.fake_module,
                        value
                    )

    def test_resolve_empty_attribute_name(self):
        values = ["", " ", "\t", "\n"]

        for value in values:
            with self.subTest(attribute=value):
                with self.assertRaises(ValueError):
                    self.loader.resolve_factory(
                        self.fake_module,
                        value
                    )

    def test_resolve_missing_attribute(self):
        with self.assertRaises(AttributeError):
            self.loader.resolve_factory(
                self.fake_module,
                "UnknownPlugin"
            )

    def test_resolve_non_callable_attribute(self):
        for name in ["number", "text", "empty"]:
            with self.subTest(attribute=name):
                with self.assertRaises(TypeError):
                    self.loader.resolve_factory(
                        self.fake_module,
                        name
                    )

    def test_resolve_attribute_exception_chaining(self):
        with self.assertRaises(AttributeError) as context:
            self.loader.resolve_factory(
                self.fake_module,
                "UnknownPlugin"
            )

        self.assertIsInstance(
            context.exception.__cause__,
            AttributeError
        )

    def test_resolve_does_not_execute_factory(self):
        factory = Mock(return_value=DummyPlugin())

        self.fake_module.mock_factory = factory

        result = self.loader.resolve_factory(
            self.fake_module,
            "mock_factory"
        )

        self.assertIs(result, factory)
        factory.assert_not_called()

    def test_resolve_returns_callable_without_base_module_check(self):
        def unrelated_factory():
            return 100

        self.fake_module.unrelated_factory = unrelated_factory

        result = self.loader.resolve_factory(
            self.fake_module,
            "unrelated_factory"
        )

        self.assertIs(result, unrelated_factory)

    # ==========================================
    # 6. COMPLETE FACTORY LOADING WORKFLOW
    # ==========================================

    def test_load_class_factory(self):
        metadata = self.create_metadata()

        with patch.object(
            importlib,
            "import_module",
            return_value=self.fake_module
        ) as mocked_import:

            factory = self.loader.load_factory(metadata)

        mocked_import.assert_called_once_with("dummy_module")
        self.assertIs(factory, DummyPlugin)

    def test_load_function_factory(self):
        metadata = self.create_metadata(
            entry_point="dummy_module:dummy_factory"
        )

        with patch.object(
            importlib,
            "import_module",
            return_value=self.fake_module
        ):
            factory = self.loader.load_factory(metadata)

        self.assertIs(factory, dummy_factory)

    def test_load_invalid_metadata(self):
        with patch.object(
            importlib,
            "import_module"
        ) as mocked_import:

            with self.assertRaises(TypeError):
                self.loader.load_factory(None)

        mocked_import.assert_not_called()

    def test_load_incompatible_plugin_without_importing(self):
        metadata = self.create_metadata(api_version=2)

        with patch.object(
            importlib,
            "import_module"
        ) as mocked_import:

            with self.assertRaises(ValueError):
                self.loader.load_factory(metadata)

        mocked_import.assert_not_called()

    def test_load_nonexistent_module(self):
        metadata = self.create_metadata(
            entry_point="_gestura_missing_module_987654:Plugin"
        )

        with self.assertRaises(ImportError):
            self.loader.load_factory(metadata)

    def test_load_missing_factory(self):
        metadata = self.create_metadata(
            entry_point="dummy_module:UnknownPlugin"
        )

        with patch.object(
            importlib,
            "import_module",
            return_value=self.fake_module
        ):
            with self.assertRaises(AttributeError):
                self.loader.load_factory(metadata)

    def test_load_non_callable_factory(self):
        metadata = self.create_metadata(
            entry_point="dummy_module:number"
        )

        with patch.object(
            importlib,
            "import_module",
            return_value=self.fake_module
        ):
            with self.assertRaises(TypeError):
                self.loader.load_factory(metadata)

    def test_load_does_not_execute_factory(self):
        mock_factory = Mock(return_value=DummyPlugin())

        self.fake_module.mock_factory = mock_factory

        metadata = self.create_metadata(
            entry_point="dummy_module:mock_factory"
        )

        with patch.object(
            importlib,
            "import_module",
            return_value=self.fake_module
        ):
            result = self.loader.load_factory(metadata)

        self.assertIs(result, mock_factory)
        mock_factory.assert_not_called()

    def test_load_factory_can_create_base_module(self):
        metadata = self.create_metadata()

        with patch.object(
            importlib,
            "import_module",
            return_value=self.fake_module
        ):
            factory = self.loader.load_factory(metadata)

        # Instance creation is performed by the test,
        # not by PluginLoader.

        instance = factory()

        self.assertIsInstance(instance, BaseModule)
        self.assertFalse(instance.initialized)

    def test_load_factory_execution_order(self):
        metadata = self.create_metadata()

        tracker = Mock()

        tracker.attach_mock(
            Mock(return_value=None),
            "validate_compatibility"
        )

        tracker.attach_mock(
            Mock(return_value=("dummy_module", "DummyPlugin")),
            "parse_entry_point"
        )

        tracker.attach_mock(
            Mock(return_value=self.fake_module),
            "import_module"
        )

        tracker.attach_mock(
            Mock(return_value=DummyPlugin),
            "resolve_factory"
        )

        with (
            patch.object(
                self.loader,
                "validate_compatibility",
                tracker.validate_compatibility
            ),
            patch.object(
                self.loader,
                "parse_entry_point",
                tracker.parse_entry_point
            ),
            patch.object(
                self.loader,
                "import_module",
                tracker.import_module
            ),
            patch.object(
                self.loader,
                "resolve_factory",
                tracker.resolve_factory
            )
        ):
            result = self.loader.load_factory(metadata)

        method_names = [
            item[0] for item in tracker.mock_calls
        ]

        self.assertEqual(
            method_names,
            [
                "validate_compatibility",
                "parse_entry_point",
                "import_module",
                "resolve_factory"
            ]
        )

        self.assertIs(result, DummyPlugin)


if __name__ == "__main__":
    unittest.main(verbosity=2)
