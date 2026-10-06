"""Main application controller."""
from app import lifecycle, module_loader
import  app.application_state 
from core import camera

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
        require_module = self.module_manager.get_required_modules(self.mode)
        loadModule = self.module_manager.load_modules(require_module)
        if loadModule is not None:
            print("Success ")
        else:
            print("Fail")
            return False
        self.modules = loadModule
        
        return True
        
   
    def start(self):
        print("Gestura is starting its loading phase ....")
        Result = self.lifecycle_manager.start()
        if Result is False:
            print("failed to load gesture. ")
            return False
        
        
        
        init_res = self.initialize()
        if (init_res):
            print("Success , go forward")
            
        
        else:
            print("Failed,  exit ")
            app.application_state.set_state(app.application_state.ApplicationState.CLOSED)
            return False
        
        app.application_state.set_state(app.application_state.ApplicationState.ACTIVE)
        print(f"State is {app.application_state.current_state}")
        self.run()
        return True

    def run(self):
        status = app.application_state.get_state()
        if status != app.application_state.ApplicationState.ACTIVE:
            print("we cannot run the program because Gestura is not ACTIVE ")
            
            return 0
        self.running = True
        for i , (key, value) in enumerate(self.modules.items()):
            print( i+1 , key ," " , value)
        cam = self.modules["camera"]
        ret, frame = cam.read()
        if ret is False:
            print("Frame is not captured ")
            return 0

        

    
            
            
        
        