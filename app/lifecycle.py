"""Application load, pause, resume, and shutdown operations."""

from app.application_state import ApplicationState, transition_state


class ApplicationLifecycle:

    def __init__(self) -> None:
        pass

    def start(self) -> bool:
        return transition_state((ApplicationState.CLOSED,), ApplicationState.LOADING)

    def activate(self) -> bool:
        return transition_state((ApplicationState.LOADING,), ApplicationState.ACTIVE)

    def pause(self) -> bool:
        return transition_state((ApplicationState.ACTIVE,), ApplicationState.PAUSED)

    def resume(self) -> bool:
        return transition_state((ApplicationState.PAUSED,), ApplicationState.ACTIVE)

    def stop(self) -> bool:
        return transition_state((ApplicationState.PAUSED, ApplicationState.ACTIVE, ApplicationState.LOADING), ApplicationState.CLOSED)
        