"""State definitions for the startup launcher."""

from enum import Enum, auto


class LauncherState(Enum):
    STARTUP = auto()
    LOADING = auto()
    PAUSED = auto()
    ACTIVE = auto()
    STOPPING = auto()
    ERROR = auto()
    CLOSED = auto()


current_state = LauncherState.CLOSED


def set_state(new_state: LauncherState) -> LauncherState:

    global current_state

    if not isinstance(new_state, LauncherState):
        raise TypeError("Invalid launcher state")

    if current_state is not new_state:

        print(
            f"Launcher state: "
            f"{current_state.name} -> {new_state.name}"
        )

        current_state = new_state

    return current_state


def get_state() -> LauncherState:
    return current_state
    