"""Filtering and smoothing for cursor movement."""
import cv2

class KalmanSmoother:
    def __init__(self):
        self.kalman = cv2.KalmanFilter(4, 2)
        
    