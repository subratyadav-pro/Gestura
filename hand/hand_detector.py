"""Hand detection."""
from core.base_module import BaseModule
import mediapipe as mp
import cv2


class HandDetector(BaseModule):
    def __init__(self):
        self.hands = None
        self.result = None
        self.frame = None
    

    def initialize(self):
        if self.hands is not None:
            return True
        
        self.mp_hands = mp.solutions.hands 
        self.mp_drawing = mp.solutions.drawing_utils
        self.hands = self.mp_hands.Hands(static_image_mode = False, max_num_hands =2, min_detection_confidence = 0.7, min_tracking_confidence = 0.5)
        
        return True
        

        
        
    def detect(self, frame):
        self.frame = frame
        self.frame = cv2.cvtColor(self.frame, cv2.COLOR_BGR2RGB)
        self.result = self.hands.process(self.frame)
        
        
        

        
    def get_result(self):
        return self.result
        
    def close (self):
        if self.hands is not None:
            self.hands.close()
        self.hands = None
        
    def cleanup(self):
        self.close()
        self.result = None
        self.frame = None
        