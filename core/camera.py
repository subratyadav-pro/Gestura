"""Webcam management."""
import cv2

class CameraModule:
    def __init__(self):
        self.camera  = None

    def open(self):
        self.camera = cv2.VideoCapture(0)
        if not self.camera.isOpened():
            print("Camera is not opened , it is used by other app")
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