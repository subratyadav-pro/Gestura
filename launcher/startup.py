"""Windows startup entry point."""

from launcher import launcher_state, startup_ui, tray
from app.application import GesturaApplication
from PySide6.QtWidgets import QApplication

startup_window = None
tray_controller = None
application = None

def open_startup():
    global startup_window

    print("Opening Gestura startup...")

    launcher_state.set_state(launcher_state.LauncherState.STARTUP)

    if startup_window is None:
        startup_window = startup_ui.StartupUI()
        startup_window.start_requested.connect(start_gestura)
        startup_window.pause_requested.connect(pause_gestura)

    startup_window.show_startup()
    
def start_gestura(mode):
    global tray_controller, application

    print(f"Starting Gestura with mode: {mode.name}")

    if tray_controller is not None:
        tray_controller.tray.hide()
        tray_controller = None

    application = GesturaApplication(mode)
    result = application.start()
    if result is False:
        print("Gestura is failed to start ")
        application = None
        return      

    launcher_state.set_state(launcher_state.LauncherState.ACTIVE)
    print("Gestura is now Active..")
                  

def pause_gestura():
    global tray_controller, application

    print("Pausing Gestura ....")

    launcher_state.set_state(launcher_state.LauncherState.PAUSED)
    print("Gestura is paused")

    if tray_controller is None:
        if application is None:
            tray_controller = tray.GesturaTray(
                open_callback=open_startup,
                quit_callback=quit_gestura,
                mode=None
            )
        else:
            tray_controller = tray.GesturaTray(
                open_callback=start_gestura,
                quit_callback=quit_gestura,
                mode=application.mode
            )


def quit_gestura():
    global tray_controller, application

    print("Closing Gestura ...")

    if application is not None:
        application.lifecycle_manager.stop()
        application.running = False
        application = None

    if tray_controller is not None:
        tray_controller.tray.hide()
        tray_controller = None

    launcher_state.set_state(launcher_state.LauncherState.CLOSED)

    app = QApplication.instance()

    if app is not None:
        app.quit()


def startup_fn():
    global startup_window

    print("Gestura startup...")

    launcher_state.set_state(launcher_state.LauncherState.STARTUP)

    startup_window = startup_ui.StartupUI()

    startup_window.start_requested.connect(start_gestura)
    startup_window.pause_requested.connect(pause_gestura)

    startup_window.show_startup()

    print("Startup ui displayed")
    