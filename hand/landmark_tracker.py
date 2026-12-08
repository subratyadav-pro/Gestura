"""Hand landmark tracking."""

class LandmarkTracker :
    
    def get_hand_position(self,result, i, hand_landmarks):
            hands = result.multi_handedness[i].classification[0].label
            index = hand_landmarks.landmark[8]

            return hands, index