"""State definitions for the startup launcher."""

from enum import Enum, auto


class ApplicationState(Enum):
    LOADING = auto()
    PAUSED = auto()
    ACTIVE = auto()
    CLOSED = auto()
    
    


current_state = ApplicationState.LOADING

def set_state(new_state: ApplicationState):
    
    global current_state
    print(f"Changing state {current_state.name} -> {new_state.name} from application_state")
    
    current_state = new_state
    print(f" currrent state is {current_state} == new state is {new_state} from application_state")
    return current_state

def get_state():
    return current_state
    
    
    
