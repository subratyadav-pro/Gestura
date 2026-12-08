"""Hardware-free tests for the configuration-driven Gestura ModuleLoader.
Run: python -m unittest discover -s tests -p 'test_module_loader_v2.py' -v
"""
import unittest
from unittest.mock import Mock, patch
from app.module_loader import ModuleLoader
from core.base_module import BaseModule


def module(init=True, cleanup=None):
    obj = Mock(spec=BaseModule)
    obj.initialize.return_value = init
    obj.cleanup.return_value = cleanup
    return obj


def factory(obj=None):
    return Mock(return_value=module() if obj is None else obj)


class ModuleLoaderTests(unittest.TestCase):
    def setUp(self):
        self.loader = ModuleLoader()
        p = patch('builtins.print')
        p.start()
        self.addCleanup(p.stop)

    def plan(self):
        return {'a': factory(), 'b': factory()}, {'a': (), 'b': ('a',)}

    def assert_empty(self):
        self.assertEqual(self.loader.get_loaded_modules(), {})
        self.assertFalse(self.loader.has_loaded_modules())
        self.assertEqual(self.loader._dependencies, {})
        self.assertEqual(self.loader._initialized_modules, set())

    def graph(self):
        ids = ('a', 'b', 'c', 'd', 'other')
        objs = {k: module() for k in ids}
        fs = {k: factory(v) for k, v in objs.items()}
        ds = {'a': (), 'b': ('a',), 'c': ('a',), 'd': ('b', 'c'), 'other': ()}
        return objs, fs, ds

    def test_initial_state(self):
        self.assert_empty()

    def test_empty_cleanup(self):
        self.assertIs(self.loader.unload_modules(), True)
        self.assert_empty()

    def test_independent_loaders(self):
        f, d = self.plan()
        self.loader.load_modules(f, d)
        self.assertFalse(ModuleLoader().has_loaded_modules())

    def test_validate_no_factory_execution(self):
        f, d = self.plan()
        self.assertIsNone(self.loader.validate_loading_plan(f, d))
        for fn in f.values(): fn.assert_not_called()
        self.assert_empty()

    def test_dependency_map_order_irrelevant(self):
        f, d = self.plan()
        self.loader.validate_loading_plan(f, dict(reversed(list(d.items()))))

    def test_diamond_valid(self):
        _, f, d = self.graph()
        self.loader.validate_loading_plan(f, d)
        self.assert_empty()

    def test_successful_load(self):
        f, d = self.plan()
        result = self.loader.load_modules(f, d)
        self.assertEqual(tuple(result), ('a', 'b'))
        self.assertEqual(self.loader._initialized_modules, {'a', 'b'})
        for k in f:
            f[k].assert_called_once_with()
            result[k].initialize.assert_called_once_with()
            result[k].cleanup.assert_not_called()
            self.assertIs(result[k], f[k].return_value)

    def test_create_then_initialize_order(self):
        events = []
        objs = {k: module() for k in ('a', 'b')}
        def make(k):
            def run():
                events.append(('create', k))
                return objs[k]
            return run
        def init(k):
            def run():
                events.append(('init', k))
                return True
            return run
        for k in objs: objs[k].initialize.side_effect = init(k)
        self.loader.load_modules({k: make(k) for k in objs}, {'a': (), 'b': ('a',)})
        self.assertEqual(events, [('create','a'), ('create','b'), ('init','a'), ('init','b')])

    def test_snapshot_results(self):
        f, d = self.plan()
        result = self.loader.load_modules(f, d)
        result.clear()
        snapshot = self.loader.get_loaded_modules()
        snapshot.clear()
        self.assertEqual(tuple(self.loader.get_loaded_modules()), ('a', 'b'))

    def test_dependency_snapshot(self):
        f, d = self.plan()
        self.loader.load_modules(f, d)
        d.clear(); f.clear()
        self.assertEqual(self.loader._dependencies, {'a': (), 'b': ('a',)})
        self.assertIs(self.loader.unload_modules(), True)
        self.assert_empty()

    def test_reject_second_load(self):
        f, d = self.plan()
        self.loader.load_modules(f, d)
        new, deps = self.plan()
        self.assertIsNone(self.loader.load_modules(new, deps))
        for fn in new.values(): fn.assert_not_called()
        self.assertIs(self.loader.get_loaded_module('a'), f['a'].return_value)

    def test_factory_raises_first(self):
        f, d = self.plan(); f['a'].side_effect = RuntimeError('factory')
        self.assertIsNone(self.loader.load_modules(f, d))
        f['b'].assert_not_called()
        self.assert_empty()

    def test_factory_raises_second(self):
        f, d = self.plan(); f['b'].side_effect = RuntimeError('factory')
        self.assertIsNone(self.loader.load_modules(f, d))
        f['a'].return_value.initialize.assert_not_called()
        f['a'].return_value.cleanup.assert_called_once_with()
        self.assert_empty()

    def test_factory_wrong_type(self):
        f, d = self.plan(); f['b'].return_value = object()
        self.assertIsNone(self.loader.load_modules(f, d))
        f['a'].return_value.cleanup.assert_called_once_with()
        self.assert_empty()

    def test_duplicate_instance(self):
        f, d = self.plan(); f['b'].return_value = f['a'].return_value
        self.assertIsNone(self.loader.load_modules(f, d))
        f['a'].return_value.cleanup.assert_called_once_with()
        f['a'].return_value.initialize.assert_not_called()
        self.assert_empty()

    def test_initialize_exception(self):
        f, d = self.plan(); f['a'].return_value.initialize.side_effect = RuntimeError('init')
        self.assertIsNone(self.loader.load_modules(f, d))
        f['b'].return_value.initialize.assert_not_called()
        for fn in f.values(): fn.return_value.cleanup.assert_called_once_with()
        self.assert_empty()

    def test_initialize_late_failure(self):
        f, d = self.plan(); f['b'].return_value.initialize.return_value = False
        self.assertIsNone(self.loader.load_modules(f, d))
        for fn in f.values():
            fn.return_value.initialize.assert_called_once_with()
            fn.return_value.cleanup.assert_called_once_with()
        self.assert_empty()

    def test_cleanup_reverse_order(self):
        objs, f, d = self.graph(); events = []
        for k, obj in objs.items():
            obj.cleanup.side_effect = lambda k=k: events.append(k)
        self.loader.load_modules(f, d)
        self.assertIs(self.loader.unload_modules(), True)
        self.assertEqual(events, list(reversed(list(f))))
        self.assert_empty()

    def test_cleanup_true_and_none(self):
        f, d = self.plan(); f['a'].return_value.cleanup.return_value = True
        self.loader.load_modules(f, d)
        self.assertIs(self.loader.unload_modules(), True)
        self.assert_empty()

    def test_protection_diamond(self):
        objs, f, d = self.graph(); self.loader.load_modules(f, d)
        self.assertEqual(self.loader._get_protected_dependencies('d'), {'a','b','c'})
        self.assertEqual(self.loader._get_protected_dependencies('a'), set())
        self.assertEqual(self.loader._dependencies, d)

    def test_failed_cleanup_protects_transitive(self):
        objs, f, d = self.graph(); self.loader.load_modules(f, d)
        objs['d'].cleanup.return_value = False
        self.assertIs(self.loader.unload_modules(), False)
        self.assertEqual(tuple(self.loader.get_loaded_modules()), ('a','b','c','d'))
        self.assertEqual(self.loader._initialized_modules, {'a','b','c'})
        self.assertEqual(self.loader._dependencies, d)
        for k in ('a','b','c'): objs[k].cleanup.assert_not_called()
        objs['other'].cleanup.assert_called_once_with()
        objs['d'].cleanup.assert_called_once_with()

    def test_cleanup_exception_protects_dependencies(self):
        f, d = self.plan(); self.loader.load_modules(f, d)
        f['b'].return_value.cleanup.side_effect = RuntimeError('cleanup')
        self.assertIs(self.loader.unload_modules(), False)
        f['a'].return_value.cleanup.assert_not_called()
        self.assertEqual(tuple(self.loader.get_loaded_modules()), ('a','b'))

    def test_retry_cleanup(self):
        objs, f, d = self.graph(); self.loader.load_modules(f, d)
        objs['d'].cleanup.side_effect = [False, True]
        self.assertIs(self.loader.unload_modules(), False)
        self.assertIs(self.loader.unload_modules(), True)
        self.assert_empty()
        self.assertEqual(objs['d'].cleanup.call_count, 2)
        for k in ('a','b','c','other'): objs[k].cleanup.assert_called_once_with()

    def test_multiple_cleanup_failures(self):
        objs, f, d = self.graph(); self.loader.load_modules(f, d)
        objs['b'].cleanup.return_value = False
        objs['c'].cleanup.return_value = False
        self.assertIs(self.loader.unload_modules(), False)
        self.assertEqual(set(self.loader.get_loaded_modules()), {'a','b','c'})
        objs['a'].cleanup.assert_not_called()
        objs['d'].cleanup.assert_called_once_with()

    def test_leaf_cleanup_failure(self):
        f, d = self.plan(); self.loader.load_modules(f, d)
        f['a'].return_value.cleanup.return_value = False
        self.assertIs(self.loader.unload_modules(), False)
        self.assertEqual(tuple(self.loader.get_loaded_modules()), ('a',))
        self.assertEqual(self.loader._initialized_modules, set())

    def test_rollback_failure_protects_dependencies(self):
        f, d = self.plan(); b = f['b'].return_value
        b.initialize.return_value = False; b.cleanup.return_value = False
        self.assertIsNone(self.loader.load_modules(f, d))
        self.assertEqual(set(self.loader.get_loaded_modules()), {'a','b'})
        f['a'].return_value.cleanup.assert_not_called()
        new, deps = self.plan()
        self.assertIsNone(self.loader.load_modules(new, deps))
        for fn in new.values(): fn.assert_not_called()
        b.cleanup.return_value = None
        self.assertIs(self.loader.unload_modules(), True)
        self.assert_empty()

    def test_factory_failure_and_failed_rollback(self):
        f, d = self.plan(); f['b'].side_effect = RuntimeError('factory')
        f['a'].return_value.cleanup.return_value = False
        self.assertIsNone(self.loader.load_modules(f, d))
        self.assertEqual(tuple(self.loader.get_loaded_modules()), ('a',))
        self.assertEqual(self.loader._initialized_modules, set())
        f['a'].return_value.cleanup.return_value = None
        self.assertIs(self.loader.unload_modules(), True)
        self.assert_empty()

    def test_reload_after_cleanup(self):
        f, d = self.plan(); self.loader.load_modules(f, d)
        self.loader.unload_modules()
        new, deps = self.plan()
        self.assertIsNotNone(self.loader.load_modules(new, deps))
        self.assertIs(self.loader.get_loaded_module('a'), new['a'].return_value)

    def test_get_loaded_module(self):
        f, d = self.plan(); self.loader.load_modules(f, d)
        self.assertIs(self.loader.get_loaded_module('a'), f['a'].return_value)
        with self.assertRaises(KeyError): self.loader.get_loaded_module('missing')

    def test_is_loaded_and_has_loaded(self):
        self.assertFalse(self.loader.is_module_loaded('a'))
        f, d = self.plan(); self.loader.load_modules(f, d)
        self.assertTrue(self.loader.is_module_loaded('a'))
        self.assertFalse(self.loader.is_module_loaded('missing'))
        self.assertTrue(self.loader.has_loaded_modules())
        self.loader.unload_modules()
        self.assertFalse(self.loader.is_module_loaded('a'))
        self.assertFalse(self.loader.has_loaded_modules())

    def test_retained_is_not_initialized(self):
        f, d = self.plan(); self.loader.load_modules(f, d)
        f['b'].return_value.cleanup.return_value = False
        self.loader.unload_modules()
        self.assertTrue(self.loader.is_module_loaded('b'))
        self.assertNotIn('b', self.loader._initialized_modules)


