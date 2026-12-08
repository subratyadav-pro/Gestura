"""Integration tests for Gestura's real manifests; no hardware initialization."""
import subprocess
import sys
import unittest
from pathlib import Path

from plugins.plugin_discovery import PluginDiscovery
from plugins.plugin_metadata import PluginMetadata
from plugins.plugin_registry import PluginRegistry
from plugins.plugin_loader import PluginLoader
from core.base_module import BaseModule

ROOT = Path(__file__).resolve().parents[1]
MANIFESTS = ROOT / 'plugins' / 'manifests'
EXPECTED = {
    'camera': ('core.camera:CameraModule', ('frame_capture',)),
    'hand': ('hand.hand_detector:HandDetector', ('hand_detection', 'hand_landmarks')),
    'overlay': ('ui.overlay:ScreenStatus', ('frame_visualization', 'landmark_rendering')),
}


class TestPluginDiscoveryIntegration(unittest.TestCase):
    def setUp(self):
        self.discovery = PluginDiscovery(MANIFESTS)
        self.registry = PluginRegistry()

    def test_manifest_paths(self):
        paths = self.discovery.find_manifests()
        self.assertEqual(tuple(p.name for p in paths), ('camera.yaml', 'hand.yaml', 'overlay.yaml'))
        self.assertTrue(all(p.is_absolute() for p in paths))

    def test_metadata_types_and_order(self):
        found = self.discovery.discover()
        self.assertIsInstance(found, tuple)
        self.assertTrue(all(isinstance(m, PluginMetadata) for m in found))
        self.assertEqual(tuple(m.plugin_id for m in found), tuple(EXPECTED))

    def test_manifest_contract(self):
        for m in self.discovery.discover():
            with self.subTest(plugin=m.plugin_id):
                entry, capabilities = EXPECTED[m.plugin_id]
                self.assertEqual(m.entry_point, entry)
                self.assertEqual(m.capabilities, capabilities)
                self.assertEqual(m.version, '1.0.0')
                self.assertEqual(m.api_version, 1)
                self.assertEqual(m.dependencies, ())

    def test_registration(self):
        found = self.discovery.discover_and_register(self.registry)
        self.assertEqual(self.registry.count(), 3)
        self.assertEqual(self.registry.get_all(), found)
        for m in found:
            self.assertIs(self.registry.get(m.plugin_id), m)

    def test_capability_lookup(self):
        self.discovery.discover_and_register(self.registry)
        for plugin_id, (_, capabilities) in EXPECTED.items():
            for capability in capabilities:
                with self.subTest(capability=capability):
                    self.assertEqual(tuple(m.plugin_id for m in self.registry.find_by_capability(capability)), (plugin_id,))

    def test_existing_conflict_preserves_registry(self):
        hand = next(m for m in self.discovery.discover() if m.plugin_id == 'hand')
        self.registry.register(hand)
        with self.assertRaises(ValueError):
            self.discovery.discover_and_register(self.registry)
        self.assertEqual(self.registry.get_all(), (hand,))

    def test_repeated_registration_preserves_registry(self):
        found = self.discovery.discover_and_register(self.registry)
        with self.assertRaises(ValueError):
            self.discovery.discover_and_register(self.registry)
        self.assertEqual(self.registry.get_all(), found)

    def check_factory(self, plugin_id, class_name):
        self.discovery.discover_and_register(self.registry)
        factory = PluginLoader().load_factory(self.registry.get(plugin_id))
        self.assertTrue(callable(factory))
        instance = factory()
        self.assertIsInstance(instance, BaseModule)
        self.assertEqual(type(instance).__name__, class_name)
        return instance

    def test_camera_factory(self):
        instance = self.check_factory('camera', 'CameraModule')
        self.assertIsNone(instance.camera)

    def test_hand_factory(self):
        instance = self.check_factory('hand', 'HandDetector')
        self.assertIsNone(instance.hands)

    def test_overlay_factory(self):
        instance = self.check_factory('overlay', 'ScreenStatus')
        self.assertFalse(instance.window_initialized)

    def test_fresh_process_discovery_and_registration(self):
        script = '''
import sys
from plugins.plugin_discovery import PluginDiscovery
from plugins.plugin_registry import PluginRegistry
from plugins.plugin_loader import PluginLoader
blocked = ('cv2', 'mediapipe', 'torch', 'ultralytics', 'PySide6',
           'core.camera', 'hand.hand_detector', 'ui.overlay')
def check(stage):
    loaded = sorted(name for name in sys.modules
                    if any(name == p or name.startswith(p + '.') for p in blocked))
    if loaded:
        raise AssertionError(f'{stage}: unexpected imports {loaded}')
check('infrastructure')
d = PluginDiscovery('plugins/manifests')
found = d.discover()
assert len(found) == 3
check('discovery')
r = PluginRegistry()
d.register_discovered(r, found)
assert r.count() == 3
check('registration')
print('Fresh-process discovery and registration isolation: PASS')
'''
        result = subprocess.run([sys.executable, '-c', script], cwd=ROOT,
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('isolation: PASS', result.stdout)
        print(result.stdout.strip())


if __name__ == '__main__':
    unittest.main(verbosity=2)
