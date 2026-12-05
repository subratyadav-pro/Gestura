"""Camera-frame preprocessing."""
import cv2
from app.mode import GesturaMode



class FrameProcessor:
    def __init__(self, mode, hand_detector, landmark_tracker, cursor_controller, overlay) :
        self.hand_detector = hand_detector
        self.landmark_tracker = landmark_tracker
        self.cursor_controller = cursor_controller
        self.overlay = overlay
        self.mode = mode
        
        
        
    def prepare_frame(self, frame):
        if frame is None or frame.size == 0:
            raise ValueError("Frame doesnot contain any images ")
        frame = cv2.flip(frame, 1)
        return frame


    def process_hand(self, frame):
        self.hand_detector.detect(frame)
        result = self.hand_detector.get_result()
        if result is None or not result.multi_hand_landmarks:
            return frame
        for i , hand_landmarks in enumerate(result.multi_hand_landmarks):
            hands, index = self.landmark_tracker.get_hand_position(result, i, hand_landmarks)
            if self.mode is  GesturaMode.VIRTUAL_MOUSE:
                if i == 0:
                    x, y = self.cursor_controller.calculate_mouse_position(index)
                    self.cursor_controller.move_mouse(x,y)
            self.overlay.draw_hand(frame, hand_landmarks)
        return frame
            
                
            

        
    def process_frame(self, frame):
        prepared_frame = self.prepare_frame(frame)
        if self.mode in (
            GesturaMode.VIRTUAL_MOUSE ,
            GesturaMode.HAND_GESTURE,
            GesturaMode.GESTURE_COMMAND,
            GesturaMode.COMBINED
            ):
            
            prepared_frame = self.process_hand(prepared_frame)
        return prepared_frame
    
     