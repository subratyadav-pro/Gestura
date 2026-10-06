from enum import Enum, auto

class GesturaMode(Enum):
    
    HAND_GESTURE = auto()
    EYE_GAZE = auto()
    VIRTUAL_MOUSE = auto()
    SMART_SCREEN = auto()
    GESTURE_COMMAND = auto()
    COMBINED = auto()