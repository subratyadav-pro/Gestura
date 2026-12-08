"""Runtime session state definitions."""

from enum import Enum, auto


class RuntimeState(Enum):
    IDLE = auto()
    STARTING = auto()
    RUNNING = auto()
    STOPPING = auto()
    CLEANUP_FAILED = auto()
    FINISHING = auto()
    FAILED = auto()