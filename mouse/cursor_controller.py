"""Cursor movement control."""

import pyautogui
from utils.system import get_screen_size

class CursorMovement:
        
    def __init__(self):
        self.screen_width , self.screen_height = get_screen_size()
                
    def calculate_mouse_position(self, index):
        
        x = int(index.x * self.screen_width)
        y = int(index.y * self.screen_height)

        return x, y
    
    def move_mouse(self,x,y):
        x = max(0, min(x, self.screen_width -1))
        y = max(0, min(y, self.screen_height-1))

        pyautogui.moveTo(x, y)
        