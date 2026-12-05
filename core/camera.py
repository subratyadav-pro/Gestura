"""Webcam management."""
import cv2
from core.base_module import BaseModule

class CameraModule(BaseModule):
    def __init__(self):
        self.camera  = None

    def initialize(self):
        return  self.open()
        
    
    def cleanup(self) :
        return self.release()
        
    def open(self):
        if self.is_opened():
            return True
        else:
            
            self.camera = cv2.VideoCapture(0)
            if not self.is_opened():
                print("Camera is not opened ,")
                self.release()
                return False
            return True
                


    def read(self):
        if self.camera is None:
            return False
        ret , frame = self.camera.read()
        return ret, frame

    def release(self):
        if self.camera is None:
            return False
        self.camera.release()
        self.camera = None
               
        return True
    
    def is_opened(self):
        if self.camera is None :
            return False
        else:
            if not self.camera.isOpened():
                return False
        return True