# Each invalid plan is tested against both the raising validator and the public
# load API (which returns None and must not execute factories or change state).
def invalid_cases():
    fn = factory
    return {
        'factories_none': (None, {}, TypeError),
        'factories_list': ([], {}, TypeError),
        'dependencies_none': ({'a': fn()}, None, TypeError),
        'dependencies_list': ({'a': fn()}, [], TypeError),
        'empty': ({}, {}, ValueError),
        'factory_key_int': ({1: fn()}, {1: ()}, TypeError),
        'factory_key_empty': ({'': fn()}, {'': ()}, ValueError),
        'factory_key_whitespace': ({' ': fn()}, {' ': ()}, ValueError),
        'not_callable': ({'a': 1}, {'a': ()}, TypeError),
        'dependency_key_int': ({'a': fn()}, {1: ()}, TypeError),
        'dependency_key_empty': ({'a': fn()}, {'': ()}, ValueError),
        'dependency_key_whitespace': ({'a': fn()}, {' ': ()}, ValueError),
        'missing_key': ({'a': fn(), 'b': fn()}, {'a': ()}, ValueError),
        'extra_key': ({'a': fn()}, {'a': (), 'b': ()}, ValueError),
        'dependencies_value_list': ({'a': fn()}, {'a': []}, TypeError),
        'dependencies_value_string': ({'a': fn()}, {'a': 'b'}, TypeError),
        'dependencies_value_none': ({'a': fn()}, {'a': None}, TypeError),
        'dependency_id_int': ({'a': fn()}, {'a': (1,)}, TypeError),
        'dependency_id_empty': ({'a': fn()}, {'a': ('',)}, ValueError),
        'dependency_id_whitespace': ({'a': fn()}, {'a': (' ',)}, ValueError),
        'self_dependency': ({'a': fn()}, {'a': ('a',)}, ValueError),
        'duplicate_dependency': ({'a': fn(), 'b': fn()}, {'a': (), 'b': ('a','a')}, ValueError),
        'missing_dependency': ({'a': fn()}, {'a': ('b',)}, ValueError),
        'wrong_order': ({'b': fn(), 'a': fn()}, {'a': (), 'b': ('a',)}, ValueError),
        'cycle': ({'a': fn(), 'b': fn()}, {'a': ('b',), 'b': ('a',)}, ValueError),
    }


