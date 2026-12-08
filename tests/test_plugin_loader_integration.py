
import unittest
import sys
import time
import subprocess
import json

from plugins.plugin_metadata import PluginMetadata
from plugins.plugin_registry import PluginRegistry
from plugins.plugin_loader import PluginLoader
from core.base_module import BaseModule


class TestPluginLoaderIntegration(unittest.TestCase):

    def setUp(self):
        self.registry = PluginRegistry()
        self.loader = PluginLoader(supported_api_version=1)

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

        self.overlay = PluginMetadata(
            plugin_id="overlay",
            name="Screen Overlay",
            version="1.0.0",
            api_version=1,
            entry_point="ui.overlay:ScreenStatus",
            capabilities=("frame_display",)
        )

        self.registry.register(self.camera)
        self.registry.register(self.hand)
        self.registry.register(self.overlay)

    def run_subprocess(self, code):
        result = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            timeout=120
        )

        self.assertEqual(
            result.returncode,
            0,
            msg=result.stdout + "\n" + result.stderr
        )

        return result.stdout

    # ==========================================
    # 1. ACTUAL PLUGIN FACTORY RESOLUTION
    # ==========================================

    def test_camera_factory_resolution(self):
        factory = self.loader.load_factory(self.camera)

        self.assertTrue(callable(factory))
        self.assertEqual(factory.__name__, "CameraModule")
        self.assertEqual(factory.__module__, "core.camera")

    def test_hand_factory_resolution(self):
        factory = self.loader.load_factory(self.hand)

        self.assertTrue(callable(factory))
        self.assertEqual(factory.__name__, "HandDetector")
        self.assertEqual(factory.__module__, "hand.hand_detector")

    def test_overlay_factory_resolution(self):
        factory = self.loader.load_factory(self.overlay)

        self.assertTrue(callable(factory))
        self.assertEqual(factory.__name__, "ScreenStatus")
        self.assertEqual(factory.__module__, "ui.overlay")

    # ==========================================
    # 2. BASE MODULE COMPATIBILITY
    # ==========================================

    def test_camera_base_module_compatibility(self):
        factory = self.loader.load_factory(self.camera)
        instance = factory()

        self.assertIsInstance(instance, BaseModule)

    def test_hand_base_module_compatibility(self):
        factory = self.loader.load_factory(self.hand)
        instance = factory()

        self.assertIsInstance(instance, BaseModule)

    def test_overlay_base_module_compatibility(self):
        factory = self.loader.load_factory(self.overlay)
        instance = factory()

        self.assertIsInstance(instance, BaseModule)

    # ==========================================
    # 3. RESOURCE INITIALIZATION BOUNDARIES
    # ==========================================

    def test_camera_not_initialized(self):
        factory = self.loader.load_factory(self.camera)
        instance = factory()

        self.assertIsNone(instance.camera)
        self.assertFalse(instance.is_opened())

    def test_hand_not_initialized(self):
        factory = self.loader.load_factory(self.hand)
        instance = factory()

        self.assertIsNone(instance.hands)
        self.assertIsNone(instance.result)
        self.assertIsNone(instance.frame)

    def test_overlay_not_initialized(self):
        factory = self.loader.load_factory(self.overlay)
        instance = factory()

        self.assertFalse(instance.window_initialized)

    # ==========================================
    # 4. REGISTRY AND LOADER INTEGRATION
    # ==========================================

    def test_registry_factory_resolution(self):
        for metadata in self.registry.get_all():

            with self.subTest(plugin=metadata.plugin_id):

                factory = self.loader.load_factory(metadata)

                self.assertTrue(callable(factory))

                instance = factory()

                self.assertIsInstance(instance, BaseModule)

    def test_load_plugin_by_id(self):
        metadata = self.registry.get("camera")

        factory = self.loader.load_factory(metadata)

        self.assertEqual(factory.__name__, "CameraModule")

    def test_load_plugin_by_capability(self):
        matching_plugins = self.registry.find_by_capability(
            "hand_tracking"
        )

        self.assertEqual(len(matching_plugins), 1)

        factory = self.loader.load_factory(matching_plugins[0])

        self.assertEqual(factory.__name__, "HandDetector")

    def test_factory_reference_consistency(self):
        factory1 = self.loader.load_factory(self.camera)
        factory2 = self.loader.load_factory(self.camera)

        self.assertIs(factory1, factory2)

    def test_factory_creates_independent_instances(self):
        factory = self.loader.load_factory(self.camera)

        instance1 = factory()
        instance2 = factory()

        self.assertIsNot(instance1, instance2)

    # ==========================================
    # 5. LAZY IMPORT VERIFICATION
    # ==========================================

    def test_plugin_infrastructure_has_no_heavy_imports(self):
        code = """
import sys

from plugins.plugin_metadata import PluginMetadata
from plugins.plugin_registry import PluginRegistry
from plugins.plugin_loader import PluginLoader

registry = PluginRegistry()
loader = PluginLoader()

unwanted_modules = [
    "cv2",
    "mediapipe",
    "torch",
    "ultralytics",
    "PySide6",
    "core.camera",
    "hand.hand_detector",
    "ui.overlay"
]

for module in unwanted_modules:
    assert module not in sys.modules, (
        f"Unexpected eager import: {module}"
    )

print("Plugin infrastructure import isolation: PASS")
"""

        output = self.run_subprocess(code)
        print(output.strip())

    def test_registry_registration_does_not_import_plugins(self):
        code = """
import sys

from plugins.plugin_metadata import PluginMetadata
from plugins.plugin_registry import PluginRegistry

registry = PluginRegistry()

metadata = PluginMetadata(
    plugin_id="camera",
    name="Camera Module",
    version="1.0.0",
    api_version=1,
    entry_point="core.camera:CameraModule"
)

registry.register(metadata)
registry.get("camera")
registry.get_all()

assert "core.camera" not in sys.modules
assert "cv2" not in sys.modules

print("Registry lazy import verification: PASS")
"""

        output = self.run_subprocess(code)
        print(output.strip())

    def test_camera_import_isolation(self):
        code = """
import sys

from plugins.plugin_metadata import PluginMetadata
from plugins.plugin_loader import PluginLoader

metadata = PluginMetadata(
    plugin_id="camera",
    name="Camera Module",
    version="1.0.0",
    api_version=1,
    entry_point="core.camera:CameraModule"
)

loader = PluginLoader()

assert "core.camera" not in sys.modules

factory = loader.load_factory(metadata)

assert "core.camera" in sys.modules
assert "cv2" in sys.modules

assert "hand.hand_detector" not in sys.modules
assert "ui.overlay" not in sys.modules
assert "mediapipe" not in sys.modules
assert "torch" not in sys.modules
assert "ultralytics" not in sys.modules

print("Camera on-demand import isolation: PASS")
"""

        output = self.run_subprocess(code)
        print(output.strip())

    def test_hand_import_isolation(self):
        code = """
import sys

from plugins.plugin_metadata import PluginMetadata
from plugins.plugin_loader import PluginLoader

metadata = PluginMetadata(
    plugin_id="hand",
    name="Hand Detector",
    version="1.0.0",
    api_version=1,
    entry_point="hand.hand_detector:HandDetector"
)

loader = PluginLoader()

assert "hand.hand_detector" not in sys.modules

factory = loader.load_factory(metadata)

assert "hand.hand_detector" in sys.modules
assert "mediapipe" in sys.modules
assert "cv2" in sys.modules

assert "core.camera" not in sys.modules
assert "ui.overlay" not in sys.modules
assert "torch" not in sys.modules
assert "ultralytics" not in sys.modules

print("Hand detector on-demand import isolation: PASS")
"""

        output = self.run_subprocess(code)
        print(output.strip())

    def test_incompatible_plugin_not_imported(self):
        code = """
import sys

from plugins.plugin_metadata import PluginMetadata
from plugins.plugin_loader import PluginLoader

metadata = PluginMetadata(
    plugin_id="hand",
    name="Hand Detector",
    version="1.0.0",
    api_version=999,
    entry_point="hand.hand_detector:HandDetector"
)

loader = PluginLoader(supported_api_version=1)

try:
    loader.load_factory(metadata)

except ValueError:
    pass

else:
    raise AssertionError("Incompatible plugin was accepted")

assert "hand.hand_detector" not in sys.modules
assert "mediapipe" not in sys.modules

print("Incompatible plugin import prevention: PASS")
"""

        output = self.run_subprocess(code)
        print(output.strip())

    # ==========================================
    # 6. PERFORMANCE MEASUREMENT
    # ==========================================

    def test_plugin_import_performance(self):

        plugins = (
            ("camera", "core.camera:CameraModule"),
            ("hand", "hand.hand_detector:HandDetector"),
            ("overlay", "ui.overlay:ScreenStatus")
        )

        results = []

        for plugin_id, entry_point in plugins:

            code = f"""
import sys
import time
import json

try:
    import psutil
except ImportError:
    psutil = None

process = psutil.Process() if psutil else None

def memory_mb():
    if process is None:
        return None

    return process.memory_info().rss / (1024 * 1024)

initial_memory = memory_mb()

start = time.perf_counter()

from plugins.plugin_metadata import PluginMetadata
from plugins.plugin_registry import PluginRegistry
from plugins.plugin_loader import PluginLoader

registry = PluginRegistry()
loader = PluginLoader()

metadata = PluginMetadata(
    plugin_id={plugin_id!r},
    name="Performance Test Plugin",
    version="1.0.0",
    api_version=1,
    entry_point={entry_point!r}
)

registry.register(metadata)

startup_ms = (time.perf_counter() - start) * 1000

infrastructure_memory = memory_mb()

start = time.perf_counter()

factory = loader.load_factory(metadata)

factory_resolution_ms = (time.perf_counter() - start) * 1000

import_memory = memory_mb()

start = time.perf_counter()

instance = factory()

instance_creation_ms = (time.perf_counter() - start) * 1000

instance_memory = memory_mb()

result = {{
    "plugin": {plugin_id!r},
    "startup_ms": startup_ms,
    "factory_resolution_ms": factory_resolution_ms,
    "instance_creation_ms": instance_creation_ms,
    "initial_memory_mb": initial_memory,
    "infrastructure_memory_mb": infrastructure_memory,
    "import_memory_mb": import_memory,
    "instance_memory_mb": instance_memory,
    "heavy_imports": [
        name for name in [
            "cv2",
            "mediapipe",
            "torch",
            "ultralytics",
            "PySide6"
        ] if name in sys.modules
    ]
}}

print("METRICS_JSON:" + json.dumps(result))
"""

            output = self.run_subprocess(code)

            metrics = None

            for line in output.splitlines():
                if line.startswith("METRICS_JSON:"):
                    metrics = json.loads(
                        line.removeprefix("METRICS_JSON:")
                    )

            self.assertIsNotNone(metrics)

            results.append(metrics)

        print("\n")
        print("=" * 70)
        print("GESTURA PLUGIN LOADER PERFORMANCE REPORT")
        print("=" * 70)

        for result in results:

            print(f"\nPlugin: {result['plugin'].upper()}")

            print(
                f"Plugin infrastructure startup: "
                f"{result['startup_ms']:.2f} ms"
            )

            print(
                f"Factory resolution time: "
                f"{result['factory_resolution_ms']:.2f} ms"
            )

            print(
                f"Instance creation time: "
                f"{result['instance_creation_ms']:.2f} ms"
            )

            if result["initial_memory_mb"] is not None:

                initial = result["initial_memory_mb"]
                infrastructure = result["infrastructure_memory_mb"]
                imported = result["import_memory_mb"]
                instance = result["instance_memory_mb"]

                print(f"Initial RAM: {initial:.2f} MB")

                print(
                    f"RAM after plugin infrastructure: "
                    f"{infrastructure:.2f} MB"
                )

                print(
                    f"RAM after plugin import: "
                    f"{imported:.2f} MB"
                )

                print(
                    f"RAM after instance creation: "
                    f"{instance:.2f} MB"
                )

                print(
                    f"Infrastructure RAM increase: "
                    f"{infrastructure - initial:.2f} MB"
                )

                print(
                    f"Plugin import RAM increase: "
                    f"{imported - infrastructure:.2f} MB"
                )

            else:
                print("RAM measurement unavailable: install psutil")

            print(
                f"Heavy modules imported: "
                f"{result['heavy_imports']}"
            )

        print("\n" + "=" * 70)
        print("PERFORMANCE MEASUREMENT COMPLETED")
        print("=" * 70)


if __name__ == "__main__":
    unittest.main(verbosity=2)
