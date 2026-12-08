"""Gestura launcher and asynchronous runtime integration."""

from PySide6.QtWidgets import QApplication

from launcher import launcher_state, startup_ui, tray

from launcher.launcher_state import LauncherState

from app.runtime_controller import RuntimeController
from app.runtime_state import RuntimeState
from app.mode import GesturaMode


startup_window = None
tray_controller = None
runtime_controller = None

selected_mode = None
exit_requested = False


def update_tray():

    if tray_controller is None or runtime_controller is None:
        return

    tray_controller.update_state(
        runtime_controller.get_runtime_state(),
        can_resume=selected_mode is not None,
        exiting=exit_requested
    )


def open_startup():

    if exit_requested:
        return

    if runtime_controller.is_busy():
        return

    launcher_state.set_state(LauncherState.STARTUP)

    startup_window.show_startup()

    update_tray()


def start_gestura(mode: GesturaMode):

    global selected_mode

    if exit_requested:
        return

    if runtime_controller.is_busy():
        return

    if not isinstance(mode, GesturaMode):
        return

    if mode not in (
        GesturaMode.HAND_GESTURE,
        GesturaMode.VIRTUAL_MOUSE
    ):

        tray_controller.notify(
            "Gestura",
            "This mode is not implemented yet."
        )

        return

    selected_mode = mode

    startup_window.hide()

    launcher_state.set_state(LauncherState.LOADING)

    accepted = runtime_controller.start(
        mode,
        show_preview=True
    )

    if not accepted:

        print("Runtime startup rejected")

        if not runtime_controller.is_busy():

            if exit_requested:
                finalize_exit()
                return

            launcher_state.set_state(
                LauncherState.PAUSED
            )

            open_startup()

    update_tray()


def pause_gestura():

    if exit_requested:
        return

    startup_window.hide()

    if runtime_controller.is_busy():

        runtime_controller.request_stop()

    else:

        launcher_state.set_state(
            LauncherState.PAUSED
        )

    update_tray()


def resume_gestura():

    if exit_requested:
        return

    if runtime_controller.is_busy():
        return

    if selected_mode is None:

        open_startup()
        return

    start_gestura(selected_mode)


def retry_cleanup():

    accepted = runtime_controller.retry_cleanup()

    if not accepted:

        tray_controller.notify(
            "Gestura",
            "Cleanup retry was not accepted."
        )


def on_runtime_state_changed(state: RuntimeState):

    state_mapping = {
        RuntimeState.STARTING: LauncherState.LOADING,
        RuntimeState.RUNNING: LauncherState.ACTIVE,
        RuntimeState.STOPPING: LauncherState.STOPPING,
        RuntimeState.FINISHING: LauncherState.STOPPING,
        RuntimeState.CLEANUP_FAILED: LauncherState.ERROR,
        RuntimeState.FAILED: LauncherState.ERROR
    }

    if state in state_mapping:

        launcher_state.set_state(
            state_mapping[state]
        )

    update_tray()


def on_runtime_started():

    print("Gestura runtime worker started")


def on_runtime_activated():

    print("Gestura runtime activated")

    tray_controller.notify(
        "Gestura",
        f"{selected_mode.name.replace('_', ' ').title()} is active"
    )


def on_runtime_error(message: str):

    print(f"Runtime error: {message}")

    tray_controller.notify(
        "Gestura Runtime Error",
        message
    )


def on_cleanup_failed(message: str):

    print(f"Cleanup failed: {message}")

    tray_controller.notify(
        "Gestura Cleanup Failed",
        "Use Retry Cleanup from the system tray."
    )

    update_tray()


def on_runtime_finished(result: bool):

    print(f"Runtime completed: {result}")

    if exit_requested:

        finalize_exit()
        return

    launcher_state.set_state(
        LauncherState.PAUSED
    )

    update_tray()


def quit_gestura():

    global exit_requested

    if exit_requested:
        return

    exit_requested = True

    startup_window.hide()

    update_tray()

    if not runtime_controller.is_busy():

        finalize_exit()
        return

    state = runtime_controller.get_runtime_state()

    if state is RuntimeState.CLEANUP_FAILED:

        retry_cleanup()

    elif state is RuntimeState.FAILED:

        tray_controller.notify(
            "Gestura",
            "Safe runtime shutdown could not be verified."
        )

    else:

        runtime_controller.request_stop()


def finalize_exit():

    if runtime_controller.is_busy():

        print("Cannot exit while runtime resources remain")
        return

    print("Closing Gestura...")

    startup_window.hide()
    tray_controller.hide()

    launcher_state.set_state(
        LauncherState.CLOSED
    )

    app = QApplication.instance()

    if app is not None:
        app.quit()


def startup_fn():

    global startup_window
    global tray_controller
    global runtime_controller

    if runtime_controller is not None:
        return

    print("Gestura startup...")

    app = QApplication.instance()

    if app is None:
        raise RuntimeError("QApplication is not initialized")

    runtime_controller = RuntimeController(app)

    startup_window = startup_ui.StartupUI()

    startup_window.start_requested.connect(
        start_gestura
    )

    startup_window.pause_requested.connect(
        pause_gestura
    )

    tray_controller = tray.GesturaTray(
        open_callback=open_startup,
        pause_callback=pause_gestura,
        resume_callback=resume_gestura,
        retry_callback=retry_cleanup,
        quit_callback=quit_gestura
    )

    runtime_controller.state_changed.connect(
        on_runtime_state_changed
    )

    runtime_controller.started.connect(
        on_runtime_started
    )

    runtime_controller.activated.connect(
        on_runtime_activated
    )

    runtime_controller.error.connect(
        on_runtime_error
    )

    runtime_controller.cleanup_failed.connect(
        on_cleanup_failed
    )

    runtime_controller.finished.connect(
        on_runtime_finished
    )

    open_startup()

    