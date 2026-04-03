'''import cv2
import mediapipe as mp
import time
from arduino_bridge import ArduinoBridge

class HandGestureGameController:
    def __init__(self, arduino_port='COM5'):
        """Initialize gesture detection and Arduino communication"""
        
        # MediaPipe setup
        self.mp_hands = mp.solutions.hands
        self.hands = self.mp_hands.Hands(
            max_num_hands=1,
            min_detection_confidence=0.7,
            min_tracking_confidence=0.5
        )
        self.mp_draw = mp.solutions.drawing_utils
        
        # Arduino connection
        self.arduino = ArduinoBridge(arduino_port)
        
        # Camera setup (laptop webcam)
        self.cap = cv2.VideoCapture(0)
        
        if not self.cap.isOpened():
            print("❌ Cannot access laptop webcam!")
            exit()
        
        # Set webcam resolution
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        
        # Game state tracking
        self.last_gesture = None
        self.gesture_cooldown = 0
        self.game_score = 0
        
        print("✅ Hand Gesture Game Controller initialized!")
        print("📷 Using laptop webcam")
        print("🎮 Arduino game ready")
        self._print_controls()
    
    def _print_controls(self):
        """Print control instructions"""
        print("\n🎯 GESTURE CONTROLS:")
        print("✋ OPEN HAND (5 fingers) = JUMP")
        print("✊ CLOSED FIST (0 fingers) = START GAME") 
        print("✌️ PEACE SIGN (2 fingers) = RESET GAME")
        print("❌ Press 'q' to quit")
        print("-" * 50)
    
    def count_fingers(self, hand_landmarks):
        """Count extended fingers for gesture recognition"""
        tip_ids = [4, 8, 12, 16, 20]  # Thumb, Index, Middle, Ring, Pinky tips
        fingers = []
        
        # Thumb (special case - compare x coordinates)
        if hand_landmarks.landmark[tip_ids[0]].x > hand_landmarks.landmark[tip_ids[0] - 1].x:
            fingers.append(1)
        else:
            fingers.append(0)
        
        # Other fingers (compare y coordinates)
        for id in range(1, 5):
            if hand_landmarks.landmark[tip_ids[id]].y < hand_landmarks.landmark[tip_ids[id] - 2].y:
                fingers.append(1)
            else:
                fingers.append(0)
        
        return sum(fingers)
    
    def detect_gesture_command(self, finger_count):
        """Map finger count to Arduino game commands"""
        if finger_count == 5:      # Open hand ✋
            return 'JUMP'
        elif finger_count == 0:    # Closed fist ✊
            return 'START'
        elif finger_count == 2:    # Peace sign ✌️
            return 'RESET'
        else:
            return None
    
    def send_arduino_command(self, gesture_command):
        """Send gesture command to Arduino"""
        success = False
        
        if gesture_command == 'JUMP':
            success = self.arduino.send_jump()
        elif gesture_command == 'START':
            success = self.arduino.send_start()
        elif gesture_command == 'RESET':
            success = self.arduino.send_reset()
        
        if success:
            print(f"📤 Command sent: {gesture_command}")
            self.last_gesture = gesture_command
            self.gesture_cooldown = 15  # Prevent rapid firing
    
    def process_arduino_responses(self):
        """Process responses from Arduino"""
        response = self.arduino.get_arduino_response()
        if response:
            if "GAME_OVER" in response:
                # Extract final score from Arduino
                try:
                    score = response.split(":")[1]
                    self.game_score = int(score)
                    print(f"🏁 Game Over! Final Score: {self.game_score} seconds")
                except:
                    print("🏁 Game Over!")
            
            elif "GAME_STARTED" in response:
                print("🎮 Game Started on Arduino!")
                self.game_score = 0
            
            elif "ACK" in response:
                # Arduino acknowledged command
                pass
    
    def draw_game_info(self, frame, finger_count, gesture_command):
        """Draw game information on camera frame"""
        height, width = frame.shape[:2]
        
        # Draw finger count
        cv2.putText(frame, f'Fingers: {finger_count}', (10, 40), 
                   cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 255, 0), 3)
        
        # Draw current gesture command
        if gesture_command:
            if gesture_command == 'JUMP':
                cv2.putText(frame, 'JUMP!', (10, 80), 
                           cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 0, 255), 3)
            elif gesture_command == 'START':
                cv2.putText(frame, 'START GAME!', (10, 80), 
                           cv2.FONT_HERSHEY_SIMPLEX, 1.2, (255, 0, 0), 3)
            elif gesture_command == 'RESET':
                cv2.putText(frame, 'RESET!', (10, 80), 
                           cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 255, 255), 3)
        
        # Draw game score
        if self.game_score > 0:
            cv2.putText(frame, f'Last Score: {self.game_score}s', (10, height - 60), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 0), 2)
        
        # Draw cooldown indicator
        if self.gesture_cooldown > 0:
            cooldown_bar_width = int((self.gesture_cooldown / 15) * 200)
            cv2.rectangle(frame, (10, height - 30), (10 + cooldown_bar_width, height - 10), (0, 165, 255), -1)
            cv2.putText(frame, 'Cooldown', (220, height - 15), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 1)
        
        # Draw instructions
        cv2.putText(frame, 'Arduino Runner Game - Gesture Control', (10, height - 120), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        cv2.putText(frame, 'Open Hand=Jump | Fist=Start | Peace=Reset | Q=Quit', (10, height - 95), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        # Draw border to show webcam is active
        cv2.rectangle(frame, (0, 0), (width-1, height-1), (0, 255, 0), 3)
    
    def run(self):
        """Main gesture detection loop"""
        print("🚀 Starting gesture detection...")
        print("👋 Show your hand to the camera")
        
        try:
            while True:
                ret, frame = self.cap.read()
                if not ret:
                    print("❌ Failed to read from webcam")
                    break
                
                # Flip frame horizontally for mirror effect
                frame = cv2.flip(frame, 1)
                rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                
                # Process hand detection
                results = self.hands.process(rgb_frame)
                
                # Decrease cooldown
                if self.gesture_cooldown > 0:
                    self.gesture_cooldown -= 1
                
                # Process Arduino responses
                self.process_arduino_responses()
                
                finger_count = 0
                gesture_command = None
                
                if results.multi_hand_landmarks:
                    for hand_landmarks in results.multi_hand_landmarks:
                        # Draw hand landmarks
                        self.mp_draw.draw_landmarks(frame, hand_landmarks, self.mp_hands.HAND_CONNECTIONS)
                        
                        # Count fingers and detect gesture
                        finger_count = self.count_fingers(hand_landmarks)
                        gesture_command = self.detect_gesture_command(finger_count)
                        
                        # Send command to Arduino (with cooldown)
                        if (gesture_command and 
                            gesture_command != self.last_gesture and 
                            self.gesture_cooldown == 0):
                            
                            self.send_arduino_command(gesture_command)
                
                # Draw game information on frame
                self.draw_game_info(frame, finger_count, gesture_command)
                
                # Display frame
                cv2.imshow('🎮 Arduino Runner - Gesture Control', frame)
                
                # Exit on 'q' key
                if cv2.waitKey(1) & 0xFF == ord('q'):
                    break
        
        except KeyboardInterrupt:
            print("\n⚠️ Interrupted by user")
        
        except Exception as e:
            print(f"❌ Error: {e}")
        
        finally:
            self.cleanup()
    
    def cleanup(self):
        """Clean up resources"""
        print("🔄 Cleaning up...")
        self.cap.release()
        cv2.destroyAllWindows()
        self.arduino.close()
        print("✅ Gesture controller closed")

# Main execution
if __name__ == "__main__":
    print("🎮 ARDUINO RUNNER GAME - GESTURE CONTROL")
    print("=" * 50)
    
    # Initialize and run gesture controller
    try:
        # Change COM port as needed (COM3, COM4, etc.)
        controller = HandGestureGameController(arduino_port='COM5')
        controller.run()
        
    except Exception as e:
        print(f"❌ Failed to initialize: {e}")
        print("💡 Make sure:")
        print("   - Arduino is connected and uploaded with game code")
        print("   - Correct COM port is specified")
        print("   - opencv-python, mediapipe, pyserial are installed")'''
