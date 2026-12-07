"""Integration tests for Gestura's metadata-driven dependency resolution."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml
from plugins.plugin_discovery import PluginDiscovery
from plugins.plugin_registry import PluginRegistry
from plugins.dependency_resolver import DependencyResolver
from plugins.plugin_loader import PluginLoader
from core.base_module import BaseModule

ROOT = Path(__file__).resolve().parents[1]
MANIFESTS = ROOT / 'plugins' / 'manifests'


class ResolverIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name)
        self.registry = PluginRegistry()
        self.resolver = DependencyResolver(self.registry)

    def manifest(self, plugin_id, dependencies=(), entry='core.camera:CameraModule', api=1):
        data = dict(plugin_id=plugin_id, name=plugin_id, version='1.0.0',
                    api_version=api, entry_point=entry, dependencies=list(dependencies))
        (self.directory / (plugin_id + '.yaml')).write_text(yaml.safe_dump(data), encoding='utf-8')

    def discover(self):
        return PluginDiscovery(self.directory).discover_and_register(self.registry)

    def actual(self):
        PluginDiscovery(MANIFESTS).discover_and_register(self.registry)

    def diamond(self):
        self.manifest('a', ('b', 'c'))
        self.manifest('b', ('d',))
        self.manifest('c', ('d',))
        self.manifest('d')
        self.discover()

    def test_actual_all_order(self):
        self.actual()
        self.assertEqual(self.resolver.resolve_all(), ('camera', 'hand', 'overlay'))

    def test_actual_selected_order(self):
        self.actual()
        self.assertEqual(self.resolver.resolve(('overlay', 'camera')), ('overlay', 'camera'))

    def test_actual_validate(self):
        self.actual()
        self.assertIsNone(self.resolver.validate_dependencies())

    def test_actual_cleanup_order(self):
        self.actual()
        self.assertEqual(self.resolver.get_cleanup_order(('camera', 'hand', 'overlay')), ('overlay', 'hand', 'camera'))

    def test_yaml_transitive_order(self):
        self.manifest('a', ('b',))
        self.manifest('b', ('c',))
        self.manifest('c')
        self.discover()
        self.assertEqual(self.resolver.resolve(('a',)), ('c', 'b', 'a'))

    def test_yaml_diamond(self):
        self.diamond()
        self.assertEqual(self.resolver.resolve(('a',)), ('d', 'b', 'c', 'a'))

    def test_yaml_diamond_cleanup(self):
        self.diamond()
        self.assertEqual(self.resolver.get_cleanup_order(('a',)), ('a', 'c', 'b', 'd'))

    def test_yaml_cycle(self):
        self.manifest('a', ('b',))
        self.manifest('b', ('a',))
        self.discover()
        with self.assertRaisesRegex(ValueError, 'a -> b -> a'):
            self.resolver.resolve(('a',))

    def test_yaml_missing_dependency(self):
        self.manifest('a', ('b',))
        self.manifest('b', ('missing',))
        self.discover()
        with self.assertRaisesRegex(KeyError, 'a -> b -> missing'):
            self.resolver.resolve(('a',))

    def test_unreachable_invalid_graph(self):
        self.manifest('good')
        self.manifest('bad', ('missing',))
        self.discover()
        self.assertEqual(self.resolver.resolve(('good',)), ('good',))
        with self.assertRaises(KeyError):
            self.resolver.validate_dependencies()

    def test_registry_preserved_on_failure(self):
        self.manifest('a', ('missing',))
        self.discover()
        before = self.registry.get_all()
        with self.assertRaises(KeyError):
            self.resolver.resolve_all()
        self.assertEqual(self.registry.get_all(), before)

    def test_resolver_does_not_import_factory(self):
        self.manifest('a', entry='nonexistent_package.example:Factory')
        self.discover()
        with patch('importlib.import_module', side_effect=AssertionError('Unexpected dynamic import')):
            self.assertEqual(self.resolver.resolve_all(), ('a',))

    def test_incompatible_api_deferred_to_loader(self):
        self.manifest('a', api=999)
        self.discover()
        self.assertEqual(self.resolver.resolve_all(), ('a',))
        with self.assertRaises(ValueError):
            PluginLoader().load_factory(self.registry.get('a'))

    def test_actual_factory_pipeline(self):
        self.actual()
        loader = PluginLoader()
        order = self.resolver.resolve(('camera', 'hand', 'overlay'))
        instances = [loader.load_factory(self.registry.get(pid))() for pid in order]
        self.assertEqual([type(obj).__name__ for obj in instances], ['CameraModule', 'HandDetector', 'ScreenStatus'])
        self.assertTrue(all(isinstance(obj, BaseModule) for obj in instances))
        self.assertFalse(instances[0].is_opened())
        self.assertIsNone(instances[1].hands)
        self.assertFalse(instances[2].window_initialized)

    def test_synthetic_dependencies_factory_order(self):
        self.manifest('a', ('b',), 'hand.hand_detector:HandDetector')
        self.manifest('b', (), 'core.camera:CameraModule')
        self.discover()
        order = self.resolver.resolve(('a',))
        loader = PluginLoader()
        factories = [loader.load_factory(self.registry.get(pid)) for pid in order]
        self.assertEqual([factory.__name__ for factory in factories], ['CameraModule', 'HandDetector'])

    def test_fresh_process_import_isolation(self):
        code = '''
import sys
from plugins.plugin_discovery import PluginDiscovery
from plugins.plugin_registry import PluginRegistry
from plugins.dependency_resolver import DependencyResolver
r = PluginRegistry()
PluginDiscovery('plugins/manifests').discover_and_register(r)
d = DependencyResolver(r)
assert d.resolve_all() == ('camera', 'hand', 'overlay')
assert d.get_cleanup_order(('camera', 'hand')) == ('hand', 'camera')
blocked = ('cv2', 'mediapipe', 'torch', 'ultralytics', 'PySide6', 'core.camera', 'hand.hand_detector', 'ui.overlay')
loaded = [name for name in sys.modules if any(name == b or name.startswith(b + '.') for b in blocked)]
assert not loaded, loaded
print('Fresh-process dependency resolution isolation: PASS')
'''
        result = subprocess.run([sys.executable, '-c', code], cwd=ROOT, capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        print(result.stdout.strip())


if __name__ == '__main__':
    unittest.main()
