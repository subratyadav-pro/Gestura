"""Windows startup entry point."""
from launcher import launcher_state, startup_ui, tray
from PySide6.QtWidgets import QApplication
    
# Keep references alive
startup_window = None
tray_controller = None

def start_gestura ():
    global tray_controller
    print ("Starting gestura .....")
    launcher_state.set_state(launcher_state.LauncherState.LOADING)
    print("Gestura is now loading ...")
    if tray_controller is not None:
        tray_controller.tray.hide()
        tray_controller = None
    # write the  main code 
    
     
    launcher_state.set_state(launcher_state.LauncherState.ACTIVE)
    print("Gestura is now Active.. ")
    
def pause_gestura ():
    global tray_controller
    print("Pausing Gestura ....")
    launcher_state.set_state(launcher_state.LauncherState.PAUSED)
    print("Gestura is paused ")
    if tray_controller is None:
        tray_controller = tray.GesturaTray(open_callback=start_gestura, quit_callback=quit_gestura)

def quit_gestura ():
    global tray_controller
    print("Closing Gestura ...")
    if tray_controller is not None:
        tray_controller.tray.hide()
        tray_controller= None
    launcher_state.set_state(launcher_state.LauncherState.CLOSED)
    app = QApplication.instance()
    if app is not None:
        app.quit()


def startup_fn():
    global startup_window
    print("Gestura startup...")
    launcher_state.set_state(launcher_state.LauncherState.STARTUP)
    startup_window = (startup_ui.StartupUI())
    startup_window.start_requested.connect(start_gestura)
    startup_window.pause_requested.connect(pause_gestura)
    startup_window.show_startup()

    print("Startup ui displayed ")
    
    
if __name__ == "__main__":
    startup_fn()