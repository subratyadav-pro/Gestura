"""Main application controller."""
from app import lifecycle, module_loader
import  app.application_state 
from core import camera
import cv2

class GesturaApplication:
    
    def __init__(self, mode):
        self.mode = mode
        self.lifecycle_manager= lifecycle.ApplicationLifecycle()
        
        self.module_manager = module_loader.ModuleLoader()
        self.modules = {}
        self.running = False
        
    def cleanup(self):
        self.running = False
        try:
            self.unload_result = self.module_manager.unload_modules()
            if not self.unload_result:
                print("Cleanup is failed.")
                return False
                 
            self.modules.clear()
            return True
            
        except Exception as e:
            print(e)
            return False
        finally:
            cv2.destroyAllWindows()

        
    def initialize(self):
        if app.application_state.get_state() != app.application_state.ApplicationState.LOADING :
            print("This action cannot be done ")
            return False
        print("Wait for making some prep...")
        
        try:
            self.require_module = self.module_manager.get_required_modules(self.mode)
            loadModule = self.module_manager.load_modules(self.require_module)
        except Exception as e:
            print(e)
            return False
              
        if loadModule is None:
            print("Fail")
            return False
        self.modules = loadModule
        
        return True
        
    
    def start(self):
        print("Gestura is starting its loading phase...")

        start_result = self.lifecycle_manager.start()

        if not start_result:
            print("Failed to start Gestura.")
            return False

        try:
            # Initialize required modules
            init_result = self.initialize()

            if not init_result:
                raise RuntimeError("Module initialization failed.")

            # Activate the application
            activation_result = self.lifecycle_manager.activate()

            if not activation_result:
                raise RuntimeError("Application activation failed.")

            print(f"State is {app.application_state.get_state()}")

            # Start processing
            self.run()

            return True

        except Exception as e:
            print(f"Gestura startup failed: {e}")

            cleanup_result = self.cleanup()

            if cleanup_result:
                self.lifecycle_manager.stop()
            else:
                print("Resource cleanup failed.")

            return False
    
    def stop(self):
        application_state = app.application_state.get_state()

        if (
            application_state == app.application_state.ApplicationState.CLOSED
            and not self.modules
            and not self.module_manager.loaded_modules
            and not self.running
        ):
            return True

        try:
            self.running = False

            cleanup_result = self.cleanup()

            if not cleanup_result:
                print("Resource cleanup failed.")
                return False

            if app.application_state.get_state() == app.application_state.ApplicationState.CLOSED:
                return True

            return self.lifecycle_manager.stop()

        except Exception as e:
            print(f"Failed to stop Gestura: {e}")
            return False   
            
      
  
   
    def run(self):
        self.running = True
        if app.application_state.get_state() != app.application_state.ApplicationState.ACTIVE:
            return False
        try:
            cam = self.modules["camera"]
            self.get_screen_size()
            cv2.namedWindow("My Window", cv2.WINDOW_NORMAL)
            
            while self.running :
                status = app.application_state.get_state()
                if status != app.application_state.ApplicationState.ACTIVE:
                    break
                
                ret, frame = cam.read()

                if ret is False:
                    return False

                frame = cv2.flip(frame, 1)

                self.modules.get("hand").detect(frame)
    
                self.result = self.modules.get("hand").get_result()

                self.get_hand = self.result.multi_hand_landmarks

                self.draw = self.modules.get("hand").mp_drawing

                if self.get_hand is not None:
                    h, w, c = frame.shape

                    for i, hand_landmarks in enumerate(self.get_hand):

                        self.get_hand_position(i, hand_landmarks)

                        self.calculate_mouse_position()

                        self.move_mouse()

                        self.draw_hand(
                            frame,
                            hand_landmarks,
                            h,
                            w
                        )

                
                cv2.imshow("My Window", frame)

                if cv2.waitKey(1) & 0xFF in [ord("q"), ord("Q")]:
                    break
            return True
                
        except Exception as e:
            print(e)
            return False
        finally:
            self.running = False

