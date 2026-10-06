import cv2
import mediapipe as mp
import pyautogui
import time
import math
import warnings

warnings.filterwarnings("ignore", category=UserWarning, module="google.protobuf")

# ---------------- SETTINGS ----------------
MODE = "taskbar"        # "taskbar" = Win+N opens Nth taskbar app (fixed positions)
                        # "recent"  = Alt+Tab N times (Nth most recently used window)
HOLD_TIME = 0.6         # hold the finger count this long to confirm it
MIN_FIST_TIME = 0.15    # seconds the fist must be held to arm the gesture
FIST_TIMEOUT = 3.0      # show your fingers within this time after the fist
COOLDOWN_TIME = 1.5     # seconds after a switch before another is allowed
SETTLE_TIME = 0.4       # wait for Windows to finish switching
THUMB_COUNTS = True     # count the thumb as a finger (needed for 5)
SHOW_PREVIEW = True     # set False after tuning (preview is also a window!)
CAM_INDEX = 0
BRIGHTEN = False        # set True only if the image is very dark
# ------------------------------------------

pyautogui.PAUSE = 0
pyautogui.FAILSAFE = True  # move mouse to a screen corner to abort

mp_hands = mp.solutions.hands
hands = mp_hands.Hands(
    max_num_hands=1,
    model_complexity=1,
    min_detection_confidence=0.4,
    min_tracking_confidence=0.4,
)
mp_draw = mp.solutions.drawing_utils
clahe = cv2.createCLAHE(clipLimit=3.0, tileGridSize=(8, 8))


def enhance(frame):
    lab = cv2.cvtColor(frame, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    out = cv2.cvtColor(cv2.merge((clahe.apply(l), a, b)), cv2.COLOR_LAB2BGR)
    if cv2.mean(cv2.cvtColor(out, cv2.COLOR_BGR2GRAY))[0] < 90:
        out = cv2.convertScaleAbs(out, alpha=1.2, beta=40)
    return out


def dist(lm, a, b):
    return math.hypot(lm[a].x - lm[b].x, lm[a].y - lm[b].y)


def count_fingers(lm):
    """Returns (total_fingers, four_finger_count). Works at any hand rotation:
    a finger is 'up' when its tip is farther from the wrist than its middle joint."""
    four = 0
    for tip, pip in zip([8, 12, 16, 20], [6, 10, 14, 18]):
        if dist(lm, tip, 0) > dist(lm, pip, 0) * 1.15:
            four += 1

    thumb = 0
    if THUMB_COUNTS and dist(lm, 4, 17) > dist(lm, 3, 17) * 1.1:
        thumb = 1

    return four + thumb, four


def switch_to(n):
    if MODE == "taskbar":
        pyautogui.hotkey("win", str(n))
    else:
        pyautogui.keyDown("alt")
        time.sleep(0.05)
        for _ in range(n):
            pyautogui.press("tab")
            time.sleep(0.12)
        pyautogui.keyUp("alt")
    time.sleep(SETTLE_TIME)


cap = cv2.VideoCapture(CAM_INDEX)
print("Make a fist, then open your hand showing N fingers (1-5) and hold briefly.")
print("Press 'q' in the preview window (or Ctrl+C) to quit.")

fist_start = None
armed_time = None       # when the fist was confirmed
cand = None             # finger count currently being held
cand_start = None
last_switch = 0

try:
    while cap.isOpened():
        success, frame = cap.read()
        if not success:
            continue

        frame = cv2.flip(frame, 1)
        if BRIGHTEN:
            frame = enhance(frame)

        result = hands.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        now = time.time()
        status = "No hand"
        n = None

        if (now - last_switch) < COOLDOWN_TIME:
            fist_start = armed_time = cand = cand_start = None
            status = "Cooldown..."

        elif result.multi_hand_landmarks:
            hand = result.multi_hand_landmarks[0]
            mp_draw.draw_landmarks(frame, hand, mp_hands.HAND_CONNECTIONS)
            n, four = count_fingers(hand.landmark)

            armed = armed_time is not None and (now - armed_time) <= FIST_TIMEOUT

            if four == 0:
                # Fist
                cand = cand_start = None
                if fist_start is None:
                    fist_start = now
                if now - fist_start >= MIN_FIST_TIME:
                    armed_time = now
                    status = "FIST (armed) - now show fingers"
                else:
                    status = "FIST"

            elif armed and n >= 1:
                fist_start = None
                if n == cand:
                    held = now - cand_start
                    status = f"{n} finger(s) - hold... {held:.1f}/{HOLD_TIME}s"
                    if held >= HOLD_TIME:
                        print(f"Switching to window {n}")
                        switch_to(n)
                        last_switch = time.time()
                        armed_time = cand = cand_start = None
                        status = f"SWITCHED to {n}!"
                else:
                    cand, cand_start = n, now
                    status = f"{n} finger(s)..."
            else:
                fist_start = None
                cand = cand_start = None
                status = f"{n} finger(s) (make a fist first)"
        else:
            fist_start = None
            cand = cand_start = None   # keep armed_time so brief detection loss doesn't cancel

        if armed_time and (now - armed_time) > FIST_TIMEOUT:
            armed_time = None

        if SHOW_PREVIEW:
            cv2.putText(frame, status, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 255, 0), 2)
            if n is not None:
                cv2.putText(frame, f"fingers: {n}", (10, 60),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 200, 255), 2)
            cv2.imshow("Fist-Open Window Selector", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
        else:
            time.sleep(0.01)

except KeyboardInterrupt:
    pass

cap.release()
cv2.destroyAllWindows()