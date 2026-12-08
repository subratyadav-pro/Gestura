"""Gestura configuration integration tests; no hardware initialization.
prepare_mode is a test-only reference coordinator, not production Application code.
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml
from app.mode import GesturaMode
from plugins.plugin_config import PluginConfig
from plugins.plugin_registry import PluginRegistry
from plugins.plugin_discovery import PluginDiscovery
from plugins.dependency_resolver import DependencyResolver
from plugins.plugin_loader import PluginLoader
from plugins.plugin_manager import PluginManager

ROOT = Path(__file__).resolve().parents[1]
MODE = GesturaMode.HAND_GESTURE
MOUSE = GesturaMode.VIRTUAL_MOUSE
REAL = ('camera', 'hand', 'overlay')

def manager(directory):
    registry = PluginRegistry()
    m = PluginManager(registry, PluginDiscovery(directory), DependencyResolver(registry), PluginLoader())
    m.discover_plugins()
    return m

def prepare_mode(config, m, mode):
    roots = config.get_required_plugins(mode)
    order = m.resolve_plugins(roots)
    for pid in order:
        if not config.is_plugin_enabled(pid):
            raise ValueError(f'Disabled plugin: {pid}')
    return m.prepare_plugins(roots)

class ConfigIntegrationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.manifests = self.directory / 'manifests'
        self.manifests.mkdir()
        self.path = self.directory / 'plugins.yaml'

    def actual(self):
        c = PluginConfig(ROOT / 'config' / 'plugins.yaml')
        c.load()
        return c, manager(ROOT / 'plugins' / 'manifests')

    def synthetic(self, graph, flags, roots=('a',), enabled=True, apis=None, entries=None):
        for pid, deps in graph.items():
            data = dict(plugin_id=pid, name=pid, version='1.0.0', api_version=(apis or {}).get(pid,1),
                        entry_point=(entries or {}).get(pid,'builtins:dict'), dependencies=list(deps))
            (self.manifests / f'{pid}.yaml').write_text(yaml.safe_dump(data), encoding='utf-8')
        self.path.write_text(yaml.safe_dump(dict(schema_version=1, plugins={p:{'enabled':v} for p,v in flags.items()},
             modes={MODE.name:{'enabled':enabled,'plugins':list(roots)}}), sort_keys=False), encoding='utf-8')
        c = PluginConfig(self.path)
        c.load()
        return c, manager(self.manifests)

    def reject_without_load(self, c, m, error=ValueError):
        with patch.object(m._loader, 'load_factory', wraps=m._loader.load_factory) as load:
            with self.assertRaises(error):
                prepare_mode(c,m,MODE)
            load.assert_not_called()

    # Actual configuration: 5
    def test_actual_loaded(self):
        c,_ = self.actual(); self.assertTrue(c.is_loaded())
    def test_actual_schema(self):
        c,_ = self.actual(); self.assertEqual(c.get_schema_version(),1)
    def test_actual_enabled_plugins(self):
        c,_ = self.actual(); self.assertEqual(c.get_enabled_plugins(),REAL)
    def test_actual_enabled_modes(self):
        c,_ = self.actual(); self.assertEqual(c.get_enabled_modes(),(MODE,MOUSE))
    def test_actual_required_order(self):
        c,_ = self.actual()
        for mode in (MODE,MOUSE): self.assertEqual(c.get_required_plugins(mode),REAL)

    # Registry consistency: 4
    def test_enabled_registered(self):
        c,m = self.actual()
        for pid in c.get_enabled_plugins(): self.assertTrue(m.has_plugin(pid))
    def test_actual_resolved_enabled(self):
        c,m = self.actual()
        for mode in c.get_enabled_modes():
            for pid in m.resolve_plugins(c.get_required_plugins(mode)): self.assertTrue(c.is_plugin_enabled(pid))
    def test_unknown_requested(self):
        c,m = self.synthetic({}, {'a':True}); self.reject_without_load(c,m,KeyError)
    def test_unused_registered_plugin(self):
        c,m = self.synthetic({'a':(), 'b':()}, {'a':True})
        self.assertTrue(m.has_plugin('b')); self.assertFalse(c.is_plugin_enabled('b'))
        self.assertEqual(tuple(prepare_mode(c,m,MODE)),('a',))

    # Mode-based preparation: 4
    def test_hand_factories(self):
        c,m = self.actual(); result = prepare_mode(c,m,MODE)
        self.assertEqual(tuple(result),REAL); self.assertTrue(all(callable(x) for x in result.values()))
    def test_mouse_factories(self):
        c,m = self.actual(); self.assertEqual(tuple(prepare_mode(c,m,MOUSE)),REAL)
    def test_actual_factory_identity(self):
        c,m = self.actual(); result = prepare_mode(c,m,MODE)
        from core.camera import CameraModule
        from hand.hand_detector import HandDetector
        from ui.overlay import ScreenStatus
        self.assertEqual(tuple(result.values()),(CameraModule,HandDetector,ScreenStatus))
    def test_factories_not_executed(self):
        c,m = self.synthetic({'a':()}, {'a':True})
        with patch.object(m._loader,'load_factory') as load:
            factory = load.return_value
            self.assertIs(prepare_mode(c,m,MODE)['a'],factory)
            factory.assert_not_called()

    # Disabled policy: 4
    def test_disabled_root(self):
        c,m = self.synthetic({'a':()}, {'a':False}); self.reject_without_load(c,m)
    def test_unconfigured_root(self):
        c,m = self.synthetic({'a':()}, {}); self.reject_without_load(c,m)
    def test_disabled_mode(self):
        c,m = self.synthetic({'a':()}, {'a':True}, enabled=False); self.reject_without_load(c,m)
    def test_missing_mode(self):
        c,m = self.synthetic({'a':()}, {'a':True})
        with patch.object(m._loader,'load_factory') as load:
            with self.assertRaises(ValueError): prepare_mode(c,m,MOUSE)
            load.assert_not_called()

    # Transitive enablement: 4
    def test_disabled_dependency(self):
        c,m = self.synthetic({'a':('b',),'b':()}, {'a':True,'b':False}); self.reject_without_load(c,m)
    def test_unconfigured_transitive(self):
        c,m = self.synthetic({'a':('b',),'b':('c',),'c':()}, {'a':True,'b':True}); self.reject_without_load(c,m)
    def test_enabled_chain(self):
        c,m = self.synthetic({'a':('b',),'b':('c',),'c':()}, dict.fromkeys('abc',True))
        self.assertEqual(tuple(prepare_mode(c,m,MODE)),('c','b','a'))
    def test_enabled_diamond(self):
        c,m = self.synthetic({'a':('b','c'),'b':('d',),'c':('d',),'d':()},dict.fromkeys('abcd',True))
        self.assertEqual(tuple(prepare_mode(c,m,MODE)),('d','b','c','a'))

    # Failure/state: 3
    def test_incompatible_preflight(self):
        c,m = self.synthetic({'a':(), 'b':()}, {'a':True,'b':True}, roots=('a','b'), apis={'b':99})
        self.reject_without_load(c,m)
    def test_failed_reload_preserves_preparation(self):
        c,m = self.synthetic({'a':()}, {'a':True})
        self.path.write_text('schema_version: 99',encoding='utf-8')
        with self.assertRaises(ValueError): c.load()
        self.assertEqual(tuple(prepare_mode(c,m,MODE)),('a',))
    def test_failed_policy_preserves_registry(self):
        c,m = self.synthetic({'a':('b',),'b':()}, {'a':True,'b':False})
        before = m.get_all_plugins(); self.reject_without_load(c,m)
        self.assertEqual(m.get_all_plugins(),before); self.assertTrue(c.is_plugin_enabled('a'))

    # Fresh processes: 3
    def fresh(self, body):
        setup = '''import sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd() / 'tests'))
from test_plugin_config_integration import *
'''
        result = subprocess.run([sys.executable,'-c',setup+body],cwd=ROOT,capture_output=True,text=True,timeout=90)
        self.assertEqual(result.returncode,0,result.stdout+'\n'+result.stderr)
        print(result.stdout.strip())

    def test_fresh_metadata_only(self):
        self.fresh('''c=PluginConfig(ROOT/'config/plugins.yaml'); c.load()
m=manager(ROOT/'plugins/manifests')
for mode in c.get_enabled_modes(): m.validate_plugins(c.get_required_plugins(mode))
assert not any(x in sys.modules for x in ('cv2','mediapipe','torch','ultralytics','core.camera','hand.hand_detector','ui.overlay'))
print('Fresh-process configuration metadata isolation: PASS')
''')
    def test_fresh_camera_only(self):
        self.fresh('''with tempfile.TemporaryDirectory() as d:
    p=Path(d)/'plugins.yaml'
    p.write_text('schema_version: 1\\nplugins: {camera: {enabled: true}}\\nmodes: {HAND_GESTURE: {enabled: true, plugins: [camera]}}',encoding='utf-8')
    c=PluginConfig(p); c.load(); m=manager(ROOT/'plugins/manifests')
    assert tuple(prepare_mode(c,m,MODE))==('camera',)
    assert 'core.camera' in sys.modules
    assert not any(x in sys.modules for x in ('mediapipe','torch','ultralytics','hand.hand_detector','ui.overlay'))
print('Fresh-process camera-only preparation: PASS')
''')
    def test_fresh_disabled_preflight(self):
        self.fresh('''with tempfile.TemporaryDirectory() as d:
    p=Path(d)/'plugins.yaml'
    p.write_text('schema_version: 1\\nplugins: {camera: {enabled: true}, hand: {enabled: false}}\\nmodes: {HAND_GESTURE: {enabled: true, plugins: [camera, hand]}}',encoding='utf-8')
    c=PluginConfig(p); c.load(); m=manager(ROOT/'plugins/manifests')
    try: prepare_mode(c,m,MODE)
    except ValueError as e: assert 'hand' in str(e)
    else: raise AssertionError('Disabled plugin accepted')
    assert not any(x in sys.modules for x in ('cv2','mediapipe','torch','ultralytics','core.camera','hand.hand_detector','ui.overlay'))
print('Fresh-process disabled plugin preflight: PASS')
''')

if __name__ == '__main__':
    unittest.main()
