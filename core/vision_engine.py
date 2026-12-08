"""Coordinator for vision capabilities."""

from threading import Event, Lock
from app.application_state import ApplicationState, get_state


class VisionEngine:

    def __init__(self, camera, frame_processor, overlay, stop_event: Event | None = None) -> None:
        self.camera = camera
        self.frame_processor = frame_processor
        self.overlay = overlay

        self._running = False
        self._state_lock = Lock()
        self._owns_stop_event = stop_event is None
        self._stop_event = stop_event if stop_event is not None else Event()


    def start(self) -> bool:

        with self._state_lock:

            if self._running:
                return False

            if get_state() is not ApplicationState.ACTIVE:
                return False

            if not self.camera.is_opened():
                return False

            if not self.overlay.window_initialized:
                return False

            if self._owns_stop_event:
                self._stop_event.clear()

            if self._stop_event.is_set():
                return False

            self._running = True

        try:
            return self.run()

        except Exception as e:
            print(f"VisionEngine execution failed: {e}")
            return False

        finally:
            with self._state_lock:
                self._running = False


    def run(self) -> bool:

        while not self._stop_event.is_set():

            if get_state() is not ApplicationState.ACTIVE:
                break

            ret, frame = self.camera.read()

            if self._stop_event.is_set():
                break

            if not ret or frame is None:
                return False

            prepared_frame = self.frame_processor.process_frame(frame)

            if self._stop_event.is_set():
                break

            if not self.overlay.show_frame(prepared_frame):
                return False

            if self.overlay.check_exit():
                self.stop()
                break

        return True


    def stop(self) -> bool:

        with self._state_lock:
            self._stop_event.set()

        return True


    def is_running(self) -> bool:

        with self._state_lock:
            return self._running


    def is_stop_requested(self) -> bool:

        return self._stop_event.is_set()


    @property
    def running(self) -> bool:

        return self.is_running()