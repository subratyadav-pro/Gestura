"""PluginManager contract tests; no hardware or heavy plugin imports needed."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
import yaml
from core.base_module import BaseModule
from plugins.plugin_metadata import PluginMetadata
from plugins.plugin_registry import PluginRegistry
from plugins.plugin_discovery import PluginDiscovery
from plugins.dependency_resolver import DependencyResolver
from plugins.plugin_loader import PluginLoader
from plugins.plugin_manager import PluginManager


class DummyModule(BaseModule):
    def initialize(self):
        return True

    def cleanup(self):
        return True


class ManagerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.directory = Path(temp.name)
        self.registry = PluginRegistry()
        self.discovery = PluginDiscovery(self.directory)
        self.resolver = DependencyResolver(self.registry)
        self.loader = PluginLoader()
        self.manager = PluginManager(self.registry, self.discovery, self.resolver, self.loader)

    def metadata(self, name='a', deps=(), api=1, caps=(), entry=None):
        return PluginMetadata(plugin_id=name, name=name, version='1.0.0',
                              api_version=api, entry_point=entry or f'{__name__}:DummyModule',
                              dependencies=deps, capabilities=caps)

    def add(self, *args, **kwargs):
        metadata = self.metadata(*args, **kwargs)
        self.registry.register(metadata)
        return metadata

    def write(self, filename, name='a', deps=(), api=1):
        data = dict(plugin_id=name, name=name, version='1.0.0', api_version=api,
                    entry_point=f'{__name__}:DummyModule', dependencies=list(deps))
        (self.directory / filename).write_text(yaml.safe_dump(data), encoding='utf-8')

    def construct(self, **overrides):
        args = dict(registry=self.registry, discovery=self.discovery, resolver=self.resolver, loader=self.loader)
        args.update(overrides)
        return PluginManager(**args)

    def diamond(self):
        self.add('a', ('b', 'c'))
        self.add('b', ('d',))
        self.add('c', ('d',))
        self.add('d')

    # Constructor (10)
    def test_constructor_valid(self): self.assertIsInstance(self.manager, PluginManager)
    def test_constructor_registry_none(self):
        with self.assertRaises(TypeError): self.construct(registry=None)
    def test_constructor_discovery_none(self):
        with self.assertRaises(TypeError): self.construct(discovery=None)
    def test_constructor_resolver_none(self):
        with self.assertRaises(TypeError): self.construct(resolver=None)
    def test_constructor_loader_none(self):
        with self.assertRaises(TypeError): self.construct(loader=None)
    def test_constructor_registry_class(self):
        with self.assertRaises(TypeError): self.construct(registry=PluginRegistry)
    def test_constructor_discovery_class(self):
        with self.assertRaises(TypeError): self.construct(discovery=PluginDiscovery)
    def test_constructor_mismatched_registry(self):
        with self.assertRaises(ValueError): self.construct(resolver=DependencyResolver(PluginRegistry()))
    def test_constructor_no_discovery(self):
        with patch.object(self.discovery, 'discover_and_register') as discover:
            self.construct(); discover.assert_not_called()
    def test_constructor_no_import(self):
        with patch.object(self.loader, 'load_factory') as load:
            self.construct(); load.assert_not_called()

    # Discovery (8)
    def test_discovery_empty(self): self.assertEqual(self.manager.discover_plugins(), ())
    def test_discovery_one(self):
        self.write('a.yaml'); self.assertEqual(self.manager.discover_plugins(), self.registry.get_all()); self.assertEqual(self.registry.count(), 1)
    def test_discovery_sorted(self):
        self.write('z.yaml', 'z'); self.write('a.yml'); self.assertEqual(tuple(m.plugin_id for m in self.manager.discover_plugins()), ('a','z'))
    def test_discovery_invalid(self):
        self.write('a.yaml'); (self.directory/'z.yaml').write_text('name: incomplete', encoding='utf-8')
        with self.assertRaises(ValueError): self.manager.discover_plugins()
        self.assertEqual(self.registry.count(), 0)
    def test_discovery_duplicate(self):
        self.write('a.yaml'); self.write('b.yaml')
        with self.assertRaises(ValueError): self.manager.discover_plugins()
        self.assertEqual(self.registry.count(), 0)
    def test_discovery_existing_conflict(self):
        old=self.add('z'); self.write('a.yaml'); self.write('z.yaml','z')
        with self.assertRaises(ValueError): self.manager.discover_plugins()
        self.assertEqual(self.registry.get_all(), (old,))
    def test_discovery_repeat(self):
        self.write('a.yaml'); first=self.manager.discover_plugins()
        with self.assertRaises(ValueError): self.manager.discover_plugins()
        self.assertEqual(self.registry.get_all(), first)
    def test_discovery_no_factory(self):
        self.write('a.yaml',api=99)
        with patch.object(self.loader,'load_factory') as load:
            self.assertEqual(len(self.manager.discover_plugins()),1); load.assert_not_called()

    # Retrieval (6)
    def test_get_existing(self):
        metadata = self.add()
        self.assertIs(self.manager.get_plugin('a'), metadata)
    def test_get_missing(self):
        with self.assertRaises(KeyError): self.manager.get_plugin('a')
    def test_get_empty(self):
        with self.assertRaises(KeyError): self.manager.get_plugin('')
    def test_get_wrong_type(self):
        with self.assertRaises(TypeError): self.manager.get_plugin(5)
    def test_get_case(self):
        self.add()
        with self.assertRaises(KeyError): self.manager.get_plugin('A')
    def test_get_incompatible(self):
        metadata = self.add(api=99)
        self.assertIs(self.manager.get_plugin('a'), metadata)

    # All (5)
    def test_get_all_empty(self): self.assertEqual(self.manager.get_all_plugins(),())
    def test_get_all_one(self):
        metadata = self.add()
        self.assertEqual(self.manager.get_all_plugins(), (metadata,))
    def test_get_all_order(self):
        z=self.add('z'); a=self.add(); self.assertEqual(self.manager.get_all_plugins(),(z,a))
    def test_get_all_snapshot(self):
        a=self.add(); snapshot=self.manager.get_all_plugins(); self.add('b'); self.assertEqual(snapshot,(a,))
    def test_get_all_removal(self):
        self.add(); self.registry.unregister('a'); self.assertEqual(self.manager.get_all_plugins(),())

    # Availability (5)
    def test_has_registered(self): self.add(); self.assertIs(self.manager.has_plugin('a'),True)
    def test_has_unknown(self): self.assertIs(self.manager.has_plugin('a'),False)
    def test_has_empty(self): self.assertIs(self.manager.has_plugin(''),False)
    def test_has_wrong_type(self):
        with self.assertRaises(TypeError): self.manager.has_plugin(None)
    def test_has_incompatible(self): self.add(api=99); self.assertTrue(self.manager.has_plugin('a'))

    # Capability (7)
    def test_capability_single(self):
        metadata = self.add(caps=('x',))
        self.assertEqual(
        self.manager.find_by_capability('x'),
        (metadata,)
    )
    def test_capability_multiple(self):
        a=self.add(caps=('x',)); b=self.add('b',caps=('x','y')); self.assertEqual(self.manager.find_by_capability('x'),(a,b))
    def test_capability_unknown(self): self.add(); self.assertEqual(self.manager.find_by_capability('x'),())
    def test_capability_case(self): self.add(caps=('x',)); self.assertEqual(self.manager.find_by_capability('X'),())
    def test_capability_empty(self):
        with self.assertRaises(ValueError): self.manager.find_by_capability('')
    def test_capability_wrong_type(self):
        with self.assertRaises(TypeError): self.manager.find_by_capability(3)
    def test_capability_exact(self): self.add(caps=('hand_detection',)); self.assertEqual(self.manager.find_by_capability('hand'),())

    # Resolution (8)
    def test_resolve_empty(self): self.assertEqual(self.manager.resolve_plugins(()),())
    def test_resolve_single(self): self.add(); self.assertEqual(self.manager.resolve_plugins(('a',)),('a',))
    def test_resolve_chain(self):
        self.add('a',('b',)); self.add('b',('c',)); self.add('c'); self.assertEqual(self.manager.resolve_plugins(('a',)),('c','b','a'))
    def test_resolve_diamond(self): self.diamond(); self.assertEqual(self.manager.resolve_plugins(('a',)),('d','b','c','a'))
    def test_resolve_duplicate(self): self.add(); self.assertEqual(self.manager.resolve_plugins(('a','a')),('a',))
    def test_resolve_missing(self):
        self.add('a',('b',))
        with self.assertRaises(KeyError): self.manager.resolve_plugins(('a',))
    def test_resolve_cycle(self):
        self.add('a',('b',)); self.add('b',('a',))
        with self.assertRaises(ValueError): self.manager.resolve_plugins(('a',))
    def test_resolve_wrong_type(self):
        with self.assertRaises(TypeError): self.manager.resolve_plugins(['a'])

    # Compatibility (10)
    def test_validate_empty(self): self.assertIsNone(self.manager.validate_plugins(()))
    def test_validate_valid(self): self.add(); self.assertIsNone(self.manager.validate_plugins(('a',)))
    def test_validate_incompatible(self):
        self.add(api=99)
        with self.assertRaises(ValueError): self.manager.validate_plugins(('a',))
    def test_validate_transitive(self):
        self.add('a',('b',)); self.add('b',('c',)); self.add('c',api=99)
        with self.assertRaises(ValueError): self.manager.validate_plugins(('a',))
    def test_validate_missing(self):
        with self.assertRaises(KeyError): self.manager.validate_plugins(('a',))
    def test_validate_cycle(self):
        self.add('a',('b',)); self.add('b',('a',))
        with self.assertRaises(ValueError): self.manager.validate_plugins(('a',))
    def test_validate_wrong_type(self):
        with self.assertRaises(TypeError): self.manager.validate_plugins('a')
    def test_validate_unreachable(self): self.add(); self.add('b',api=99); self.assertIsNone(self.manager.validate_plugins(('a',)))
    def test_validate_no_import(self):
        self.add(entry='nonexistent_gestura_package:Factory')
        with patch.object(self.loader,'import_module') as imp:
            self.manager.validate_plugins(('a',)); imp.assert_not_called()
    def test_validate_order(self):
        self.diamond()
        with patch.object(self.loader,'validate_compatibility',wraps=self.loader.validate_compatibility) as validate:
            self.manager.validate_plugins(('a',)); self.assertEqual([c.args[0].plugin_id for c in validate.call_args_list],['d','b','c','a'])

    # Individual factory (8)
    def test_factory_class(self): self.add(); self.assertIs(self.manager.load_plugin_factory('a'),DummyModule)
    def test_factory_missing(self):
        with self.assertRaises(KeyError): self.manager.load_plugin_factory('a')
    def test_factory_incompatible(self):
        self.add(api=99)
        with patch.object(self.loader,'import_module') as imp:
            with self.assertRaises(ValueError): self.manager.load_plugin_factory('a')
            imp.assert_not_called()
    def test_factory_missing_module(self):
        self.add(entry='nonexistent_gestura_package:Factory')
        with self.assertRaises(ImportError): self.manager.load_plugin_factory('a')
    def test_factory_missing_attribute(self):
        self.add(entry=f'{__name__}:NonexistentFactory')
        with self.assertRaises(AttributeError): self.manager.load_plugin_factory('a')
    def test_factory_noncallable(self):
        self.add(entry='math:pi')
        with self.assertRaises(TypeError): self.manager.load_plugin_factory('a')
    def test_factory_not_executed(self):
        self.add(); factory=Mock()
        with patch.object(self.loader,'load_factory',return_value=factory): self.assertIs(self.manager.load_plugin_factory('a'),factory)
        factory.assert_not_called()
    def test_factory_individual_only(self):
        self.add('a',('missing',)); self.assertIs(self.manager.load_plugin_factory('a'),DummyModule)

    # Preparation (15)
    def test_prepare_empty(self): self.assertEqual(self.manager.prepare_plugins(()),{})
    def test_prepare_single(self): self.add(); self.assertEqual(self.manager.prepare_plugins(('a',)),{'a':DummyModule})
    def test_prepare_diamond(self): self.diamond(); self.assertEqual(tuple(self.manager.prepare_plugins(('a',))),('d','b','c','a'))
    def test_prepare_duplicate(self): self.add(); self.assertEqual(tuple(self.manager.prepare_plugins(('a','a'))),('a',))
    def test_prepare_root_order(self): self.add(); self.add('b'); self.assertEqual(tuple(self.manager.prepare_plugins(('b','a'))),('b','a'))
    def test_prepare_late_incompatible_no_import(self):
        self.add(); self.add('b',api=99)
        with patch.object(self.loader,'import_module') as imp:
            with self.assertRaises(ValueError): self.manager.prepare_plugins(('a','b'))
            imp.assert_not_called()
    def test_prepare_transitive_incompatible_no_import(self):
        self.add(); self.add('b',('c',)); self.add('c',api=99)
        with patch.object(self.loader,'import_module') as imp:
            with self.assertRaises(ValueError): self.manager.prepare_plugins(('a','b'))
            imp.assert_not_called()
    def test_prepare_missing_no_import(self):
        self.add(); self.add('b',('c',))
        with patch.object(self.loader,'import_module') as imp:
            with self.assertRaises(KeyError): self.manager.prepare_plugins(('a','b'))
            imp.assert_not_called()
    def test_prepare_cycle_no_import(self):
        self.add(); self.add('b',('c',)); self.add('c',('b',))
        with patch.object(self.loader,'import_module') as imp:
            with self.assertRaises(ValueError): self.manager.prepare_plugins(('a','b'))
            imp.assert_not_called()
    def test_prepare_invalid_input(self):
        with self.assertRaises(TypeError): self.manager.prepare_plugins(['a'])
    def test_prepare_import_failure(self):
        self.add(entry='nonexistent_gestura_package:Factory')
        with self.assertRaises(ImportError): self.manager.prepare_plugins(('a',))
    def test_prepare_attribute_failure(self):
        self.add(entry=f'{__name__}:NonexistentFactory')
        with self.assertRaises(AttributeError): self.manager.prepare_plugins(('a',))
    def test_prepare_noncallable(self):
        self.add(entry='math:pi')
        with self.assertRaises(TypeError): self.manager.prepare_plugins(('a',))
    def test_prepare_never_executes_factory(self):
        self.add(); factory=Mock()
        with patch.object(self.loader,'load_factory',return_value=factory): self.assertIs(self.manager.prepare_plugins(('a',))['a'],factory)
        factory.assert_not_called()
    def test_prepare_all_validation_before_first_load(self):
        self.diamond(); events=[]
        def validate(m): events.append(('validate',m.plugin_id))
        def load(m): events.append(('load',m.plugin_id)); return DummyModule
        with patch.object(self.loader,'validate_compatibility',side_effect=validate), patch.object(self.loader,'load_factory',side_effect=load):
            self.manager.prepare_plugins(('a',))
        self.assertEqual(events,[('validate',p) for p in ('d','b','c','a')]+[('load',p) for p in ('d','b','c','a')])

    # Cleanup (6)
    def test_cleanup_empty(self): self.assertEqual(self.manager.get_cleanup_order(()),())
    def test_cleanup_diamond(self): self.diamond(); self.assertEqual(self.manager.get_cleanup_order(('a',)),('a','c','b','d'))
    def test_cleanup_missing(self):
        with self.assertRaises(KeyError): self.manager.get_cleanup_order(('a',))
    def test_cleanup_cycle(self):
        self.add('a',('b',)); self.add('b',('a',))
        with self.assertRaises(ValueError): self.manager.get_cleanup_order(('a',))
    def test_cleanup_bad_input(self):
        with self.assertRaises(TypeError): self.manager.get_cleanup_order('a')
    def test_cleanup_no_import(self):
        self.add(api=99)
        with patch.object(self.loader,'import_module') as imp:
            self.assertEqual(self.manager.get_cleanup_order(('a',)),('a',)); imp.assert_not_called()

    # State (7)
    def test_state_registry_preserved_success(self):
        self.diamond(); before=self.registry.get_all(); self.manager.prepare_plugins(('a',)); self.assertEqual(self.registry.get_all(),before)
    def test_state_registry_preserved_failure(self):
        self.add(); self.add('b',api=99); before=self.registry.get_all()
        with self.assertRaises(ValueError): self.manager.prepare_plugins(('a','b'))
        self.assertEqual(self.registry.get_all(),before)
    def test_state_fresh_dict(self):
        self.add(); first=self.manager.prepare_plugins(('a',)); second=self.manager.prepare_plugins(('a',)); self.assertIsNot(first,second); first.clear(); self.assertEqual(second,{'a':DummyModule})
    def test_state_recover_after_failure(self):
        self.add(); self.add('b',api=99)
        with self.assertRaises(ValueError): self.manager.prepare_plugins(('a','b'))
        self.assertEqual(self.manager.prepare_plugins(('a',)),{'a':DummyModule})
    def test_state_new_registration_visible(self): self.assertFalse(self.manager.has_plugin('a')); self.add(); self.assertTrue(self.manager.has_plugin('a'))
    def test_state_removal_visible(self): self.add(); self.registry.unregister('a'); self.assertFalse(self.manager.has_plugin('a'))
    def test_state_separate_managers(self):
        self.add(); other=PluginRegistry(); manager=self.construct(registry=other,resolver=DependencyResolver(other)); self.assertFalse(manager.has_plugin('a')); self.assertTrue(self.manager.has_plugin('a'))


if __name__ == '__main__':
    unittest.main()
