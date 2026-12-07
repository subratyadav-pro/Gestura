"""Unit tests for Gestura's dependency resolver (75 tests)."""
import unittest
from unittest.mock import patch
from plugins.plugin_metadata import PluginMetadata
from plugins.plugin_registry import PluginRegistry
from plugins.dependency_resolver import DependencyResolver


class ResolverTests(unittest.TestCase):
    def setUp(self):
        self.registry = PluginRegistry()
        self.resolver = DependencyResolver(self.registry)

    def add(self, plugin_id, *dependencies):
        metadata = PluginMetadata(plugin_id=plugin_id, name=plugin_id,
                                  version='1.0.0', api_version=1,
                                  entry_point='nonexistent_plugin:Factory',
                                  dependencies=tuple(dependencies))
        self.registry.register(metadata)
        return metadata

    def graph(self, **graph):
        for plugin_id, dependencies in graph.items():
            self.add(plugin_id, *dependencies)

    # Constructor: 6
    def test_constructor_empty_registry(self):
        self.assertEqual(self.resolver.resolve_all(), ())

    def test_constructor_populated_registry(self):
        self.add('a')
        self.assertEqual(DependencyResolver(self.registry).resolve_all(), ('a',))

    def test_constructor_none(self):
        with self.assertRaises(TypeError): DependencyResolver(None)

    def test_constructor_dict(self):
        with self.assertRaises(TypeError): DependencyResolver({})

    def test_constructor_string(self):
        with self.assertRaises(TypeError): DependencyResolver('registry')

    def test_constructor_list(self):
        with self.assertRaises(TypeError): DependencyResolver([])

    # Direct dependencies: 8
    def test_direct_empty(self):
        self.add('a')
        self.assertEqual(self.resolver.get_dependencies('a'), ())

    def test_direct_one(self):
        self.add('a', 'b')
        self.assertEqual(self.resolver.get_dependencies('a'), ('b',))

    def test_direct_multiple_order(self):
        self.add('a', 'c', 'b')
        self.assertEqual(self.resolver.get_dependencies('a'), ('c', 'b'))

    def test_direct_not_transitive(self):
        self.graph(a=('b',), b=('c',), c=())
        self.assertEqual(self.resolver.get_dependencies('a'), ('b',))

    def test_direct_unknown(self):
        with self.assertRaises(KeyError): self.resolver.get_dependencies('missing')

    def test_direct_wrong_type(self):
        with self.assertRaises(TypeError): self.resolver.get_dependencies(1)

    def test_direct_empty_id(self):
        with self.assertRaises(ValueError): self.resolver.get_dependencies('')

    def test_direct_whitespace_id(self):
        with self.assertRaises(ValueError): self.resolver.get_dependencies('  ')

    # Input validation: 9
    def test_input_empty_tuple(self):
        self.assertEqual(self.resolver.resolve(()), ())

    def test_input_list(self):
        with self.assertRaises(TypeError): self.resolver.resolve(['a'])

    def test_input_string(self):
        with self.assertRaises(TypeError): self.resolver.resolve('a')

    def test_input_integer(self):
        with self.assertRaises(TypeError): self.resolver.resolve(1)

    def test_input_none(self):
        with self.assertRaises(TypeError): self.resolver.resolve(None)

    def test_input_bad_element(self):
        with self.assertRaises(TypeError): self.resolver.resolve((123,))

    def test_input_empty_id(self):
        with self.assertRaises(ValueError): self.resolver.resolve(('',))

    def test_input_whitespace(self):
        with self.assertRaises(ValueError): self.resolver.resolve(('  ',))

    def test_input_preflight_before_dfs(self):
        with patch.object(self.resolver, '_visit') as visit:
            with self.assertRaises(TypeError): self.resolver.resolve(('a', None))
            visit.assert_not_called()

    # Direct and transitive resolution: 8
    def test_order_single(self):
        self.add('a')
        self.assertEqual(self.resolver.resolve(('a',)), ('a',))

    def test_order_independent(self):
        self.graph(a=(), b=())
        self.assertEqual(self.resolver.resolve(('b', 'a')), ('b', 'a'))

    def test_order_direct(self):
        self.graph(a=('b',), b=())
        self.assertEqual(self.resolver.resolve(('a',)), ('b', 'a'))

    def test_order_chain(self):
        self.graph(a=('b',), b=('c',), c=('d',), d=())
        self.assertEqual(self.resolver.resolve(('a',)), ('d', 'c', 'b', 'a'))

    def test_order_manifest_dependency_order(self):
        self.graph(a=('c', 'b'), b=(), c=())
        self.assertEqual(self.resolver.resolve(('a',)), ('c', 'b', 'a'))

    def test_order_disconnected(self):
        self.graph(a=('b',), b=(), c=('d',), d=())
        self.assertEqual(self.resolver.resolve(('c', 'a')), ('d', 'c', 'b', 'a'))

    def test_order_only_reachable(self):
        self.graph(a=('b',), b=(), c=())
        self.assertEqual(self.resolver.resolve(('a',)), ('b', 'a'))

    def test_order_long_chain(self):
        for i in range(100):
            self.add(f'p{i}', *([f'p{i+1}'] if i < 99 else []))
        self.assertEqual(self.resolver.resolve(('p0',)), tuple(f'p{i}' for i in reversed(range(100))))

    # Shared dependencies: 7
    def test_shared_diamond(self):
        self.graph(a=('b', 'c'), b=('d',), c=('d',), d=())
        self.assertEqual(self.resolver.resolve(('a',)), ('d', 'b', 'c', 'a'))

    def test_shared_two_roots(self):
        self.graph(a=('c',), b=('c',), c=())
        self.assertEqual(self.resolver.resolve(('a', 'b')), ('c', 'a', 'b'))

    def test_shared_duplicate_roots(self):
        self.add('a')
        self.assertEqual(self.resolver.resolve(('a', 'a')), ('a',))

    def test_shared_root_is_dependency(self):
        self.graph(a=('b',), b=())
        self.assertEqual(self.resolver.resolve(('a', 'b')), ('b', 'a'))

    def test_shared_dependency_requested_first(self):
        self.graph(a=('b',), b=())
        self.assertEqual(self.resolver.resolve(('b', 'a')), ('b', 'a'))

    def test_shared_nested_diamond(self):
        self.graph(a=('b', 'c'), b=('d', 'e'), c=('e', 'f'), d=('g',), e=('g',), f=(), g=())
        self.assertEqual(self.resolver.resolve(('a',)), ('g', 'd', 'e', 'b', 'f', 'c', 'a'))

    def test_shared_each_plugin_expanded_once(self):
        self.graph(a=('b', 'c'), b=('d',), c=('d',), d=())
        with patch.object(self.resolver, 'get_dependencies', wraps=self.resolver.get_dependencies) as get:
            self.resolver.resolve(('a', 'd', 'a'))
            self.assertEqual(get.call_count, 4)

    # Cycles: 7 (self-dependencies are already forbidden by PluginMetadata)
    def test_cycle_two_nodes(self):
        self.graph(a=('b',), b=('a',))
        with self.assertRaises(ValueError): self.resolver.resolve(('a',))

    def test_cycle_three_nodes(self):
        self.graph(a=('b',), b=('c',), c=('a',))
        with self.assertRaises(ValueError): self.resolver.resolve(('a',))

    def test_cycle_message(self):
        self.graph(a=('b',), b=('c',), c=('a',))
        with self.assertRaisesRegex(ValueError, 'a -> b -> c -> a'):
            self.resolver.resolve(('a',))

    def test_cycle_excludes_prefix(self):
        self.graph(root=('a',), a=('b',), b=('a',))
        with self.assertRaises(ValueError) as ctx: self.resolver.resolve(('root',))
        self.assertIn('a -> b -> a', str(ctx.exception))
        self.assertNotIn('root ->', str(ctx.exception))

    def test_cycle_unreachable_ignored(self):
        self.graph(a=(), b=('c',), c=('b',))
        self.assertEqual(self.resolver.resolve(('a',)), ('a',))

    def test_cycle_after_valid_branch(self):
        self.graph(a=('b', 'c'), b=(), c=('d',), d=('c',))
        with self.assertRaises(ValueError): self.resolver.resolve(('a',))

    def test_cycle_second_root(self):
        self.graph(a=(), b=('c',), c=('b',))
        with self.assertRaises(ValueError): self.resolver.resolve(('a', 'b'))

    # Missing dependencies: 6
    def test_missing_root(self):
        with self.assertRaises(KeyError): self.resolver.resolve(('unknown',))

    def test_missing_direct(self):
        self.add('a', 'b')
        with self.assertRaises(KeyError): self.resolver.resolve(('a',))

    def test_missing_transitive(self):
        self.graph(a=('b',), b=('c',))
        with self.assertRaises(KeyError): self.resolver.resolve(('a',))

    def test_missing_path_message(self):
        self.graph(a=('b',), b=('c',))
        with self.assertRaisesRegex(KeyError, 'a -> b -> c'):
            self.resolver.resolve(('a',))

    def test_missing_unreachable_ignored(self):
        self.graph(a=(), b=('missing',))
        self.assertEqual(self.resolver.resolve(('a',)), ('a',))

    def test_missing_case_sensitive(self):
        self.add('camera')
        with self.assertRaises(KeyError): self.resolver.resolve(('Camera',))

    # Resolve all: 6
    def test_all_empty(self):
        self.assertEqual(self.resolver.resolve_all(), ())

    def test_all_independent_registration_order(self):
        self.graph(c=(), a=(), b=())
        self.assertEqual(self.resolver.resolve_all(), ('c', 'a', 'b'))

    def test_all_dependencies(self):
        self.graph(a=('b',), b=('c',), c=())
        self.assertEqual(self.resolver.resolve_all(), ('c', 'b', 'a'))

    def test_all_disconnected(self):
        self.graph(a=('b',), b=(), c=('d',), d=())
        self.assertEqual(self.resolver.resolve_all(), ('b', 'a', 'd', 'c'))

    def test_all_missing(self):
        self.add('a', 'missing')
        with self.assertRaises(KeyError): self.resolver.resolve_all()

    def test_all_cycle(self):
        self.graph(a=('b',), b=('a',))
        with self.assertRaises(ValueError): self.resolver.resolve_all()

    # Validation: 5
    def test_validate_empty(self):
        self.assertIsNone(self.resolver.validate_dependencies())

    def test_validate_valid(self):
        self.graph(a=('b',), b=())
        self.assertIsNone(self.resolver.validate_dependencies())

    def test_validate_missing(self):
        self.graph(a=(), b=('missing',))
        with self.assertRaises(KeyError): self.resolver.validate_dependencies()

    def test_validate_cycle(self):
        self.graph(a=(), b=('c',), c=('b',))
        with self.assertRaises(ValueError): self.resolver.validate_dependencies()

    def test_validate_delegates(self):
        with patch.object(self.resolver, 'resolve_all', return_value=('a',)) as resolve_all:
            self.assertIsNone(self.resolver.validate_dependencies())
            resolve_all.assert_called_once_with()

    # Cleanup: 6
    def test_cleanup_empty(self):
        self.assertEqual(self.resolver.get_cleanup_order(()), ())

    def test_cleanup_chain(self):
        self.graph(a=('b',), b=('c',), c=())
        self.assertEqual(self.resolver.get_cleanup_order(('a',)), ('a', 'b', 'c'))

    def test_cleanup_diamond(self):
        self.graph(a=('b', 'c'), b=('d',), c=('d',), d=())
        self.assertEqual(self.resolver.get_cleanup_order(('a',)), ('a', 'c', 'b', 'd'))

    def test_cleanup_bad_input(self):
        with self.assertRaises(TypeError): self.resolver.get_cleanup_order(['a'])

    def test_cleanup_missing(self):
        with self.assertRaises(KeyError): self.resolver.get_cleanup_order(('missing',))

    def test_cleanup_cycle(self):
        self.graph(a=('b',), b=('a',))
        with self.assertRaises(ValueError): self.resolver.get_cleanup_order(('a',))

    # State isolation and preservation: 7
    def test_state_repeat(self):
        self.graph(a=('b',), b=())
        self.assertEqual(self.resolver.resolve(('a',)), self.resolver.resolve(('a',)))

    def test_state_different_requests(self):
        self.graph(a=('b',), b=(), c=())
        self.resolver.resolve(('a',))
        self.assertEqual(self.resolver.resolve(('c',)), ('c',))

    def test_state_recover_after_missing(self):
        self.add('a', 'b')
        with self.assertRaises(KeyError): self.resolver.resolve(('a',))
        self.add('b')
        self.assertEqual(self.resolver.resolve(('a',)), ('b', 'a'))

    def test_state_recover_after_cycle(self):
        self.graph(a=('b',), b=('a',), c=())
        with self.assertRaises(ValueError): self.resolver.resolve(('a',))
        self.assertEqual(self.resolver.resolve(('c',)), ('c',))

    def test_state_registry_unchanged_success(self):
        self.graph(a=('b',), b=())
        before = self.registry.get_all()
        self.resolver.resolve_all()
        self.resolver.get_cleanup_order(('a',))
        self.assertEqual(self.registry.get_all(), before)

    def test_state_registry_unchanged_failure(self):
        self.graph(a=('b',), b=(), c=('missing',))
        before = self.registry.get_all()
        with self.assertRaises(KeyError): self.resolver.resolve_all()
        self.assertEqual(self.registry.get_all(), before)

    def test_state_registry_removal_visible(self):
        self.graph(a=('b',), b=())
        self.resolver.resolve(('a',))
        self.registry.unregister('b')
        with self.assertRaises(KeyError): self.resolver.resolve(('a',))


if __name__ == '__main__':
    unittest.main(verbosity=2)
