"""Synchronous Gestura application contract tests; no hardware required."""
import unittest
from unittest.mock import Mock, patch
from app.application import GesturaApplication
from app.mode import GesturaMode
from app.application_state import ApplicationState


class ApplicationTests(unittest.TestCase):
    def setUp(self):
        self.a = GesturaApplication(GesturaMode.HAND_GESTURE)
        self.a.lifecycle_manager = Mock()
        self.a.module_manager = Mock()
        self.a.module_manager.has_loaded_modules.return_value = False
        self.a.module_manager.get_loaded_modules.return_value = {}
        self.a.module_manager.unload_modules.return_value = True

    def policy(self):
        self.a.plugin_config = c = Mock()
        self.a.plugin_manager = m = Mock()
        c.is_mode_enabled.return_value = True
        c.get_required_plugins.return_value = ('hand',)
        c.is_plugin_enabled.return_value = True
        m.resolve_plugins.return_value = ('camera', 'hand')
        m.get_plugin.side_effect = lambda p: Mock(dependencies=() if p == 'camera' else ('camera',))
        m.prepare_plugins.return_value = {'camera': Mock(), 'hand': Mock()}
        return c, m

    def test_invalid_mode(self):
        with self.assertRaises(TypeError): GesturaApplication('HAND_GESTURE')

    def test_constructor_empty(self):
        a = GesturaApplication(GesturaMode.HAND_GESTURE)
        self.assertEqual(a.modules, {})
        self.assertIsNone(a.plugin_config)
        self.assertIsNone(a.plugin_manager)
        self.assertIsNone(a.frame_processor)
        self.assertIsNone(a.vision_engine)
        self.assertFalse(a.running)

    def test_plan_uninitialized(self):
        with self.assertRaises(RuntimeError): self.a._prepare_loading_plan()

    def test_disabled_mode(self):
        c,m = self.policy(); c.is_mode_enabled.return_value = False
        with self.assertRaises(ValueError): self.a._prepare_loading_plan()
        m.resolve_plugins.assert_not_called(); m.prepare_plugins.assert_not_called()

    def test_disabled_transitive(self):
        c,m = self.policy(); c.is_plugin_enabled.side_effect = lambda p: p != 'camera'
        with self.assertRaises(ValueError): self.a._prepare_loading_plan()
        m.prepare_plugins.assert_not_called()

    def test_disabled_root(self):
        c,m = self.policy(); c.is_plugin_enabled.side_effect = lambda p: p != 'hand'
        with self.assertRaises(ValueError): self.a._prepare_loading_plan()
        m.prepare_plugins.assert_not_called()

    def test_missing_dependency(self):
        c,m = self.policy(); m.resolve_plugins.side_effect = KeyError('camera')
        with self.assertRaises(KeyError): self.a._prepare_loading_plan()
        m.prepare_plugins.assert_not_called()

    def test_valid_plan(self):
        c,m = self.policy(); f,d = self.a._prepare_loading_plan()
        self.assertEqual(tuple(f), ('camera','hand'))
        self.assertEqual(d, {'camera':(), 'hand':('camera',)})
        m.prepare_plugins.assert_called_once_with(('hand',))

    def test_initialize_wrong_state(self):
        with patch('app.application.get_state', return_value=ApplicationState.CLOSED), patch.object(self.a,'_initialize_plugin_system') as setup:
            self.assertFalse(self.a.initialize()); setup.assert_not_called()

    def test_initialize_retained(self):
        self.a.module_manager.has_loaded_modules.return_value = True
        with patch('app.application.get_state', return_value=ApplicationState.LOADING), patch.object(self.a,'_initialize_plugin_system') as setup:
            self.assertFalse(self.a.initialize()); setup.assert_not_called()

    def test_initialize_unsupported(self):
        self.a.mode = GesturaMode.EYE_GAZE
        with patch('app.application.get_state', return_value=ApplicationState.LOADING), patch.object(self.a,'_initialize_plugin_system') as setup:
            self.assertFalse(self.a.initialize()); setup.assert_not_called()

    def test_initialize_success(self):
        modules = {'camera': Mock()}; factories = {'camera':Mock()}; deps = {'camera':()}
        self.a.module_manager.load_modules.return_value = modules
        with patch('app.application.get_state', return_value=ApplicationState.LOADING), patch.object(self.a,'_initialize_plugin_system'), patch.object(self.a,'_prepare_loading_plan',return_value=(factories,deps)), patch.object(self.a,'_initialize_runtime') as runtime:
            self.assertTrue(self.a.initialize()); runtime.assert_called_once_with()
        self.a.module_manager.load_modules.assert_called_once_with(factories,deps)
        self.assertEqual(self.a.modules, modules)

    def test_initialize_failure(self):
        with patch('app.application.get_state', return_value=ApplicationState.LOADING), patch.object(self.a,'_initialize_plugin_system',side_effect=ValueError('bad config')), patch.object(self.a,'cleanup') as cleanup:
            self.assertFalse(self.a.initialize()); cleanup.assert_called_once_with()

    def test_runtime_construction_failure(self):
        with patch('app.application.get_state', return_value=ApplicationState.LOADING), patch.object(self.a,'_initialize_plugin_system'), patch.object(self.a,'_prepare_loading_plan',return_value=({},{})), patch.object(self.a,'_initialize_runtime',side_effect=RuntimeError('bad runtime')), patch.object(self.a,'cleanup') as cleanup:
            self.assertFalse(self.a.initialize()); cleanup.assert_called_once_with()

    def test_start_retained(self):
        self.a.module_manager.has_loaded_modules.return_value = True
        self.assertFalse(self.a.start()); self.a.lifecycle_manager.start.assert_not_called()

    def test_start_lifecycle_rejected(self):
        self.a.lifecycle_manager.start.return_value = False
        with patch.object(self.a,'initialize') as init:
            self.assertFalse(self.a.start()); init.assert_not_called()

    def check_start(self, init, activate, run, stop, expected):
        self.a.lifecycle_manager.start.return_value = True
        self.a.lifecycle_manager.activate.return_value = activate
        with patch.object(self.a,'initialize',return_value=init), patch.object(self.a,'run',return_value=run) as r, patch.object(self.a,'stop',return_value=stop) as s:
            self.assertIs(self.a.start(),expected); s.assert_called_once_with()
            self.assertEqual(r.call_count, int(init and activate))

    def test_start_success(self): self.check_start(True,True,True,True,True)
    def test_start_init_failure(self): self.check_start(False,True,True,True,False)
    def test_start_activation_failure(self): self.check_start(True,False,True,True,False)
    def test_start_run_failure(self): self.check_start(True,True,False,True,False)
    def test_start_stop_failure(self): self.check_start(True,True,True,False,False)

    def test_run_inactive(self):
        with patch('app.application.get_state',return_value=ApplicationState.CLOSED): self.assertFalse(self.a.run())

    def test_run_no_engine(self):
        with patch('app.application.get_state',return_value=ApplicationState.ACTIVE): self.assertFalse(self.a.run())

    def test_run_success(self):
        self.a.vision_engine = Mock(); self.a.vision_engine.start.return_value = True
        with patch('app.application.get_state',return_value=ApplicationState.ACTIVE): self.assertTrue(self.a.run())

    def test_run_exception(self):
        self.a.vision_engine = Mock(); self.a.vision_engine.start.side_effect = RuntimeError('runtime')
        with patch('app.application.get_state',return_value=ApplicationState.ACTIVE): self.assertFalse(self.a.run())

    def test_cleanup_running_defers(self):
        self.a.vision_engine = Mock(); self.a.vision_engine.is_running.return_value = True
        self.assertFalse(self.a.cleanup()); self.a.vision_engine.stop.assert_called_once_with()
        self.a.module_manager.unload_modules.assert_not_called()

    def test_cleanup_success(self):
        self.a.plugin_config = Mock(); self.a.plugin_manager = Mock(); self.a.frame_processor = Mock()
        self.assertTrue(self.a.cleanup()); self.assertEqual(self.a.modules,{})
        self.assertIsNone(self.a.plugin_config); self.assertIsNone(self.a.plugin_manager); self.assertIsNone(self.a.frame_processor)

    def test_cleanup_retains_failed(self):
        retained = {'camera':Mock()}; self.a.module_manager.unload_modules.return_value = False
        self.a.module_manager.get_loaded_modules.return_value = retained
        self.assertFalse(self.a.cleanup()); self.assertEqual(self.a.modules,retained)

    def test_stop_cleanup_failure(self):
        with patch.object(self.a,'cleanup',return_value=False): self.assertFalse(self.a.stop())
        self.a.lifecycle_manager.stop.assert_not_called()

    def test_stop_already_closed(self):
        with patch('app.application.get_state',return_value=ApplicationState.CLOSED): self.assertTrue(self.a.stop())
        self.a.lifecycle_manager.stop.assert_not_called()

    def test_stop_active(self):
        self.a.lifecycle_manager.stop.return_value = True
        with patch('app.application.get_state',return_value=ApplicationState.ACTIVE): self.assertTrue(self.a.stop())
        self.a.lifecycle_manager.stop.assert_called_once_with()

    def test_stop_running_defers(self):
        self.a.vision_engine = Mock(); self.a.vision_engine.is_running.return_value = True
        self.assertFalse(self.a.stop()); self.a.vision_engine.stop.assert_called_once_with()
        self.a.module_manager.unload_modules.assert_not_called()

    def test_running_property(self):
        self.a.vision_engine = Mock(); self.a.vision_engine.is_running.return_value = True
        self.assertTrue(self.a.running)
        self.a.vision_engine.is_running.return_value = False; self.assertFalse(self.a.running)


if __name__ == '__main__': unittest.main()
