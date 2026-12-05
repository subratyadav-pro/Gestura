"""On-demand application module loading."""
from app.mode import GesturaMode
from core import camera
from hand.hand_detector import HandDetector
from interaction.command_engine import CommandEngine

class ModuleLoader:
    def __init__(self) :
        self.module_registry  = {}
        self.loaded_modules = {}
        self.camera_obj = camera.CameraModule()
        self.register_module("camera", self.camera_obj)
        self.hand_detector = HandDetector()
        self.register_module("hand", self.hand_detector)
        self.command_engine = CommandEngine()
        self.register_module("interaction", self.command_engine)
        

        
    def unload_modules(self):
        keys = reversed(list(self.loaded_modules.keys()))
        success = True
        for key in keys:
            value = self.loaded_modules[key]
            
            try:
                value.cleanup()
                del self.loaded_modules[key]
            except Exception as e:
                print(e)
                success = False
        return success
            
            

    def register_module(self, name , module):
        self.module_registry[name] = module
        

    def get_required_modules(self, mode):
        if (mode == GesturaMode.COMBINED):
            return ["camera","hand", "eye","mouse","screen","gesture","interaction"]
        elif (mode == GesturaMode.EYE_GAZE):
            return ["camera", "eye","mouse","interaction"]
        elif (mode == GesturaMode.GESTURE_COMMAND):
            return ["camera","hand","gesture","interaction"]
        elif (mode == GesturaMode.HAND_GESTURE):
            return ["camera","hand","interaction"]
        elif (mode == GesturaMode.SMART_SCREEN):
            return ["camera", "eye","screen","interaction"]
        elif (mode == GesturaMode.VIRTUAL_MOUSE):
            return ["camera","hand", "mouse","interaction"]
        else:
            raise RuntimeError("Invalid Gestura mode.")
    
    def load_modules(self, required_modules):
        for i in range(len(required_modules)):
            print(required_modules[i])
            module = self.module_registry.get(required_modules[i])
            print(module)
            if module is None:
                print("we didnt get the module name " + required_modules[i])
                return None
            else:
                self.loaded_modules[required_modules[i]] = module
        open_res = None
        if self.loaded_modules["camera"] is not None:
            open_res = self.camera_obj.open()
        if not open_res:
            print("camera is not opened ")
            return None
        print("All module loaded ")
        self.res = self.hand_detector.initialize()
        return self.loaded_modules
                
      