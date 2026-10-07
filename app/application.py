"""Main application controller."""
from app import lifecycle, module_loader
import  app.application_state 
from core import camera
import cv2
import pyautogui
import ctypes
class GesturaApplication:
    
    def __init__(self, mode):
        self.mode = mode
        self.lifecycle_manager= lifecycle.ApplicationLifecycle()
        
        self.module_manager = module_loader.ModuleLoader()
        self.modules = {}
        self.running = False
        
        
    def initialize(self):
        if (app.application_state.current_state == app.application_state.ApplicationState.LOADING ):
            print("Gestura is in loading state ....")
        else:
            print("This action cannot be done")
            return False
        print("Wait for making some prep...")
        require_module = self.module_manager.get_required_modules(self.mode)
        loadModule = self.module_manager.load_modules(require_module)
        if loadModule is not None:
            print("Success ")
        else:
            print("Fail")
            return False
        self.modules = loadModule
        
        return True
        
   
    def start(self):
        print("Gestura is starting its loading phase ....")
        Result = self.lifecycle_manager.start()
        if Result is False:
            print("failed to load gesture. ")
            return False
        
        
        
        init_res = self.initialize()
        if (init_res):
            print("Success , go forward")
            
        
        else:
            print("Failed,  exit ")
            app.application_state.set_state(app.application_state.ApplicationState.CLOSED)
            return False
        
        app.application_state.set_state(app.application_state.ApplicationState.ACTIVE)
        print(f"State is {app.application_state.current_state}")
        self.run()
        return True
    def get_screen_size(self):
        ctypes.windll.user32.SetProcessDPIAware()
        self.screen_width = ctypes.windll.user32.GetSystemMetrics(0)
        self.screen_height = ctypes.windll.user32.GetSystemMetrics(1)
    def get_hand_position(self, i, hand_landmarks):
        self.hands = self.result.multi_handedness[i].classification[0].label
        self.index = hand_landmarks.landmark[8]

        return self.hands, self.index
    def calculate_mouse_position(self):
        self.targetx = int(self.index.x * self.screen_width)
        self.targety = int(self.index.y * self.screen_height)

        return self.targetx, self.targety
    def move_mouse(self):
        pyautogui.moveTo(self.targetx, self.targety)
        
    def draw_hand(self, frame, hand_landmarks, h, w):
        self.draw.draw_landmarks(
            image=frame,
            landmark_list=hand_landmarks,
            connections=self.modules.get("hand").mp_hands.HAND_CONNECTIONS,
            landmark_drawing_spec=None,
            connection_drawing_spec=self.draw.DrawingSpec(
                color=(200, 200, 200),
                thickness=2
            )
        )

        index_tip = hand_landmarks.landmark[8]

        cv2.circle(
            frame,
            (int(index_tip.x * w), int(index_tip.y * h)),
            thickness=2,
            radius=20,
            color=(0, 255, 255)
        )

        for idx, lm in enumerate(hand_landmarks.landmark):
            cx, cy = int(lm.x * w), int(lm.y * h)

            if idx == 0:
                color = (255, 255, 255)
            elif 1 <= idx <= 4:
                color = (0, 0, 255)
            elif 5 <= idx <= 8:
                color = (0, 255, 255)
            elif 9 <= idx <= 12:
                color = (0, 255, 0)
            elif 13 <= idx <= 16:
                color = (255, 0, 255)
            elif 17 <= idx <= 20:
                color = (255, 0, 0)

            cv2.circle(frame, (cx, cy), 6, color, cv2.FILLED)  
   
   
    def run(self):
        status = app.application_state.get_state()

        if status != app.application_state.ApplicationState.ACTIVE:
            return 0

        self.running = True

        cam = self.modules["camera"]

        self.get_screen_size()

        while True:
            ret, frame = cam.read()

            if ret is False:
                return 0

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

            cv2.namedWindow("My Window", cv2.WINDOW_NORMAL)
            cv2.imshow("My Window", frame)

            if cv2.waitKey(1) & 0xFF in [ord("q"), ord("Q")]:
                break