def make_invalid_test(name, public):
    def test(self):
        f, d, error = invalid_cases()[name]
        if public:
            self.assertIsNone(self.loader.load_modules(f, d))
        else:
            with self.assertRaises(error): self.loader.validate_loading_plan(f, d)
        if isinstance(f, dict):
            for fn in f.values():
                if isinstance(fn, Mock): fn.assert_not_called()
        self.assert_empty()
    return test

for name in invalid_cases():
    for public in (False, True):
        setattr(ModuleLoaderTests, ('test_load_invalid_' if public else 'test_validate_invalid_') + name, make_invalid_test(name, public))


def make_bad_init(value):
    def test(self):
        f, d = self.plan(); f['a'].return_value.initialize.return_value = value
        self.assertIsNone(self.loader.load_modules(f, d))
        for fn in f.values(): fn.return_value.cleanup.assert_called_once_with()
        f['b'].return_value.initialize.assert_not_called()
        self.assert_empty()
    return test

for name, value in [('false', False), ('none', None), ('zero', 0), ('one', 1), ('string', 'success')]:
    setattr(ModuleLoaderTests, 'test_bad_init_' + name, make_bad_init(value))


def make_bad_cleanup(value):
    def test(self):
        f, d = self.plan(); self.loader.load_modules(f, d)
        f['b'].return_value.cleanup.return_value = value
        self.assertIs(self.loader.unload_modules(), False)
        self.assertEqual(tuple(self.loader.get_loaded_modules()), ('a','b'))
        f['a'].return_value.cleanup.assert_not_called()
    return test

for name, value in [('false', False), ('zero', 0), ('one', 1), ('string', 'success')]:
    setattr(ModuleLoaderTests, 'test_bad_cleanup_' + name, make_bad_cleanup(value))


def make_bad_query(method, value, error):
    def test(self):
        with self.assertRaises(error): getattr(self.loader, method)(value)
    return test

for method in ('get_loaded_module', 'is_module_loaded'):
    for name, value, error in [('none', None, TypeError), ('int', 1, TypeError), ('empty', '', ValueError), ('whitespace', ' ', ValueError)]:
        setattr(ModuleLoaderTests, 'test_' + method + '_' + name, make_bad_query(method, value, error))

if __name__ == '__main__':
    unittest.main(verbosity=2)
