"""Production Application orchestration with real configuration and simulated hardware.
Run with unittest discovery from the Gestura root. No camera or mouse access.
"""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
import yaml
from app.application import GesturaApplication
from app.mode import GesturaMode
from app.application_state import ApplicationState, get_state
from core.base_module import BaseModule
from plugins.plugin_loader import PluginLoader


class ApplicationIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.assertIs(get_state(), ApplicationState.CLOSED)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / 'config').mkdir()
        (self.root / 'plugins' / 'manifests').mkdir(parents=True)
        self.a = GesturaApplication(GesturaMode.HAND_GESTURE)
        self.events = []
        self.objects = {}
        self.factories = {}
        self.engine = Mock()
        self.engine.start.return_value = True
        self.engine.is_running.return_value = False
        self.addCleanup(self.a.stop)
        # Redirect only the project root; use production setup and policy methods.
        p = patch('app.application.__file__', str(self.root / 'app' / 'application.py'))
        p.start(); self.addCleanup(p.stop)
        p = patch.object(PluginLoader, 'load_factory', autospec=True, side_effect=self.factory_for)
        self.import_boundary = p.start(); self.addCleanup(p.stop)
        p = patch.object(self.a, '_initialize_runtime', side_effect=self.runtime)
        self.runtime_boundary = p.start(); self.addCleanup(p.stop)

    def factory_for(self, loader, metadata):
        self.events.append(('prepare', metadata.plugin_id))
        return self.factories[metadata.plugin_id]

    def runtime(self):
        self.events.append(('runtime', get_state()))
        self.a.vision_engine = self.engine

    def setup_plan(self, flags=None, roots=('hand','overlay'), enabled=True, graph=None, apis=None):
        if graph is None: graph = {'camera':(), 'hand':('camera',), 'overlay':()}
        for pid, deps in graph.items():
            manifest = dict(plugin_id=pid, name=pid, version='1.0.0', api_version=(apis or {}).get(pid,1), entry_point='builtins:dict', dependencies=list(deps))
            (self.root / 'plugins' / 'manifests' / f'{pid}.yaml').write_text(yaml.safe_dump(manifest), encoding='utf-8')
            obj = Mock(spec=BaseModule)
            obj.initialize.side_effect = lambda p=pid: self.events.append(('init',p)) or True
            obj.cleanup.side_effect = lambda p=pid: self.events.append(('cleanup',p)) or True
            self.objects[pid] = obj
            self.factories[pid] = Mock(side_effect=lambda p=pid: self.events.append(('create',p)) or self.objects[p])
        if flags is None: flags = dict.fromkeys(graph, True)
        config = dict(schema_version=1, plugins={p:{'enabled':v} for p,v in flags.items()}, modes={'HAND_GESTURE':{'enabled':enabled,'plugins':list(roots)}})
        (self.root / 'config' / 'plugins.yaml').write_text(yaml.safe_dump(config, sort_keys=False), encoding='utf-8')

    def assert_closed(self):
        self.assertIs(get_state(), ApplicationState.CLOSED)
        self.assertFalse(self.a.running)
        self.assertEqual(self.a.modules,{})
        self.assertFalse(self.a.module_manager.has_loaded_modules())

    def assert_rejected(self):
        self.assertIs(self.a.start(),False)
        self.assert_closed()
        self.import_boundary.assert_not_called()
        self.runtime_boundary.assert_not_called()
        for factory in self.factories.values(): factory.assert_not_called()

    def test_complete_lifecycle(self):
        self.setup_plan()
        self.engine.start.side_effect = lambda: self.assertIs(get_state(), ApplicationState.ACTIVE) or True
        self.assertIs(self.a.start(),True)
        self.assert_closed()
        order = ('camera','hand','overlay')
        self.assertEqual(self.events, [(stage,p) for stage in ('prepare','create','init') for p in order] + [('runtime',ApplicationState.LOADING)] + [('cleanup',p) for p in reversed(order)])
        self.assertIsNone(self.a.plugin_manager)
        self.assertIsNone(self.a.plugin_config)

    def test_disabled_mode(self):
        self.setup_plan(enabled=False); self.assert_rejected()

    def test_disabled_root(self):
        self.setup_plan(flags={'camera':True,'hand':False,'overlay':True}); self.assert_rejected()

    def test_disabled_transitive(self):
        self.setup_plan(flags={'camera':False,'hand':True,'overlay':True}); self.assert_rejected()

    def test_unconfigured_transitive(self):
        self.setup_plan(flags={'hand':True,'overlay':True}); self.assert_rejected()

    def test_missing_dependency(self):
        self.setup_plan(graph={'hand':('camera',),'overlay':()}); self.assert_rejected()

    def test_cycle(self):
        self.setup_plan(graph={'camera':('hand',),'hand':('camera',),'overlay':()}); self.assert_rejected()

    def test_incompatible_late_plugin(self):
        self.setup_plan(apis={'overlay':2}); self.assert_rejected()

    def test_invalid_config(self):
        self.setup_plan(); (self.root/'config'/'plugins.yaml').write_text('schema_version: [',encoding='utf-8'); self.assert_rejected()

    def test_factory_failure(self):
        self.setup_plan(); self.factories['hand'].side_effect = RuntimeError('factory failure')
        self.assertFalse(self.a.start()); self.assert_closed()
        self.objects['camera'].cleanup.assert_called_once()
        self.objects['camera'].initialize.assert_not_called()
        self.factories['overlay'].assert_not_called()

    def test_init_failure(self):
        self.setup_plan(); self.objects['hand'].initialize.side_effect = None; self.objects['hand'].initialize.return_value = False
        self.assertFalse(self.a.start()); self.assert_closed()
        self.objects['overlay'].initialize.assert_not_called()
        for obj in self.objects.values(): obj.cleanup.assert_called_once()

    def test_runtime_construction_failure(self):
        self.setup_plan(); self.runtime_boundary.side_effect = RuntimeError('runtime failure')
        self.assertFalse(self.a.start()); self.assert_closed()
        for obj in self.objects.values(): obj.cleanup.assert_called_once()
        self.engine.start.assert_not_called()

    def test_run_false(self):
        self.setup_plan(); self.engine.start.return_value = False
        self.assertFalse(self.a.start()); self.assert_closed()

    def test_run_exception(self):
        self.setup_plan(); self.engine.start.side_effect = RuntimeError('processing failure')
        self.assertFalse(self.a.start()); self.assert_closed()

    def test_cleanup_failure_and_retry(self):
        self.setup_plan(); hand = self.objects['hand']; hand.cleanup.side_effect = None; hand.cleanup.return_value = False
        try:
            self.assertFalse(self.a.start())
            self.assertIs(get_state(),ApplicationState.ACTIVE)
            self.assertEqual(set(self.a.modules),{'camera','hand'})
            self.objects['camera'].cleanup.assert_not_called()
            count = self.import_boundary.call_count
            self.assertFalse(self.a.start())
            self.assertEqual(self.import_boundary.call_count,count)
        finally:
            hand.cleanup.return_value = True
            self.a.stop()
        self.assert_closed()

    def test_restart(self):
        self.setup_plan(); self.assertTrue(self.a.start()); self.assert_closed()
        first = self.objects.copy()
        self.setup_plan(); self.assertTrue(self.a.start()); self.assert_closed()
        for pid in first: self.assertIsNot(first[pid],self.objects[pid])

    def test_stop_idempotent(self):
        self.setup_plan(); self.assertTrue(self.a.start()); self.assertTrue(self.a.stop()); self.assert_closed()
        for obj in self.objects.values(): obj.cleanup.assert_called_once()


if __name__ == '__main__':
    unittest.main()
