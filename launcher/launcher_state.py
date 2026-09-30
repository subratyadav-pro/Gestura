"""State definitions for the startup launcher."""

from enum import Enum, auto


class LauncherState(Enum):
    STARTUP = auto()
    LOADING = auto()
    PAUSED = auto()
    ACTIVE = auto()
    CLOSED = auto()
    

current_state = LauncherState.STARTUP

def set_state(new_state: LauncherState):
    
    global current_state
    print(f"Changing state {current_state.name} -> {new_state.name} from launcher_state")
    
    current_state = new_state
    print(f" currrent state is {current_state} == new state is {new_state} from launcher_state")
    return current_state

def get_state():
    return current_state
    
    
    