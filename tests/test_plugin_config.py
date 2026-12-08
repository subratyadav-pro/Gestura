"""PluginConfig unit tests. Run from the Gestura repository root."""
import copy
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml
from app.mode import GesturaMode
from plugins.plugin_config import PluginConfig

H = GesturaMode.HAND_GESTURE
V = GesturaMode.VIRTUAL_MOUSE
E = GesturaMode.EYE_GAZE


def valid():
    return {'schema_version': 1,
            'plugins': {'camera': {'enabled': True}, 'hand': {'enabled': True}, 'eye': {'enabled': False}},
            'modes': {H.name: {'enabled': True, 'plugins': ['camera', 'hand']},
                      V.name: {'enabled': True, 'plugins': ['hand', 'camera']},
                      E.name: {'enabled': False, 'plugins': []}}}


class ConfigTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / 'plugins.yaml'
        self.write(valid())
        self.config = PluginConfig(self.path)

    def write(self, data):
        self.path.write_text(yaml.safe_dump(data, sort_keys=False), encoding='utf-8')

    def loaded(self, data=None):
        if data is not None:
            self.write(data)
        self.config.load()
        return self.config

    def reject(self, data, error):
        with self.assertRaises(error):
            self.config.validate_config(data)

    def test_constructor_path(self): self.assertFalse(PluginConfig(self.path).is_loaded())
    def test_constructor_string(self): self.assertFalse(PluginConfig(str(self.path)).is_loaded())
    def test_constructor_none(self):
        with self.assertRaises(TypeError): PluginConfig(None)
    def test_constructor_integer(self):
        with self.assertRaises(TypeError): PluginConfig(1)
    def test_constructor_empty(self):
        with self.assertRaises(ValueError): PluginConfig('')
    def test_constructor_whitespace(self):
        with self.assertRaises(ValueError): PluginConfig('  ')
    def test_constructor_missing(self):
        with self.assertRaises(FileNotFoundError): PluginConfig(self.path.with_name('missing.yaml'))
    def test_constructor_directory(self):
        with self.assertRaises(IsADirectoryError): PluginConfig(self.path.parent)
    def test_constructor_bad_extension(self):
        p = self.path.with_suffix('.txt'); p.touch()
        with self.assertRaises(ValueError): PluginConfig(p)
    def test_constructor_alternate_extensions(self):
        for suffix in ('.yml', '.YAML', '.YML'):
            with self.subTest(suffix=suffix):
                p = self.path.with_suffix(suffix); p.touch()
                self.assertFalse(PluginConfig(p).is_loaded())

    def test_read_valid(self): self.assertEqual(self.config.read_config(), valid())
    def test_read_empty_dict(self):
        self.write({}); self.assertEqual(self.config.read_config(), {})
    def test_read_empty_file(self): self.bad_yaml('')
    def test_read_comments(self): self.bad_yaml('# comment\n')
    def test_read_null(self): self.bad_yaml('null')
    def test_read_list(self): self.bad_yaml('[camera, hand]')
    def test_read_scalar(self): self.bad_yaml('42')
    def test_read_duplicate_root(self): self.bad_yaml('plugins: {}\nplugins: {}\n')
    def test_read_duplicate_nested(self): self.bad_yaml('plugins:\n  camera:\n    enabled: true\n    enabled: false\n')
    def test_read_bad_syntax(self): self.bad_yaml('plugins: [', chained=True)
    def test_read_unsafe_tag(self): self.bad_yaml('!!python/object:builtins.object {}', chained=True)
    def test_read_merge(self): self.bad_yaml('base: &b {enabled: true}\nplugins: {<<: *b}', chained=True)

    def bad_yaml(self, text, chained=False):
        self.path.write_text(text, encoding='utf-8')
        with self.assertRaises(ValueError) as cm: self.config.read_config()
        if chained: self.assertIsInstance(cm.exception.__cause__, yaml.YAMLError)
        self.assertFalse(self.config.is_loaded())

    def test_root_valid(self): self.assertIsNone(self.config.validate_config(valid()))
    def test_root_type(self): self.reject([], TypeError)
    def test_root_nonstring_key(self):
        d=valid(); d[1]=True; self.reject(d, TypeError)
    def test_root_missing_version(self):
        d=valid(); del d['schema_version']; self.reject(d, ValueError)
    def test_root_missing_plugins(self):
        d=valid(); del d['plugins']; self.reject(d, ValueError)
    def test_root_missing_modes(self):
        d=valid(); del d['modes']; self.reject(d, ValueError)
    def test_root_unknown(self):
        d=valid(); d['extra']=True; self.reject(d, ValueError)
    def test_root_version_bool(self): self.version_bad(True, TypeError)
    def test_root_version_string(self): self.version_bad('1', TypeError)
    def test_root_version_float(self): self.version_bad(1.0, TypeError)
    def test_root_version_unsupported(self): self.version_bad(2, ValueError)
    def test_root_empty_sections(self):
        self.assertIsNone(self.config.validate_config({'schema_version':1,'plugins':{},'modes':{}}))
    def version_bad(self, version, error):
        d=valid(); d['schema_version']=version; self.reject(d,error)

    def plugin_bad(self, plugins, error):
        d=valid(); d['plugins']=plugins; self.reject(d,error)
    def test_plugin_section_type(self): self.plugin_bad([],TypeError)
    def test_plugin_id_type(self): self.plugin_bad({1:{'enabled':True}},TypeError)
    def test_plugin_id_uppercase(self): self.plugin_bad({'Camera':{'enabled':True}},ValueError)
    def test_plugin_id_empty(self): self.plugin_bad({'':{'enabled':True}},ValueError)
    def test_plugin_id_format(self):
        for p in ('1camera','a b','a/b'):
            with self.subTest(p=p): self.plugin_bad({p:{'enabled':True}},ValueError)
    def test_plugin_settings_type(self): self.plugin_bad({'camera':True},TypeError)
    def test_plugin_key_type(self): self.plugin_bad({'camera':{1:True}},TypeError)
    def test_plugin_missing_enabled(self): self.plugin_bad({'camera':{}},ValueError)
    def test_plugin_unknown_key(self): self.plugin_bad({'camera':{'enabled':True,'debug':False}},ValueError)
    def test_plugin_enabled_int(self): self.plugin_bad({'camera':{'enabled':1}},TypeError)
    def test_plugin_enabled_string(self): self.plugin_bad({'camera':{'enabled':'true'}},TypeError)
    def test_plugin_valid_ids(self):
        d=valid(); d['plugins']={'a-b.c_2':{'enabled':False}}; self.assertIsNone(self.config.validate_config(d))

    def mode_bad(self, modes, error):
        d=valid(); d['modes']=modes; self.reject(d,error)
    def setting_bad(self, setting, error): self.mode_bad({H.name:setting},error)
    def test_mode_section_type(self): self.mode_bad([],TypeError)
    def test_mode_name_type(self): self.mode_bad({1:{}},TypeError)
    def test_mode_unknown_name(self): self.mode_bad({'UNKNOWN':{}},ValueError)
    def test_mode_lowercase_name(self): self.mode_bad({H.name.lower():{}},ValueError)
    def test_mode_settings_type(self): self.setting_bad(True,TypeError)
    def test_mode_key_type(self): self.setting_bad({1:True},TypeError)
    def test_mode_missing_enabled(self): self.setting_bad({'plugins':[]},ValueError)
    def test_mode_missing_plugins(self): self.setting_bad({'enabled':False},ValueError)
    def test_mode_unknown_key(self): self.setting_bad({'enabled':False,'plugins':[],'extra':0},ValueError)
    def test_mode_enabled_int(self): self.setting_bad({'enabled':1,'plugins':[]},TypeError)
    def test_mode_enabled_string(self): self.setting_bad({'enabled':'false','plugins':[]},TypeError)
    def test_mode_plugins_string(self): self.setting_bad({'enabled':True,'plugins':'camera'},TypeError)
    def test_mode_plugins_tuple(self): self.setting_bad({'enabled':True,'plugins':('camera',)},TypeError)
    def test_mode_plugins_none(self): self.setting_bad({'enabled':False,'plugins':None},TypeError)
    def test_mode_plugin_id_type(self): self.setting_bad({'enabled':True,'plugins':[1]},TypeError)
    def test_mode_plugin_id_format(self): self.setting_bad({'enabled':True,'plugins':['Camera']},ValueError)
    def test_mode_duplicate_plugin(self): self.setting_bad({'enabled':True,'plugins':['camera','camera']},ValueError)
    def test_mode_enabled_empty(self): self.setting_bad({'enabled':True,'plugins':[]},ValueError)
    def test_mode_disabled_nonempty(self):
        d=valid(); d['modes'][E.name]['plugins']=['eye']; self.assertIsNone(self.config.validate_config(d))
    def test_mode_disabled_invalid_list(self):
        self.setting_bad({'enabled':False,'plugins':['camera','camera']},ValueError)

    def test_load_success(self): self.assertIsNone(self.config.load()); self.assertTrue(self.config.is_loaded())
    def test_load_initial_invalid_schema(self):
        self.write({})
        with self.assertRaises(ValueError): self.config.load()
        self.assertFalse(self.config.is_loaded())
    def test_load_initial_invalid_yaml(self):
        self.path.write_text('[',encoding='utf-8')
        with self.assertRaises(ValueError): self.config.load()
        self.assertFalse(self.config.is_loaded())
    def test_load_reload_success(self):
        self.loaded(); d=valid(); d['plugins']['eye']['enabled']=True; self.loaded(d); self.assertTrue(self.config.is_plugin_enabled('eye'))
    def test_load_reload_invalid_schema(self):
        self.loaded(); self.write({})
        with self.assertRaises(ValueError): self.config.load()
        self.assertEqual(self.config.get_enabled_plugins(),('camera','hand'))
    def test_load_reload_invalid_yaml(self):
        self.loaded(); self.path.write_text('[',encoding='utf-8')
        with self.assertRaises(ValueError): self.config.load()
        self.assertTrue(self.config.is_loaded()); self.assertEqual(self.config.get_required_plugins(H),('camera','hand'))
    def test_load_deleted_file(self):
        self.loaded(); self.path.unlink()
        with self.assertRaises(FileNotFoundError): self.config.load()
        self.assertTrue(self.config.is_loaded())
    def test_load_order(self):
        with patch.object(self.config,'read_config',return_value=valid()) as read, patch.object(self.config,'validate_config',wraps=self.config.validate_config) as validate:
            self.config.load(); read.assert_called_once_with(); validate.assert_called_once_with(valid())
        self.assertTrue(self.config.is_loaded())

    def test_status_initial(self): self.assertIs(self.config.is_loaded(),False)
    def test_status_read_only(self): self.config.read_config(); self.assertIs(self.config.is_loaded(),False)
    def test_status_validate_only(self): self.config.validate_config(valid()); self.assertIs(self.config.is_loaded(),False)
    def test_status_loaded(self): self.loaded(); self.assertIs(self.config.is_loaded(),True)
    def test_version_unloaded(self):
        with self.assertRaises(RuntimeError): self.config.get_schema_version()
    def test_version_value(self): self.assertEqual(self.loaded().get_schema_version(),1)
    def test_version_exact_type(self): self.assertIs(type(self.loaded().get_schema_version()),int)

    def test_enabled_plugin_unloaded(self):
        with self.assertRaises(RuntimeError): self.config.is_plugin_enabled('camera')
    def test_enabled_plugin_true(self): self.assertIs(self.loaded().is_plugin_enabled('camera'),True)
    def test_enabled_plugin_false(self): self.assertIs(self.loaded().is_plugin_enabled('eye'),False)
    def test_enabled_plugin_missing(self): self.assertIs(self.loaded().is_plugin_enabled('missing'),False)
    def test_enabled_plugin_type(self):
        self.loaded()
        with self.assertRaises(TypeError): self.config.is_plugin_enabled(None)
    def test_enabled_plugin_empty(self):
        self.loaded()
        with self.assertRaises(ValueError): self.config.is_plugin_enabled('')
    def test_enabled_plugin_invalid_format(self):
        self.loaded()
        with self.assertRaises(ValueError): self.config.is_plugin_enabled('Camera')
    def test_enabled_plugins_unloaded(self):
        with self.assertRaises(RuntimeError): self.config.get_enabled_plugins()
    def test_enabled_plugins_order(self): self.assertEqual(self.loaded().get_enabled_plugins(),('camera','hand'))
    def test_enabled_plugins_empty(self):
        d=valid(); d['plugins']={}; self.assertEqual(self.loaded(d).get_enabled_plugins(),())
    def test_enabled_plugins_all_disabled(self):
        d=valid(); d['plugins']={'eye':{'enabled':False}}; self.assertEqual(self.loaded(d).get_enabled_plugins(),())
    def test_enabled_plugins_snapshot(self):
        old=self.loaded().get_enabled_plugins(); d=valid(); d['plugins']={}; self.loaded(d); self.assertEqual(old,('camera','hand'))

    def test_enabled_mode_unloaded(self):
        with self.assertRaises(RuntimeError): self.config.is_mode_enabled(H)
    def test_enabled_mode_true(self): self.assertIs(self.loaded().is_mode_enabled(H),True)
    def test_enabled_mode_false(self): self.assertIs(self.loaded().is_mode_enabled(E),False)
    def test_enabled_mode_missing(self):
        d=valid(); del d['modes'][H.name]; self.assertIs(self.loaded(d).is_mode_enabled(H),False)
    def test_enabled_mode_string(self):
        self.loaded()
        with self.assertRaises(TypeError): self.config.is_mode_enabled(H.name)
    def test_enabled_mode_none(self):
        self.loaded()
        with self.assertRaises(TypeError): self.config.is_mode_enabled(None)
    def test_required_unloaded(self):
        with self.assertRaises(RuntimeError): self.config.get_required_plugins(H)
    def test_required_order(self): self.assertEqual(self.loaded().get_required_plugins(V),('hand','camera'))
    def test_required_type(self):
        self.loaded()
        with self.assertRaises(TypeError): self.config.get_required_plugins(H.name)
    def test_required_disabled(self):
        self.loaded()
        with self.assertRaises(ValueError): self.config.get_required_plugins(E)
    def test_required_missing(self):
        d=valid(); del d['modes'][H.name]; self.loaded(d)
        with self.assertRaises(ValueError): self.config.get_required_plugins(H)
    def test_required_policy_separation(self):
        d=valid(); d['modes'][H.name]['plugins']=['eye','unknown']; self.assertEqual(self.loaded(d).get_required_plugins(H),('eye','unknown'))
    def test_required_snapshot(self):
        old=self.loaded().get_required_plugins(H); d=valid(); d['modes'][H.name]['plugins']=['hand']; self.loaded(d); self.assertEqual(old,('camera','hand'))
    def test_enabled_modes_unloaded(self):
        with self.assertRaises(RuntimeError): self.config.get_enabled_modes()
    def test_enabled_modes_order(self): self.assertEqual(self.loaded().get_enabled_modes(),(H,V))
    def test_enabled_modes_empty(self):
        d=valid(); d['modes']={}; self.assertEqual(self.loaded(d).get_enabled_modes(),())
    def test_enabled_modes_enum_type(self):
        self.assertTrue(all(isinstance(m,GesturaMode) for m in self.loaded().get_enabled_modes()))


if __name__ == '__main__':
    unittest.main(verbosity=2)
