"""Configuration-to-runtime integration, with simulated hardware.
Run from Gestura root. The coordinator is test-only, not Application code.
"""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
import yaml
from app.mode import GesturaMode
from app.module_loader import ModuleLoader
from core.base_module import BaseModule
from plugins.plugin_config import PluginConfig
from plugins.plugin_registry import PluginRegistry
from plugins.plugin_discovery import PluginDiscovery
from plugins.dependency_resolver import DependencyResolver
from plugins.plugin_loader import PluginLoader
from plugins.plugin_manager import PluginManager

ROOT = Path(__file__).resolve().parents[1]
MODE = GesturaMode.HAND_GESTURE

def manager(directory):
    registry = PluginRegistry()
    m = PluginManager(registry, PluginDiscovery(directory), DependencyResolver(registry), PluginLoader())
    m.discover_plugins()
    return m

def prepare(config, manager, mode):
    roots = config.get_required_plugins(mode)
    order = manager.resolve_plugins(roots)
    for pid in order:
        if not config.is_plugin_enabled(pid):
            raise ValueError(f'Disabled plugin: {pid}')
    factories = manager.prepare_plugins(roots)
    deps = {pid: manager.get_plugin(pid).dependencies for pid in order}
    return factories, deps

class RuntimeIntegrationTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.manifests = self.root / 'manifests'
        self.manifests.mkdir()
        self.runtime = ModuleLoader()
        self.events = []
        self.objects = {}
        self.factories = {}
        self.addCleanup(self.runtime.unload_modules)

    def synthetic(self, graph, flags=None, roots=('d','other'), enabled=True, apis=None):
        for pid, deps in graph.items():
            data = dict(plugin_id=pid, name=pid, version='1.0.0', api_version=(apis or {}).get(pid,1), entry_point='builtins:dict', dependencies=list(deps))
            (self.manifests / f'{pid}.yaml').write_text(yaml.safe_dump(data), encoding='utf-8')
            obj = Mock(spec=BaseModule)
            obj.initialize.side_effect = lambda p=pid: self.events.append(('init',p)) or True
            obj.cleanup.side_effect = lambda p=pid: self.events.append(('cleanup',p))
            self.objects[pid] = obj
            self.factories[pid] = Mock(side_effect=lambda p=pid: self.events.append(('create',p)) or self.objects[p])
        flags = {p:True for p in graph} if flags is None else flags
        path = self.root / 'plugins.yaml'
        path.write_text(yaml.safe_dump(dict(schema_version=1, plugins={p:{'enabled':v} for p,v in flags.items()}, modes={MODE.name:{'enabled':enabled,'plugins':list(roots)}})), encoding='utf-8')
        c = PluginConfig(path); c.load()
        return c, manager(self.manifests)

    def diamond(self, **kw):
        return self.synthetic({'a':(), 'b':('a',), 'c':('a',), 'd':('b','c'), 'other':()}, **kw)

    def plan(self, c, m):
        # Replace factory resolution at the import boundary only; real compatibility checks run.
        with patch.object(m._loader, 'load_factory', side_effect=lambda meta: self.factories[meta.plugin_id]):
            return prepare(c,m,MODE)

    def load(self, c, m):
        return self.runtime.load_modules(*self.plan(c,m))

    def actual(self):
        c = PluginConfig(ROOT / 'config' / 'plugins.yaml'); c.load()
        return c, manager(ROOT / 'plugins' / 'manifests')

    def test_actual_hand_plan(self):
        c,m = self.actual(); f,d = prepare(c,m,MODE)
        self.assertEqual(tuple(f), ('camera','hand','overlay'))
        self.runtime.validate_loading_plan(f,d)
        self.assertFalse(self.runtime.has_loaded_modules())

    def test_actual_mouse_plan(self):
        c,m = self.actual(); f,d = prepare(c,m,GesturaMode.VIRTUAL_MOUSE)
        self.assertEqual(tuple(f), ('camera','hand','overlay'))
        self.runtime.validate_loading_plan(f,d)

    def test_actual_factory_contract(self):
        c,m = self.actual(); f,d = prepare(c,m,MODE)
        self.assertTrue(all(callable(x) for x in f.values()))
        self.assertEqual(d,{p:m.get_plugin(p).dependencies for p in f})

    def test_diamond_order(self):
        c,m = self.diamond(); result = self.load(c,m)
        order = ('a','b','c','d','other')
        self.assertEqual(tuple(result),order)
        self.assertEqual(self.events, [('create',p) for p in order]+[('init',p) for p in order])

    def test_reverse_cleanup(self):
        c,m = self.diamond(); self.load(c,m); self.events.clear()
        self.assertIs(self.runtime.unload_modules(),True)
        self.assertEqual(self.events,[('cleanup',p) for p in ('other','d','c','b','a')])
        self.assertFalse(self.runtime.has_loaded_modules())

    def test_cleanup_diamond_failure(self):
        c,m = self.diamond(); self.load(c,m); self.events.clear()
        self.objects['d'].cleanup.side_effect = None; self.objects['d'].cleanup.return_value = False
        self.assertIs(self.runtime.unload_modules(),False)
        self.assertEqual(set(self.runtime.get_loaded_modules()),{'a','b','c','d'})
        self.assertEqual(self.events,[('cleanup','other')])
        for p in ('a','b','c'): self.objects[p].cleanup.assert_not_called()

    def test_cleanup_retry(self):
        c,m = self.diamond(); self.load(c,m)
        self.objects['d'].cleanup.side_effect = None; self.objects['d'].cleanup.return_value = False
        self.assertFalse(self.runtime.unload_modules())
        self.objects['d'].cleanup.return_value = True
        self.assertTrue(self.runtime.unload_modules())
        self.assertEqual(self.runtime._dependencies,{})

    def test_cleanup_exception(self):
        c,m = self.diamond(); self.load(c,m)
        self.objects['b'].cleanup.side_effect = RuntimeError('cleanup')
        self.assertFalse(self.runtime.unload_modules())
        self.assertEqual(set(self.runtime.get_loaded_modules()),{'a','b'})
        self.objects['a'].cleanup.assert_not_called()

    def test_init_failure_rollback(self):
        c,m = self.diamond(); self.objects['b'].initialize.side_effect = None; self.objects['b'].initialize.return_value = False
        self.assertIsNone(self.load(c,m))
        self.objects['c'].initialize.assert_not_called()
        self.assertFalse(self.runtime.has_loaded_modules())
        for obj in self.objects.values(): obj.cleanup.assert_called_once()

    def test_factory_failure_rollback(self):
        c,m = self.diamond(); self.factories['c'].side_effect = RuntimeError('factory')
        self.assertIsNone(self.load(c,m)); self.assertFalse(self.runtime.has_loaded_modules())
        self.objects['a'].cleanup.assert_called_once(); self.objects['b'].cleanup.assert_called_once()
        self.objects['a'].initialize.assert_not_called(); self.objects['d'].cleanup.assert_not_called()

    def test_failed_rollback_blocks_reload(self):
        c,m = self.diamond(); self.objects['d'].initialize.side_effect = None; self.objects['d'].initialize.return_value = False
        self.objects['d'].cleanup.side_effect = None; self.objects['d'].cleanup.return_value = False
        f,d = self.plan(c,m); self.assertIsNone(self.runtime.load_modules(f,d))
        self.assertEqual(set(self.runtime.get_loaded_modules()),{'a','b','c','d'})
        self.assertIsNone(self.runtime.load_modules(f,d))
        for fn in f.values(): fn.assert_called_once()

    def reject(self,c,m,error):
        with patch.object(m._loader,'load_factory') as load:
            with self.assertRaises(error): prepare(c,m,MODE)
            load.assert_not_called()
        self.assertFalse(self.runtime.has_loaded_modules())
        self.assertEqual(self.events,[])

    def test_disabled_transitive(self):
        c,m = self.diamond(flags={'a':False,'b':True,'c':True,'d':True,'other':True}); self.reject(c,m,ValueError)

    def test_missing_transitive(self):
        c,m = self.diamond(flags={'b':True,'c':True,'d':True,'other':True}); self.reject(c,m,ValueError)

    def test_disabled_mode(self):
        c,m = self.diamond(enabled=False); self.reject(c,m,ValueError)

    def test_incompatible_dependency(self):
        c,m = self.diamond(apis={'a':2}); self.reject(c,m,ValueError)

    def test_unknown_dependency(self):
        c,m = self.synthetic({'d':('missing',)},roots=('d',)); self.reject(c,m,KeyError)

    def test_cycle(self):
        c,m = self.synthetic({'a':('b',),'b':('a',)},roots=('a',)); self.reject(c,m,ValueError)

    def test_plan_snapshot(self):
        c,m = self.diamond(); f,d = self.plan(c,m); self.runtime.load_modules(f,d)
        d.clear(); f.clear()
        self.assertEqual(self.runtime._dependencies['d'],('b','c'))
        self.assertTrue(self.runtime.unload_modules())

    def test_reload_after_cleanup(self):
        c,m = self.diamond(); self.load(c,m); self.assertTrue(self.runtime.unload_modules())
        # Fresh independently created instances for second load.
        for p in self.factories:
            obj = Mock(spec=BaseModule); obj.initialize.return_value=True; obj.cleanup.return_value=None
            self.factories[p] = Mock(return_value=obj)
        self.assertEqual(tuple(self.load(c,m)),('a','b','c','d','other'))
        self.assertTrue(self.runtime.unload_modules())

if __name__ == '__main__': unittest.main()
