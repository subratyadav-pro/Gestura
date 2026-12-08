"""Gestura discovery contract tests; run from repository root."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import yaml
from yaml.constructor import ConstructorError
from plugins.plugin_discovery import PluginDiscovery, UniqueKeySafeLoader
from plugins.plugin_metadata import PluginMetadata
from plugins.plugin_registry import PluginRegistry


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name).resolve()
        self.discovery = PluginDiscovery(self.root)

    def data(self, plugin_id='camera', **changes):
        return dict(plugin_id=plugin_id, name='Example', version='1.0.0',
                    api_version=1, entry_point='example.module:Factory', **{}) | changes

    def metadata(self, plugin_id='camera'):
        return PluginMetadata(**self.data(plugin_id))

    def write(self, name='camera.yaml', content=None):
        path = self.root / name
        path.write_text(yaml.safe_dump(self.data()) if content is None else content,
                        encoding='utf-8')
        return path

    def manifest(self, name, plugin_id, **changes):
        return self.write(name, yaml.safe_dump(self.data(plugin_id, **changes)))

    def assert_error(self, exception, fn, *args):
        with self.assertRaises(exception) as caught:
            fn(*args)
        return caught.exception


# Each case is a separate unittest method, including parameterized cases.
def case(name, action):
    def test(self):
        action(self)
    test.__name__ = 'test_' + name
    setattr(DiscoveryTests, test.__name__, test)


def eq(s, a, b):
    s.assertEqual(a, b)


def err(s, exc, fn, *args):
    return s.assert_error(exc, fn, *args)


# Constructor: 8
case('constructor_path', lambda s: eq(s, s.discovery._manifest_directory, s.root))
case('constructor_string', lambda s: eq(s, PluginDiscovery(str(s.root))._manifest_directory, s.root))
case('constructor_empty', lambda s: err(s, ValueError, PluginDiscovery, ''))
case('constructor_whitespace', lambda s: err(s, ValueError, PluginDiscovery, '  '))
case('constructor_integer', lambda s: err(s, TypeError, PluginDiscovery, 1))
case('constructor_none', lambda s: err(s, TypeError, PluginDiscovery, None))
case('constructor_missing', lambda s: err(s, FileNotFoundError, PluginDiscovery, s.root/'missing'))
case('constructor_file', lambda s: err(s, NotADirectoryError, PluginDiscovery, s.write()))

# Find: 10
case('find_empty', lambda s: eq(s, s.discovery.find_manifests(), ()))
for extension in ('yaml', 'yml', 'YAML', 'YML'):
    case('find_extension_'+extension, lambda s, ext=extension: eq(s, (s.write('a.'+ext),), s.discovery.find_manifests()))
case('find_ignore_text', lambda s: (s.write('a.txt'), eq(s, s.discovery.find_manifests(), ())))
case('find_ignore_directory', lambda s: ((s.root/'a.yaml').mkdir(), eq(s, s.discovery.find_manifests(), ())))
case('find_nonrecursive', lambda s: ((s.root/'nested').mkdir(), s.write('nested/a.yaml'), eq(s, s.discovery.find_manifests(), ())))
case('find_sorted', lambda s: (s.write('z.yaml'), s.write('a.yml'), eq(s, tuple(s.root/n for n in ('a.yml','z.yaml')), s.discovery.find_manifests())))
case('find_deleted', lambda s: (s.root.rmdir(), err(s, FileNotFoundError, s.discovery.find_manifests)))

# Read: 14
case('read_valid', lambda s: eq(s, s.discovery.read_manifest(s.write()), s.data()))
case('read_empty_mapping', lambda s: eq(s, s.discovery.read_manifest(s.write(content='{}')), {}))
for name, content in [('empty',''),('null','null'),('list','[camera, hand]'),('scalar','camera'),('malformed','a: [1'),('multi_document','a: 1\n---\nb: 2')]:
    case('read_'+name, lambda s, c=content: err(s, ValueError, s.discovery.read_manifest, s.write(content=c)))
case('read_bad_type', lambda s: err(s, TypeError, s.discovery.read_manifest, 'camera.yaml'))
case('read_missing', lambda s: err(s, FileNotFoundError, s.discovery.read_manifest, s.root/'missing.yaml'))
case('read_directory', lambda s: err(s, IsADirectoryError, s.discovery.read_manifest, s.root))
case('read_extension', lambda s: err(s, ValueError, s.discovery.read_manifest, s.write('a.txt')))
case('read_uppercase', lambda s: eq(s, s.discovery.read_manifest(s.write('a.YAML')), s.data()))
def read_cause(s):
    e = err(s, ValueError, s.discovery.read_manifest, s.write(content='a: ['))
    s.assertIsInstance(e.__cause__, yaml.YAMLError)
    s.assertIn('camera.yaml', str(e))
case('read_yaml_cause', read_cause)

# Loader: 10
case('loader_valid', lambda s: eq(s, yaml.load('a: 1\nb: [2, 3]', Loader=UniqueKeySafeLoader), {'a':1,'b':[2,3]}))
for name, content in [('duplicate_id','plugin_id: camera\nplugin_id: hand'),('duplicate_version','version: 1\nversion: 2'),('duplicate_dependencies','dependencies: []\ndependencies: []'),('duplicate_capabilities','capabilities: []\ncapabilities: []'),('nested_duplicate','outer: {a: 1, a: 2}'),('merge','base: &base {a: 1}\nother: {<<: *base}'),('unhashable','? [a, b]\n: value'),('unsafe_tag','!!python/object:example.Dummy {}')]:
    case('loader_'+name, lambda s, c=content: err(s, ConstructorError, yaml.load, c, UniqueKeySafeLoader))
case('loader_integrated', lambda s: err(s, ValueError, s.discovery.read_manifest, s.write(content='a: 1\na: 2')))

# Validate: 16
case('validate_required', lambda s: eq(s, s.discovery.validate_manifest(s.data()), None))
case('validate_all', lambda s: eq(s, s.discovery.validate_manifest(s.data(description='x', dependencies=[], capabilities=[])), None))
case('validate_non_dict', lambda s: err(s, TypeError, s.discovery.validate_manifest, []))
case('validate_non_string_key', lambda s: err(s, TypeError, s.discovery.validate_manifest, s.data() | {1:'x'}))
for field in ('plugin_id','name','version','api_version','entry_point'):
    case('validate_missing_'+field, lambda s, f=field: err(s, ValueError, s.discovery.validate_manifest, {k:v for k,v in s.data().items() if k!=f}))
case('validate_unknown', lambda s: err(s, ValueError, s.discovery.validate_manifest, s.data(author='x')))
case('validate_empty', lambda s: err(s, ValueError, s.discovery.validate_manifest, {}))
for field, value, name in [('dependencies','camera','string'),('dependencies',None,'null'),('dependencies',(),'tuple'),('capabilities',1,'integer'),('capabilities',None,'null')]:
    case('validate_'+field+'_'+name, lambda s,f=field,v=value: err(s, TypeError, s.discovery.validate_manifest, s.data(**{f:v})))

# Parse: 10
case('parse_type', lambda s: s.assertIsInstance(s.discovery.parse_manifest(s.data()), PluginMetadata))
case('parse_defaults', lambda s: eq(s, (s.discovery.parse_manifest(s.data()).description,s.discovery.parse_manifest(s.data()).dependencies,s.discovery.parse_manifest(s.data()).capabilities), ('',(),())))
case('parse_dependencies', lambda s: eq(s, s.discovery.parse_manifest(s.data(dependencies=['hand'])).dependencies, ('hand',)))
case('parse_capabilities', lambda s: eq(s, s.discovery.parse_manifest(s.data(capabilities=['capture'])).capabilities, ('capture',)))
def parse_no_mutation(s):
    data=s.data(dependencies=['hand'], capabilities=['capture'])
    before=s.data(dependencies=['hand'], capabilities=['capture'])
    s.discovery.parse_manifest(data)
    eq(s,data,before)
case('parse_no_mutation', parse_no_mutation)
case('parse_bad_version', lambda s: err(s, ValueError, s.discovery.parse_manifest, s.data(version='1')))
case('parse_bad_api_type', lambda s: err(s, TypeError, s.discovery.parse_manifest, s.data(api_version=True)))
case('parse_bad_dependency', lambda s: err(s, TypeError, s.discovery.parse_manifest, s.data(dependencies=[123])))
case('parse_duplicate_capability', lambda s: err(s, ValueError, s.discovery.parse_manifest, s.data(capabilities=['x','x'])))
case('parse_self_dependency', lambda s: err(s, ValueError, s.discovery.parse_manifest, s.data(dependencies=['camera'])))

# Discover: 12
case('discover_empty', lambda s: eq(s,s.discovery.discover(),()))
case('discover_one', lambda s: (s.manifest('a.yaml','camera'), eq(s,s.discovery.discover(),(s.metadata(),))))
case('discover_sorted', lambda s: (s.manifest('z.yaml','hand'),s.manifest('a.yaml','camera'),eq(s,tuple(m.plugin_id for m in s.discovery.discover()),('camera','hand'))))
case('discover_duplicate', lambda s: (s.manifest('a.yaml','camera'),s.manifest('b.yaml','camera'),err(s,ValueError,s.discovery.discover)))
case('discover_bad_type', lambda s: (s.manifest('a.yaml','camera',api_version=True),err(s,TypeError,s.discovery.discover)))
case('discover_bad_version', lambda s: (s.manifest('a.yaml','camera',version='bad'),err(s,ValueError,s.discovery.discover)))
case('discover_missing_field', lambda s: (s.write(content='plugin_id: camera'),err(s,ValueError,s.discovery.discover)))
case('discover_unknown_dependency', lambda s: (s.manifest('a.yaml','camera',dependencies=['missing']),eq(s,s.discovery.discover()[0].dependencies,('missing',))))
case('discover_unsupported_api', lambda s: (s.manifest('a.yaml','camera',api_version=999),eq(s,s.discovery.discover()[0].api_version,999)))
def discover_no_import(s):
    s.manifest('a.yaml','camera',entry_point='nonexistent_plugin.module:Factory')
    with patch('importlib.import_module',side_effect=AssertionError('Unexpected dynamic import')):
        eq(s,s.discovery.discover()[0].entry_point,'nonexistent_plugin.module:Factory')
case('discover_no_dynamic_import',discover_no_import)
def discover_context(s):
    s.manifest('bad.yaml','camera',version='bad')
    e=err(s,ValueError,s.discovery.discover)
    s.assertIn('bad.yaml',str(e)); s.assertIsInstance(e.__cause__,ValueError)
case('discover_error_context',discover_context)
def discover_bad_encoding(s):
    (s.root/'bad.yaml').write_bytes(b'\xff\xfe\xff')
    e=err(s,ValueError,s.discovery.discover)
    s.assertIn('bad.yaml',str(e))
case('discover_invalid_utf8',discover_bad_encoding)

# Registration: 10
case('register_empty',lambda s: (r:=PluginRegistry(),s.discovery.register_discovered(r,()),eq(s,r.count(),0)))
case('register_valid',lambda s: (r:=PluginRegistry(),m:=s.metadata(),s.discovery.register_discovered(r,(m,)),eq(s,r.get('camera'),m)))
case('register_order',lambda s: (r:=PluginRegistry(),ms:=(s.metadata('hand'),s.metadata()),s.discovery.register_discovered(r,ms),eq(s,r.get_all(),ms)))
case('register_bad_registry',lambda s: err(s,TypeError,s.discovery.register_discovered,None,()))
case('register_bad_collection',lambda s: err(s,TypeError,s.discovery.register_discovered,PluginRegistry(),[]))
case('register_bad_element',lambda s: (r:=PluginRegistry(),err(s,TypeError,s.discovery.register_discovered,r,(s.metadata(),None)),eq(s,r.count(),0)))
case('register_duplicate',lambda s: (r:=PluginRegistry(),err(s,ValueError,s.discovery.register_discovered,r,(s.metadata(),s.metadata())),eq(s,r.count(),0)))
case('register_conflict',lambda s: (r:=PluginRegistry(),r.register(s.metadata()),err(s,ValueError,s.discovery.register_discovered,r,(s.metadata(),)),eq(s,r.count(),1)))
case('register_late_conflict',lambda s: (r:=PluginRegistry(),m:=s.metadata('hand'),r.register(m),err(s,ValueError,s.discovery.register_discovered,r,(s.metadata(),m)),eq(s,r.get_all(),(m,))))
case('register_existing_preserved',lambda s: (r:=PluginRegistry(),m:=s.metadata('hand'),r.register(m),s.discovery.register_discovered(r,(s.metadata(),)),eq(s,r.get_all(),(m,s.metadata()))))

# Coordinator: 8
case('coordinate_empty',lambda s: (r:=PluginRegistry(),eq(s,s.discovery.discover_and_register(r),()),eq(s,r.count(),0)))
case('coordinate_valid',lambda s: (r:=PluginRegistry(),s.manifest('a.yaml','camera'),s.manifest('b.yaml','hand'),eq(s,s.discovery.discover_and_register(r),r.get_all()),eq(s,r.count(),2)))
case('coordinate_bad_manifest',lambda s: (r:=PluginRegistry(),s.manifest('a.yaml','camera'),s.write('z.yaml','bad: ['),err(s,ValueError,s.discovery.discover_and_register,r),eq(s,r.count(),0)))
case('coordinate_duplicate',lambda s: (r:=PluginRegistry(),s.manifest('a.yaml','camera'),s.manifest('b.yaml','camera'),err(s,ValueError,s.discovery.discover_and_register,r),eq(s,r.count(),0)))
case('coordinate_conflict',lambda s: (r:=PluginRegistry(),m:=s.metadata('hand'),r.register(m),s.manifest('a.yaml','camera'),s.manifest('b.yaml','hand'),err(s,ValueError,s.discovery.discover_and_register,r),eq(s,r.get_all(),(m,))))
case('coordinate_bad_registry',lambda s: err(s,TypeError,s.discovery.discover_and_register,None))
def coordinate_preflight(s):
    with patch.object(s.discovery,'discover') as mocked:
        err(s,TypeError,s.discovery.discover_and_register,None)
        mocked.assert_not_called()
case('coordinate_preflight',coordinate_preflight)
case('coordinate_repeat',lambda s: (r:=PluginRegistry(),s.manifest('a.yaml','camera'),s.discovery.discover_and_register(r),err(s,ValueError,s.discovery.discover_and_register,r),eq(s,r.count(),1)))

if __name__ == '__main__':
    unittest.main(verbosity=2)
