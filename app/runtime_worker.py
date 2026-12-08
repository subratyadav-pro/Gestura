"""Background runtime execution worker."""

from threading import Event
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, Signal, Slot

from app.application import GesturaApplication
from app.application_state import ApplicationState, get_state
from app.mode import GesturaMode

if TYPE_CHECKING:
    from core.frame_buffer import LatestFrameBuffer


class RuntimeWorker(QObject):

    started = Signal()
    activated = Signal()
    finished = Signal(bool)
    error = Signal(str)
    cleanup_failed = Signal(str)
    cleanup_completed = Signal()


    def __init__(self, mode: GesturaMode, frame_buffer: "LatestFrameBuffer", stop_event: Event) -> None:

        super().__init__()

        from core.frame_buffer import LatestFrameBuffer

        if not isinstance(mode, GesturaMode):
            raise TypeError("Invalid Gestura mode")

        if not isinstance(frame_buffer, LatestFrameBuffer):
            raise TypeError("Invalid frame buffer")

        if not isinstance(stop_event, Event):
            raise TypeError("Invalid stop event")

        self._mode = mode
        self._frame_buffer = frame_buffer
        self._stop_event = stop_event

        self._application = None
        self._running = False
        self._has_started = False
        self._cleanup_pending = False
        self._result = False


    @Slot()
    def run(self) -> None:

        if self._has_started:
            self.error.emit("RuntimeWorker cannot be started twice")
            return

        self._has_started = True

        if get_state() is not ApplicationState.CLOSED:
            self.error.emit("Another application session is active")
            self.finished.emit(False)
            return

        if self._stop_event.is_set():
            self.finished.emit(False)
            return

        self._running = True

        try:
            self._application = GesturaApplication(self._mode, self._frame_buffer, self._stop_event, on_activated=self.activated.emit)

            self.started.emit()

            self._result = self._application.start() is True

        except Exception as e:
            self._result = False
            self.error.emit(f"Runtime execution failed: {e}")

        finally:
            self._running = False
            self._finalize()


    def request_stop(self) -> bool:
        self._stop_event.set()
        return True


    def _resources_released(self) -> bool:

        if self._application is None:
            return get_state() is ApplicationState.CLOSED

        return (
            not self._application.running
            and not self._application.module_manager.has_loaded_modules()
            and self._application.vision_engine is None
            and self._application.frame_processor is None
            and get_state() is ApplicationState.CLOSED
        )


    def _finalize(self) -> None:

        if not self._resources_released():

            self._cleanup_pending = True

            self.cleanup_failed.emit(
                "Runtime stopped, but resources remain. Cleanup retry required."
            )

            return

        self._cleanup_pending = False
        self._application = None

        self._frame_buffer.clear()

        self.cleanup_completed.emit()
        self.finished.emit(self._result)


    @Slot()
    def retry_cleanup(self) -> None:

        if self._running or not self._cleanup_pending:
            return

        if self._application is None:
            self.cleanup_failed.emit("Application instance unavailable")
            return

        try:
            if not self._application.stop():
                self.cleanup_failed.emit("Runtime cleanup retry failed")
                return

            self._finalize()

        except Exception as e:
            self.cleanup_failed.emit(f"Runtime cleanup failed: {e}")
            
        