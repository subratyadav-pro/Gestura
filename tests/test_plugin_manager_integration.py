"""Gestura PluginManager integration tests; no hardware initialization."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml
from core.base_module import BaseModule
from plugins.plugin_metadata import PluginMetadata
from plugins.plugin_registry import PluginRegistry
from plugins.plugin_discovery import PluginDiscovery
from plugins.dependency_resolver import DependencyResolver
from plugins.plugin_loader import PluginLoader
from plugins.plugin_manager import PluginManager

ROOT = Path(__file__).resolve().parents[1]
MANIFESTS = ROOT / 'plugins' / 'manifests'


def make_manager(directory):
    registry = PluginRegistry()
    return PluginManager(registry, PluginDiscovery(directory),
                         DependencyResolver(registry), PluginLoader())


class ManagerIntegrationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.manager = make_manager(self.directory)

    def actual(self):
        manager = make_manager(MANIFESTS)
        manager.discover_plugins()
        return manager

    def manifest(self, pid, deps=(), api=1, entry='core.camera:CameraModule'):
        data = dict(plugin_id=pid, name=pid, version='1.0.0', api_version=api,
                    entry_point=entry, dependencies=list(deps))
        (self.directory / f'{pid}.yaml').write_text(yaml.safe_dump(data), encoding='utf-8')

    def diamond(self):
        self.manifest('a', ('b', 'c'))
        self.manifest('b', ('d',))
        self.manifest('c', ('d',))
        self.manifest('d')
        self.manager.discover_plugins()

    # Actual discovery (3)
    def test_actual_discovery_order(self):
        m = make_manager(MANIFESTS)
        self.assertEqual(tuple(x.plugin_id for x in m.discover_plugins()), ('camera', 'hand', 'overlay'))

    def test_actual_metadata_contract(self):
        m = self.actual()
        for pid, entry in [('camera', 'core.camera:CameraModule'), ('hand', 'hand.hand_detector:HandDetector'), ('overlay', 'ui.overlay:ScreenStatus')]:
            with self.subTest(pid=pid):
                meta = m.get_plugin(pid)
                self.assertIsInstance(meta, PluginMetadata)
                self.assertEqual((meta.entry_point, meta.api_version, meta.dependencies), (entry, 1, ()))

    def test_actual_discovery_registry_agreement(self):
        m = make_manager(MANIFESTS)
        self.assertEqual(m.discover_plugins(), m.get_all_plugins())

    # Registry and capabilities (3)
    def test_actual_lookup(self):
        m = self.actual()
        self.assertTrue(m.has_plugin('camera'))
        self.assertFalse(m.has_plugin('missing'))
        self.assertEqual(m.get_plugin('hand').plugin_id, 'hand')
        with self.assertRaises(KeyError):
            m.get_plugin('missing')

    def test_actual_capabilities(self):
        m = self.actual()
        for cap, pid in [('frame_capture','camera'), ('hand_detection','hand'), ('hand_landmarks','hand'), ('frame_visualization','overlay'), ('landmark_rendering','overlay')]:
            with self.subTest(cap=cap):
                self.assertEqual(tuple(x.plugin_id for x in m.find_by_capability(cap)), (pid,))
        self.assertEqual(m.find_by_capability('unknown'), ())

    def test_actual_snapshot(self):
        m = self.actual()
        self.assertIsInstance(m.get_all_plugins(), tuple)
        self.assertEqual(len(m.get_all_plugins()), 3)

    # Dependency resolution (3)
    def test_actual_selected_order(self):
        self.assertEqual(self.actual().resolve_plugins(('overlay','camera','overlay')), ('overlay','camera'))

    def test_yaml_diamond(self):
        self.diamond()
        self.assertEqual(self.manager.resolve_plugins(('a',)), ('d','b','c','a'))

    def test_yaml_transitive_order(self):
        self.manifest('a', ('b',)); self.manifest('b', ('c',)); self.manifest('c')
        self.manager.discover_plugins()
        self.assertEqual(self.manager.resolve_plugins(('a',)), ('c','b','a'))

    # Factory preparation (4)
    def test_actual_camera_factory(self):
        from core.camera import CameraModule
        self.assertIs(self.actual().load_plugin_factory('camera'), CameraModule)

    def test_actual_prepare_order_and_types(self):
        from core.camera import CameraModule
        from hand.hand_detector import HandDetector
        from ui.overlay import ScreenStatus
        factories = self.actual().prepare_plugins(('hand','overlay','camera'))
        self.assertEqual(tuple(factories), ('hand','overlay','camera'))
        self.assertEqual(tuple(factories.values()), (HandDetector, ScreenStatus, CameraModule))

    def test_actual_instances_uninitialized(self):
        factories = self.actual().prepare_plugins(('camera','hand','overlay'))
        instances = {pid: factory() for pid, factory in factories.items()}
        self.assertTrue(all(isinstance(obj, BaseModule) for obj in instances.values()))
        self.assertFalse(instances['camera'].is_opened())
        self.assertIsNone(instances['hand'].hands)
        self.assertFalse(instances['overlay'].window_initialized)

    def test_synthetic_factory_dependency_order(self):
        self.manifest('a', ('b',), entry='hand.hand_detector:HandDetector')
        self.manifest('b')
        self.manager.discover_plugins()
        factories = self.manager.prepare_plugins(('a',))
        self.assertEqual(tuple(factories), ('b','a'))
        self.assertEqual([f.__name__ for f in factories.values()], ['CameraModule','HandDetector'])

    # Compatibility preflight (3)
    def test_validate_actual_no_import(self):
        m = self.actual()
        with patch('importlib.import_module', side_effect=AssertionError('Unexpected dynamic import')):
            self.assertIsNone(m.validate_plugins(('camera','hand','overlay')))

    def test_incompatible_last_no_import(self):
        self.manifest('a'); self.manifest('z', api=99)
        self.manager.discover_plugins()
        with patch('importlib.import_module', side_effect=AssertionError('Unexpected dynamic import')) as imp:
            with self.assertRaises(ValueError):
                self.manager.prepare_plugins(('a','z'))
            imp.assert_not_called()

    def test_incompatible_transitive_no_import(self):
        self.manifest('a', ('b',)); self.manifest('b', ('c',)); self.manifest('c', api=99)
        self.manager.discover_plugins()
        with patch('importlib.import_module', side_effect=AssertionError('Unexpected dynamic import')) as imp:
            with self.assertRaises(ValueError):
                self.manager.prepare_plugins(('a',))
            imp.assert_not_called()

    # Failure and state (3)
    def test_missing_dependency_preserves_registry(self):
        self.manifest('a', ('missing',)); self.manager.discover_plugins()
        before = self.manager.get_all_plugins()
        with patch('importlib.import_module', side_effect=AssertionError('Unexpected dynamic import')) as imp:
            with self.assertRaises(KeyError): self.manager.prepare_plugins(('a',))
            imp.assert_not_called()
        self.assertEqual(self.manager.get_all_plugins(), before)

    def test_cycle_preserves_registry(self):
        self.manifest('a', ('b',)); self.manifest('b', ('a',)); self.manager.discover_plugins()
        before = self.manager.get_all_plugins()
        with patch('importlib.import_module', side_effect=AssertionError('Unexpected dynamic import')) as imp:
            with self.assertRaises(ValueError): self.manager.prepare_plugins(('a',))
            imp.assert_not_called()
        self.assertEqual(self.manager.get_all_plugins(), before)

    def test_failed_import_recovery(self):
        self.manifest('a', entry='gestura_nonexistent_test_package:Factory'); self.manifest('b')
        self.manager.discover_plugins()
        before = self.manager.get_all_plugins()
        with self.assertRaises(ImportError): self.manager.prepare_plugins(('a',))
        self.assertEqual(self.manager.get_all_plugins(), before)
        self.assertEqual(tuple(self.manager.prepare_plugins(('b',))), ('b',))

    # Cleanup ordering (2)
    def test_actual_cleanup_order(self):
        self.assertEqual(self.actual().get_cleanup_order(('camera','hand','overlay')), ('overlay','hand','camera'))

    def test_diamond_cleanup_order(self):
        self.diamond()
        self.assertEqual(self.manager.get_cleanup_order(('a',)), ('a','c','b','d'))

    def fresh(self, body):
        setup = '''
import sys
from plugins.plugin_manager import PluginManager
from plugins.plugin_registry import PluginRegistry
from plugins.plugin_discovery import PluginDiscovery
from plugins.dependency_resolver import DependencyResolver
from plugins.plugin_loader import PluginLoader
from plugins.plugin_metadata import PluginMetadata
r = PluginRegistry()
m = PluginManager(r, PluginDiscovery('plugins/manifests'), DependencyResolver(r), PluginLoader())
def check_absent(*blocked):
    loaded = [n for n in sys.modules if any(n == b or n.startswith(b + '.') for b in blocked)]
    assert not loaded, loaded
heavy = ('cv2','mediapipe','torch','ultralytics','PySide6','core.camera','hand.hand_detector','ui.overlay')
check_absent(*heavy)
m.discover_plugins()
'''
        result = subprocess.run([sys.executable, '-c', setup + body], cwd=ROOT,
                                capture_output=True, text=True, timeout=90)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        print(result.stdout.strip())

    # Fresh process isolation (3)
    def test_fresh_metadata_only(self):
        self.fresh('''
assert m.resolve_plugins(('camera','hand','overlay')) == ('camera','hand','overlay')
m.validate_plugins(('camera','hand','overlay'))
assert m.get_cleanup_order(('camera','hand')) == ('hand','camera')
check_absent(*heavy)
print('Fresh-process manager metadata-only isolation: PASS')
''')

    def test_fresh_camera_only(self):
        self.fresh('''
assert tuple(m.prepare_plugins(('camera',))) == ('camera',)
assert 'cv2' in sys.modules
check_absent('mediapipe','torch','ultralytics','PySide6','hand.hand_detector','ui.overlay')
print('Fresh-process manager camera-only preparation: PASS')
''')

    def test_fresh_incompatible_preflight(self):
        self.fresh('''
r.register(PluginMetadata(plugin_id='bad', name='Bad', version='1.0.0', api_version=99, entry_point='hand.hand_detector:HandDetector'))
try:
    m.prepare_plugins(('camera','bad'))
except ValueError:
    pass
else:
    raise AssertionError('Expected incompatible API rejection')
check_absent(*heavy)
print('Fresh-process manager incompatible API preflight: PASS')
''')


if __name__ == '__main__':
    unittest.main()
