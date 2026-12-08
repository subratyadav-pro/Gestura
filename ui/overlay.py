"""On-screen status overlay supporting legacy and buffered rendering."""

import mediapipe as mp
import cv2

from core.base_module import BaseModule
from core.frame_buffer import LatestFrameBuffer


class ScreenStatus(BaseModule):

    def __init__(self, frame_buffer: LatestFrameBuffer | None = None) -> None:
        if frame_buffer is not None and not isinstance(frame_buffer, LatestFrameBuffer):
            raise TypeError("Invalid frame buffer")

        self.mp_hands = mp.solutions.hands
        self.draw = mp.solutions.drawing_utils
        self.window_name = "Gestura"
        self.window_initialized = False
        self._frame_buffer = frame_buffer


    def initialize(self) -> bool:
        if self.window_initialized:
            return True

        if self._frame_buffer is None:
            cv2.namedWindow(self.window_name, cv2.WINDOW_NORMAL)

        self.window_initialized = True
        return True


    def show_frame(self, frame) -> bool:
        if not self.window_initialized:
            return False

        if self._frame_buffer is not None:
            self._frame_buffer.publish(frame)
        else:
            cv2.imshow(self.window_name, frame)

        return True


    def check_exit(self) -> bool:
        if not self.window_initialized:
            return False

        if self._frame_buffer is not None:
            return False

        return cv2.waitKey(1) & 0xFF in (ord("q"), ord("Q"))


    def cleanup(self) -> bool:
        if not self.window_initialized:
            return True

        if self._frame_buffer is not None:
            self._frame_buffer.clear()
        else:
            cv2.destroyWindow(self.window_name)

        self.window_initialized = False
        return True


    def is_buffered(self) -> bool:
        return self._frame_buffer is not None


    def draw_hand(self, frame, hand_landmarks) -> None:
        h, w = frame.shape[:2]

        self.draw.draw_landmarks(
            image=frame,
            landmark_list=hand_landmarks,
            connections=self.mp_hands.HAND_CONNECTIONS,
            landmark_drawing_spec=None,
            connection_drawing_spec=self.draw.DrawingSpec(color=(200, 200, 200), thickness=2)
        )

        index_tip = hand_landmarks.landmark[8]

        cv2.circle(frame, (int(index_tip.x * w), int(index_tip.y * h)), thickness=2, radius=20, color=(0, 255, 255))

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
            else:
                continue

            cv2.circle(frame, (cx, cy), 6, color, cv2.FILLED)