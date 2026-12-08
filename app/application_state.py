"""Thread-safe application state management."""

from enum import Enum, auto
from threading import Lock


class ApplicationState(Enum):
    LOADING = auto()
    PAUSED = auto()
    ACTIVE = auto()
    CLOSED = auto()


current_state = ApplicationState.CLOSED
_state_lock = Lock()


def set_state(new_state: ApplicationState) -> ApplicationState:
    global current_state

    if not isinstance(new_state, ApplicationState):
        raise TypeError("Invalid application state type")

    with _state_lock:
        print(f"Changing state {current_state.name} -> {new_state.name}")
        current_state = new_state
        return current_state


def get_state() -> ApplicationState:
    with _state_lock:
        return current_state


def transition_state(expected_states: tuple[ApplicationState, ...], new_state: ApplicationState) -> bool:
    global current_state

    if not isinstance(expected_states, tuple):
        raise TypeError("Expected states should be a tuple")

    if not expected_states:
        raise ValueError("Expected states should not be empty")

    for state in expected_states:
        if not isinstance(state, ApplicationState):
            raise TypeError("Invalid expected state type")

    if not isinstance(new_state, ApplicationState):
        raise TypeError("Invalid new state type")

    with _state_lock:
        if current_state not in expected_states:
            return False

        print(f"Changing state {current_state.name} -> {new_state.name}")
        current_state = new_state
        return True