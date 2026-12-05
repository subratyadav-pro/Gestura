"""On-demand application module loading."""
from app.mode import GesturaMode
from core import camera
from core.base_module import BaseModule
from hand.hand_detector import HandDetector
from interaction.command_engine import CommandEngine
from ui.overlay import ScreenStatus

class ModuleLoader:
    def __init__(self) :
        self.module_registry  = {}
        self.loaded_modules = {}
       
        self.register_module("camera", camera.CameraModule)
        
        self.register_module("hand", HandDetector)
       
        self.register_module("interaction", CommandEngine)
        self.register_module("overlay", ScreenStatus)

        

        
    def unload_modules(self):
        keys = reversed(list(self.loaded_modules.keys()))
        success = True
        for key in keys:
            value = self.loaded_modules[key]
            
            try:
                result_of_cleanup = value.cleanup()
                if result_of_cleanup is True or result_of_cleanup is None:
                    del self.loaded_modules[key]
                else:
                    print(f"Failed to clean up module: {key}")
                    success = False

                    
            except Exception as e:
                print(f"Cleanup failed for module {key}: {e}")
                success = False
        return success
            
            

    def register_module(self, name , module_factory):
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Module name must be a non-empty string")

        if name in self.module_registry:
            raise ValueError("Already registerd in the module registry")
        
        if not callable(module_factory):
            raise TypeError("Module is not callable ")

        self.module_registry[name] = module_factory
                
        

    def get_required_modules(self, mode):
        if (mode == GesturaMode.COMBINED):
            return ["camera","hand", "eye","screen","gesture","interaction", "overlay"]
        elif (mode == GesturaMode.EYE_GAZE):
            return ["camera", "eye","overlay"]
        elif (mode == GesturaMode.GESTURE_COMMAND):
            return ["camera","hand","gesture","interaction", "overlay"]
        elif (mode == GesturaMode.HAND_GESTURE):
            return ["camera","hand","overlay"]
        elif (mode == GesturaMode.SMART_SCREEN):
            return ["camera", "eye","screen","overlay"]
        elif (mode == GesturaMode.VIRTUAL_MOUSE):
            return ["camera","hand","overlay"]
    
        else:
            raise ValueError("Invalid Gestura mode.")
    
    
    
    def load_modules(self, required_modules):
        if  self.loaded_modules:
            print("Modules are already loaded ")
            return None
        if not required_modules:
            print("No modules requested")
            return None
        if len(required_modules) != len(set(required_modules)):
            print("Duplicate module requirements ")
            return None
        missing_modules = []
        for module_name in required_modules:
            if module_name not in self.module_registry:
                missing_modules.append(module_name)
        if missing_modules:
            print( "Missing Modules ", missing_modules)
            return None
        print("All required modules are registered")
        try:
                

            for module_name in required_modules:
                module_factory = self.module_registry[module_name]
                module_instance = module_factory()
                if not  isinstance(module_instance, BaseModule):
                    raise TypeError("Module does not inherit from baseclass ")
                self.loaded_modules[module_name] = module_instance
            for module_name , module_instance in self.loaded_modules.items():
                result = module_instance.initialize()
                if result is not True:
                    raise RuntimeError(f"Failed to initialize module: {module_name}")
                print(f"Successfully Initialized {module_name}")
            print("All modules loaded successfully ")
            return self.get_loaded_modules()
        except Exception as e:
            print(f"Module loading failed: {e}")
            result_unload_modules = self.unload_modules()
            if result_unload_modules is not True:
                print("Rollback failed: Some module resources could not be released.")
            return None
    

    
    def get_loaded_modules(self):
        copied_loaded_moudles = self.loaded_modules.copy()
        return copied_loaded_moudles
        
                
      