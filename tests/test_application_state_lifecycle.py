"""State and lifecycle regression tests; no hardware required."""
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from app.application_state import ApplicationState as S, get_state, set_state, transition_state
from app.lifecycle import ApplicationLifecycle


class StateLifecycleTests(unittest.TestCase):
    def setUp(self):
        set_state(S.CLOSED)
        self.lifecycle = ApplicationLifecycle()
        self.addCleanup(set_state, S.CLOSED)

    def race(self, actions):
        barrier = Barrier(len(actions))
        def execute(action):
            barrier.wait(timeout=10)
            return action()
        with ThreadPoolExecutor(max_workers=len(actions)) as pool:
            futures = [pool.submit(execute, action) for action in actions]
            return [f.result(timeout=15) for f in futures]

    # State retrieval and assignment: 6
    def test_state_initial(self): self.assertIs(get_state(), S.CLOSED)
    def test_state_loading(self): self.assertIs(set_state(S.LOADING), S.LOADING); self.assertIs(get_state(), S.LOADING)
    def test_state_active(self): self.assertIs(set_state(S.ACTIVE), S.ACTIVE); self.assertIs(get_state(), S.ACTIVE)
    def test_state_paused(self): self.assertIs(set_state(S.PAUSED), S.PAUSED); self.assertIs(get_state(), S.PAUSED)
    def test_state_closed(self): set_state(S.ACTIVE); self.assertIs(set_state(S.CLOSED), S.CLOSED); self.assertIs(get_state(), S.CLOSED)
    def test_state_same(self): self.assertIs(set_state(S.CLOSED), S.CLOSED)

    # State type validation: 6
    def reject_state(self, value):
        with self.assertRaises(TypeError): set_state(value)
        self.assertIs(get_state(), S.CLOSED)
    def test_state_none(self): self.reject_state(None)
    def test_state_string(self): self.reject_state('ACTIVE')
    def test_state_integer(self): self.reject_state(1)
    def test_state_bool(self): self.reject_state(True)
    def test_state_list(self): self.reject_state([S.ACTIVE])
    def test_state_object(self): self.reject_state(object())

    # Atomic transition validation: 8
    def reject_transition(self, expected, target, error):
        with self.assertRaises(error): transition_state(expected, target)
        self.assertIs(get_state(), S.CLOSED)
    def test_transition_valid(self): self.assertIs(transition_state((S.CLOSED,), S.LOADING), True); self.assertIs(get_state(), S.LOADING)
    def test_transition_mismatch(self): self.assertIs(transition_state((S.ACTIVE,), S.PAUSED), False); self.assertIs(get_state(), S.CLOSED)
    def test_transition_multiple(self): self.assertIs(transition_state((S.ACTIVE, S.CLOSED), S.LOADING), True); self.assertIs(get_state(), S.LOADING)
    def test_transition_expected_list(self): self.reject_transition([S.CLOSED], S.LOADING, TypeError)
    def test_transition_expected_enum(self): self.reject_transition(S.CLOSED, S.LOADING, TypeError)
    def test_transition_empty(self): self.reject_transition((), S.LOADING, ValueError)
    def test_transition_invalid_member(self): self.reject_transition((S.CLOSED, 'ACTIVE'), S.LOADING, TypeError)
    def test_transition_invalid_target(self): self.reject_transition((S.CLOSED,), None, TypeError)

    def check_lifecycle(self, initial, method, target, success):
        set_state(initial)
        self.assertIs(getattr(self.lifecycle, method)(), success)
        self.assertIs(get_state(), target)

    # Concurrent startup: 3; activation: 3
    def check_competing(self, initial, method, final, count):
        set_state(initial)
        results = self.race([getattr(self.lifecycle, method)] * count)
        self.assertEqual(results.count(True), 1)
        self.assertEqual(results.count(False), count - 1)
        self.assertIs(get_state(), final)
    def test_race_start_two(self): self.check_competing(S.CLOSED, 'start', S.LOADING, 2)
    def test_race_start_eight(self): self.check_competing(S.CLOSED, 'start', S.LOADING, 8)
    def test_race_start_twenty(self): self.check_competing(S.CLOSED, 'start', S.LOADING, 20)
    def test_race_activate_two(self): self.check_competing(S.LOADING, 'activate', S.ACTIVE, 2)
    def test_race_activate_eight(self): self.check_competing(S.LOADING, 'activate', S.ACTIVE, 8)
    def test_race_activate_twenty(self): self.check_competing(S.LOADING, 'activate', S.ACTIVE, 20)

    # Concurrent pause and stop: 3
    def test_race_pause(self): self.check_competing(S.ACTIVE, 'pause', S.PAUSED, 8)
    def test_race_stop(self): self.check_competing(S.ACTIVE, 'stop', S.CLOSED, 8)
    def test_race_pause_stop(self):
        set_state(S.ACTIVE)
        pause, stop = self.race([self.lifecycle.pause, self.lifecycle.stop])
        # Pause can win first, but stop succeeds in either ordering.
        self.assertIsInstance(pause, bool)
        self.assertIs(stop, True)
        self.assertIs(get_state(), S.CLOSED)

    # Concurrent consistency: 3
    def test_race_read_write(self):
        def writer():
            for _ in range(50): set_state(S.ACTIVE); set_state(S.CLOSED)
        def reader():
            return [get_state() for _ in range(100)]
        results = self.race([writer, reader, reader, reader])
        for values in results[1:]: self.assertTrue(all(v in (S.ACTIVE, S.CLOSED) for v in values))
        self.assertIs(get_state(), S.CLOSED)
    def test_race_conflicting_targets(self):
        results = self.race([lambda: transition_state((S.CLOSED,), S.LOADING), lambda: transition_state((S.CLOSED,), S.ACTIVE)])
        self.assertEqual(results.count(True), 1)
        self.assertEqual(results.count(False), 1)
        self.assertIs(get_state(), S.LOADING if results[0] else S.ACTIVE)
    def test_race_separate_lifecycle_instances(self):
        results = self.race([ApplicationLifecycle().start for _ in range(12)])
        self.assertEqual(results.count(True), 1)
        self.assertEqual(results.count(False), 11)
        self.assertIs(get_state(), S.LOADING)


# All 20 combinations of lifecycle operation and initial state:
# 7 valid transitions and 13 invalid transitions.
RULES = {
    'start': ({S.CLOSED}, S.LOADING),
    'activate': ({S.LOADING}, S.ACTIVE),
    'pause': ({S.ACTIVE}, S.PAUSED),
    'resume': ({S.PAUSED}, S.ACTIVE),
    'stop': ({S.LOADING, S.ACTIVE, S.PAUSED}, S.CLOSED),
}

def make_lifecycle_test(initial, method, target, success):
    def test(self):
        self.check_lifecycle(initial, method, target, success)
    return test

for method, (allowed, target) in RULES.items():
    for initial in S:
        success = initial in allowed
        name = f'test_lifecycle_{method}_from_{initial.name.lower()}'
        setattr(StateLifecycleTests, name, make_lifecycle_test(initial, method, target if success else initial, success))

if __name__ == '__main__':
    unittest.main(verbosity=2)
