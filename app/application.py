"""Main application controller."""
import lifecycle , module_loader
import  app.application_state 

class GesturaApplication:
    
    def __init__(self, mode):
        self.mode = mode
        self.lifecycle_manager= lifecycle.ApplicationLifecycle()
        
        self.module_manager = module_loader.ModuleLoader()
        self.modules = {}
        self.running = False
        
        
    def initialize(self):
        if (app.application_state.current_state == app.application_state.ApplicationState.LOADING ):
            print("Gestura is in loading state ....")
        else:
            print("This action cannot be done")
            return False
        print("Wait for making some prep...")
        return True
        

        
        

        
    def start(self):
        print("Gestura is starting its loading phase ....")
        self.lifecycle_manager.start()
        
        
        init_res = self.initialize()
        if (init_res):
            print("Success , go forward")
            
        
        else:
            print("Failed,  exit ")
            return 0
        
        app.application_state.set_state(app.application_state.ApplicationState.ACTIVE)
        print(f"State is {app.application_state.current_state}")

            
            
        
        