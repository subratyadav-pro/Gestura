"""Application load, pause, resume, and shutdown operations."""

import app.application_state

class ApplicationLifecycle:
    def __init__(self):
        pass

    
    
    def start(self):
        if (app.application_state.get_state() == app.application_state.ApplicationState.CLOSED):
            app.application_state.set_state(app.application_state.ApplicationState.LOADING)
            return True
        else:
            return False
    def activate(self):
        if (app.application_state.get_state() == app.application_state.ApplicationState.LOADING):
            app.application_state.set_state(app.application_state.ApplicationState.ACTIVE)
            return True
        else:
            return False
        
        
        
        
    def pause(self):
        if (app.application_state.get_state() == app.application_state.ApplicationState.ACTIVE ):
            print("Gestura can be paused.")
        else:
            print(f"You can not the pause the gestura in {app.application_state.current_state} state")
            return False
        app.application_state.set_state(app.application_state.ApplicationState.PAUSED)
        return True

    def resume (self):
        if (app.application_state.get_state() == app.application_state.ApplicationState.PAUSED):
            print("Gestura can be resume")
        else:
            print(f"You cannot resume the gestura on {app.application_state.get_state()} state")
            return False
        app.application_state.set_state(app.application_state.ApplicationState.ACTIVE)
        
        return True
        
        
    def stop (self):
        if app.application_state.get_state() in (
            app.application_state.ApplicationState.PAUSED 
            ,app.application_state.ApplicationState.ACTIVE  ,
            app.application_state.ApplicationState.LOADING):
            print("Gestura can be Stop")
        else:
            print(f"You cannot stop the gestura on {app.application_state.get_state()} state")
            return False
        app.application_state.set_state(app.application_state.ApplicationState.CLOSED)
        
        return True
  
    
    