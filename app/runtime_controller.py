"""Manage asynchronous Gestura runtime sessions."""

from threading import Event

from PySide6.QtCore import (
    QObject,
    QThread,
    QTimer,
    Signal,
    Slot,
    Qt
)

from app.mode import GesturaMode
from app.application_state import ApplicationState, get_state
from app.runtime_state import RuntimeState

class RuntimeController(QObject):

    started = Signal()
    activated = Signal()
    finished = Signal(bool)
    error = Signal(str)
    stopping = Signal()
    cleanup_failed = Signal(str)
    state_changed = Signal(object)

    _retry_requested = Signal()

    def __init__(self, parent=None) -> None:

        super().__init__(parent)

        self._thread = None
        self._worker = None
        self._preview = None
        self._frame_buffer = None
        self._stop_event = None

        self._mode = None
        self._result = False

        self._runtime_state = RuntimeState.IDLE
        self._worker_completed = False

    def _set_runtime_state(self, state: RuntimeState) -> None:

        if not isinstance(state, RuntimeState):
            raise TypeError("Invalid runtime state")

        if self._runtime_state is state:
            return

        previous_state = self._runtime_state
        self._runtime_state = state

        print(
            f"Runtime state: "
            f"{previous_state.name} -> {state.name}"
        )

        self.state_changed.emit(state)

    def get_runtime_state(self) -> RuntimeState:
        return self._runtime_state

    def start(
        self,
        mode: GesturaMode,
        show_preview: bool = True
    ) -> bool:

        if not isinstance(mode, GesturaMode):
            raise TypeError("Invalid Gestura mode")

        if type(show_preview) is not bool:
            raise TypeError("show_preview should be boolean")

        if self.is_busy():
            return False

        if self._runtime_state is not RuntimeState.IDLE:
            return False

        if get_state() is not ApplicationState.CLOSED:
            return False

        self._mode = mode
        self._result = False
        self._worker_completed = False
        self._stop_event = Event()

        self._set_runtime_state(RuntimeState.STARTING)

        try:

            from core.frame_buffer import LatestFrameBuffer
            from app.runtime_worker import RuntimeWorker

            self._frame_buffer = LatestFrameBuffer()

            self._thread = QThread(self)

            self._worker = RuntimeWorker(
                mode,
                self._frame_buffer,
                self._stop_event
            )

            if show_preview:

                from ui.preview_window import PreviewWindow

                self._preview = PreviewWindow(
                    self._frame_buffer
                )

                self._preview.stop_requested.connect(
                    self.request_stop
                )

            self._thread.started.connect(
                self._worker.run
            )

            self._worker.started.connect(
                self._on_worker_started
            )

            self._worker.activated.connect(
                self._on_worker_activated
            )

            self._worker.finished.connect(
                self._on_worker_finished
            )

            self._worker.error.connect(
                self._on_worker_error
            )

            self._worker.cleanup_failed.connect(
                self._on_cleanup_failed
            )

            self._retry_requested.connect(
                self._worker.retry_cleanup,
                Qt.ConnectionType.QueuedConnection
            )

            self._thread.finished.connect(
                self._worker.deleteLater
            )

            self._thread.finished.connect(
                self._on_thread_finished
            )

            if self._preview is not None:
                self._preview.start_preview()

            self._worker.moveToThread(self._thread)

            self._thread.start()

            return True

        except Exception as e:

            self.error.emit(
                f"Runtime setup failed: {e}"
            )

            self._rollback_startup()

            return False

    def _rollback_startup(self) -> None:

        if self._thread is not None:

            if self._thread.isRunning():

                if self._stop_event is not None:
                    self._stop_event.set()

                self._set_runtime_state(
                    RuntimeState.STOPPING
                )

                return

        try:

            if self._preview is not None:
                self._preview.stop_preview()
                self._preview.deleteLater()

            if self._worker is not None:
                self._worker.deleteLater()

            if self._frame_buffer is not None:
                self._frame_buffer.clear()

            if self._thread is not None:
                self._thread.deleteLater()

            self._reset_session()

            self._set_runtime_state(
                RuntimeState.IDLE
            )

        except Exception as e:

            self._set_runtime_state(
                RuntimeState.FAILED
            )

            self.error.emit(
                f"Runtime startup rollback failed: {e}"
            )

    @Slot()
    def request_stop(self) -> bool:

        if self._runtime_state is RuntimeState.STOPPING:
            return True

        if self._runtime_state not in (
            RuntimeState.STARTING,
            RuntimeState.RUNNING
        ):
            return False

        if self._stop_event is None:
            return False

        self._stop_event.set()

        self._set_runtime_state(
            RuntimeState.STOPPING
        )

        self.stopping.emit()

        return True

    @Slot()
    def retry_cleanup(self) -> bool:

        if not self.is_busy():
            return False

        if self._runtime_state is not RuntimeState.CLEANUP_FAILED:
            return False

        if self._thread is None:
            return False

        if not self._thread.isRunning():
            return False

        self._set_runtime_state(
            RuntimeState.STOPPING
        )

        self._retry_requested.emit()

        return True

    @Slot()
    def _on_worker_started(self) -> None:

        if self._runtime_state is RuntimeState.STARTING:
            self.started.emit()

    @Slot()
    def _on_worker_activated(self) -> None:

        if self._runtime_state is not RuntimeState.STARTING:
            return

        if self._stop_event is None:
            return

        if self._stop_event.is_set():
            return

        if get_state() is not ApplicationState.ACTIVE:
            return

        self._set_runtime_state(
            RuntimeState.RUNNING
        )

        self.activated.emit()

    @Slot(str)
    def _on_worker_error(self, message: str) -> None:

        self.error.emit(message)

    @Slot(str)
    def _on_cleanup_failed(self, message: str) -> None:

        self._set_runtime_state(
            RuntimeState.CLEANUP_FAILED
        )

        if self._preview is not None:
            self._preview.stop_preview()

        self.cleanup_failed.emit(message)

    @Slot(bool)
    def _on_worker_finished(self, result: bool) -> None:

        self._result = result
        self._worker_completed = True

        self._set_runtime_state(
            RuntimeState.FINISHING
        )

        if self._preview is not None:
            self._preview.stop_preview()

        if self._thread is not None:
            self._thread.quit()

    @Slot()
    def _on_thread_finished(self) -> None:

        if self._thread is None:
            return

        if not self._thread.wait(0):

            QTimer.singleShot(
                10,
                self._on_thread_finished
            )

            return

        if not self._worker_completed:

            self._set_runtime_state(
                RuntimeState.FAILED
            )

            if self._preview is not None:
                self._preview.stop_preview()

            self.error.emit(
                "Runtime thread terminated unexpectedly. "
                "Resource cleanup could not be verified."
            )

            return

        if get_state() is not ApplicationState.CLOSED:

            self._set_runtime_state(
                RuntimeState.FAILED
            )

            self.error.emit(
                "Runtime thread terminated, but "
                "Application is not CLOSED."
            )

            return

        result = self._result

        try:

            if self._preview is not None:

                self._preview.stop_preview()
                self._preview.deleteLater()

            if self._frame_buffer is not None:
                self._frame_buffer.clear()

            self._thread.deleteLater()

            self._reset_session()

        except Exception as e:

            self._set_runtime_state(
                RuntimeState.FAILED
            )

            self.error.emit(
                f"Runtime finalization failed: {e}"
            )

            return

        self._set_runtime_state(
            RuntimeState.IDLE
        )

        self.finished.emit(result)

    def _reset_session(self) -> None:

        self._worker = None
        self._thread = None
        self._preview = None
        self._frame_buffer = None
        self._stop_event = None

        self._mode = None
        self._result = False
        self._worker_completed = False

    def is_busy(self) -> bool:

        return (
            self._thread is not None
            or self._runtime_state is not RuntimeState.IDLE
        )

    def is_running(self) -> bool:

        return (
            self._runtime_state is RuntimeState.RUNNING
            and get_state() is ApplicationState.ACTIVE
        )

    def is_stopping(self) -> bool:

        return self._runtime_state is RuntimeState.STOPPING

    def is_cleanup_pending(self) -> bool:

        return self._runtime_state is RuntimeState.CLEANUP_FAILED

    def get_mode(self) -> GesturaMode | None:

        return self._mode

    def get_state(self) -> ApplicationState:

        return get_state()