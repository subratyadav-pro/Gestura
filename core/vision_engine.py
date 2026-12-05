"""Coordinator for vision capabilities."""
from  app.application_state import ApplicationState, get_state

class VisionEngine:
    def __init__(self, camera , frame_processor, overlay) :
        self.camera = camera
        self.frame_processor = frame_processor
        self.overlay = overlay
        self.running = False
        
    
    def start(self):
        if self.running:
            return False 
        if  get_state() != ApplicationState.ACTIVE:
            return False
        if not self.camera.is_opened():
            return False
        if not self.overlay.window_initialized:
            return False
        self.running = True
        return self.run()

    
    def run(self):
        try:
            while self.running:
                if get_state() != ApplicationState.ACTIVE:
                    break
                ret, frame = self.camera.read()
                if not ret or frame is None:
                    return False
                prepared_frame = self.frame_processor.process_frame(frame)
                result_overlay_show_frame = self.overlay.show_frame(prepared_frame)
                if not result_overlay_show_frame:
                    return False
                result_overlay_check_exit = self.overlay.check_exit()
                if result_overlay_check_exit:
                    break
            return True
        except Exception as e:
            print(f"VisionEngine execution failed: {e}")
            return False
        finally:
            self.running = False
            


    
    def stop(self):
        if not self.running:
            return True
        self.running = False
        return True
        
    
    def is_running(self):
        return self.running
        