"""Application load, pause, resume, and shutdown operations."""
from launcher import launcher_state
import app.application_state

class ApplicationLifecycle:
    def __init__(self):
        pass

    
    
    def start(self):
        if (launcher_state.current_state == launcher_state.LauncherState.STARTUP or launcher_state.current_state == launcher_state.LauncherState.CLOSED):
            print("OK go ahead ")
        
        else:
            print("We can not change state except startup and closed.")
            return False
        app.application_state.set_state(app.application_state.ApplicationState.LOADING)
        print(f"State is changed to {app.application_state.get_state()}")
        return True
            
        
        
        
        
    def pause(self):
        if (app.application_state.current_state == app.application_state.ApplicationState.ACTIVE ):
            print("Gestura can be paused.")
        else:
            print(f"You can not the pause the gestura in {app.application_state.current_state} state")
            return False
        app.application_state.set_state(app.application_state.ApplicationState.PAUSED)
        print(f"State is changed to {app.application_state.get_state()}")
        return True

    def resume (self):
        if (app.application_state.current_state == app.application_state.ApplicationState.PAUSED):
            print("Gestura can be resume")
        else:
            print(f"You cannot resume the gestura on {app.application_state.get_state()} state")
            return False
        app.application_state.set_state(app.application_state.ApplicationState.ACTIVE)
        print(f"State is changed to {app.application_state.get_state()}")
        return True
        
        
    def stop (self):
        if (app.application_state.current_state == app.application_state.ApplicationState.PAUSED or app.application_state.current_state == app.application_state.ApplicationState.ACTIVE  or app.application_state.current_state == app.application_state.ApplicationState.LOADING):
            print("Gestura can be Stop")
        else:
            print(f"You cannot stop the gestura on {app.application_state.get_state()} state")
            return False
        app.application_state.set_state(app.application_state.ApplicationState.CLOSED)
        print(f"State is changed to {app.application_state.get_state()}")
        return True
  
    
    