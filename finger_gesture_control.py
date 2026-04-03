import cv2
import mediapipe as mp
import time
from collections import deque
from arduino_bridge import ArduinoBridge

class FingerGestureController:
    def __init__(self, arduino_port='COM5'):
        """Initialize finger-based gesture detection system"""
        
        # MediaPipe setup
        self.mp_hands = mp.solutions.hands
        self.hands = self.mp_hands.Hands(
            static_image_mode=False,
            max_num_hands=1,
            min_detection_confidence=0.8,
            min_tracking_confidence=0.7,
            model_complexity=1
        )
        self.mp_draw = mp.solutions.drawing_utils
        
        # Arduino connection
        self.arduino = ArduinoBridge(arduino_port)
        
        # Camera setup
        self.cap = cv2.VideoCapture(0)
        if not self.cap.isOpened():
            print("❌ Cannot access webcam!")
            exit()
        
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        self.cap.set(cv2.CAP_PROP_FPS, 30)
        
        # Finger detection smoothing
        self.finger_history = deque(maxlen=5)    # Store last 5 finger counts
        self.last_command = None
        self.last_command_time = 0
        self.command_cooldown = 0.8              # 800ms between commands
        
        # Game state tracking
        self.game_started = False
        self.no_hand_counter = 0                 # Counter for when no hand detected
        self.no_hand_threshold = 10              # Frames without hand before reset
        
        print("✅ Finger Gesture Controller initialized!")
        self._print_controls()
    
    def _print_controls(self):
        """Print finger control scheme"""
        print("\n🖖 FINGER CONTROLS:")
        print("✌️ TWO FINGERS (Peace Sign) = JUMP")
        print("👋 FIVE FINGERS (Open Hand) = START GAME")
        print("❌ NO FINGERS/NO HAND = RESET GAME")
        print("🚫 Press 'q' to quit")
        print("-" * 50)
    
    def detect_extended_fingers(self, hand_landmarks):
        """Enhanced finger detection for specific finger patterns"""
        if not hand_landmarks:
            return 0, []
        
        # Landmark indices for fingertips and joints
        tip_ids = [4, 8, 12, 16, 20]      # Thumb, Index, Middle, Ring, Pinky
        pip_ids = [3, 6, 10, 14, 18]     # PIP joints
        mcp_ids = [2, 5, 9, 13, 17]      # MCP joints
        
        extended_fingers = []
        finger_names = ['Thumb', 'Index', 'Middle', 'Ring', 'Pinky']
        
        for i in range(5):
            tip = hand_landmarks.landmark[tip_ids[i]]
            pip = hand_landmarks.landmark[pip_ids[i]]
            mcp = hand_landmarks.landmark[mcp_ids[i]]
            
            if i == 0:  # Thumb (special case)
                # Check if thumb tip is to the right of MCP (for right hand)
                if tip.x > mcp.x:
                    extended_fingers.append(finger_names[i])
            else:  # Other fingers
                # Check if fingertip is above PIP joint
                if tip.y < pip.y:
                    extended_fingers.append(finger_names[i])
        
        return len(extended_fingers), extended_fingers
    
    def analyze_finger_pattern(self, finger_count, extended_fingers):
        """Analyze specific finger patterns for game commands"""
        current_time = time.time()
        
        # Check cooldown period
        if current_time - self.last_command_time < self.command_cooldown:
            return None
        
        # Specific finger pattern recognition
        if finger_count == 2:
            # Check if it's specifically index and middle finger (peace sign)
            if 'Index' in extended_fingers and 'Middle' in extended_fingers:
                return 'JUMP'
            # Or thumb and index (pointing gesture)
            elif 'Thumb' in extended_fingers and 'Index' in extended_fingers:
                return 'JUMP'
        
        elif finger_count == 5:
            # All fingers extended (open hand)
            return 'START'
        
        elif finger_count == 0:
            # No fingers extended (closed fist or no hand)
            return 'RESET'
        
        return None
    
    def smooth_finger_detection(self, finger_count):
        """Apply smoothing to finger count detection"""
        self.finger_history.append(finger_count)
        
        if len(self.finger_history) >= 3:
            # Get most frequent count in recent history
            counts = list(self.finger_history)
            most_common = max(set(counts), key=counts.count)
            
            # Accept if it appears at least twice in last 3 frames
            if counts.count(most_common) >= 2:
                return most_common
        
        return finger_count
    
    def send_game_command(self, command):
        """Send command to Arduino with logging"""
        success = False
        current_time = time.time()
        
        if command and command != self.last_command:
            if command == 'JUMP':
                success = self.arduino.send_jump()
                print("🖖 Two fingers detected → JUMP command sent")
                
            elif command == 'START':
                success = self.arduino.send_start()
                self.game_started = True
                print("👋 Open hand detected → START command sent")
                
            elif command == 'RESET':
                success = self.arduino.send_reset()
                self.game_started = False
                print("❌ No fingers detected → RESET command sent")
            
            if success:
                self.last_command = command
                self.last_command_time = current_time
    
    def draw_finger_feedback(self, frame, finger_count, extended_fingers, command):
        """Draw detailed finger detection feedback"""
        h, w = frame.shape[:2]
        
        # Draw finger count
        cv2.putText(frame, f'Fingers: {finger_count}', (10, 40), 
                   cv2.FONT_HERSHEY_SIMPLEX, 1.2, (0, 255, 0), 3)
        
        # Draw extended finger names
        if extended_fingers:
            finger_text = ', '.join(extended_fingers)
            cv2.putText(frame, f'Extended: {finger_text}', (10, 80), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 0), 2)
        
        # Draw current command
        if command:
            command_colors = {
                'JUMP': (0, 0, 255),     # Red
                'START': (0, 255, 0),    # Green  
                'RESET': (255, 0, 0)     # Blue
            }
            color = command_colors.get(command, (255, 255, 255))
            cv2.putText(frame, f'COMMAND: {command}', (10, 120), 
                       cv2.FONT_HERSHEY_SIMPLEX, 1.3, color, 3)
        
        # Draw game status
        status = "GAME RUNNING" if self.game_started else "GAME STOPPED"
        status_color = (0, 255, 0) if self.game_started else (0, 0, 255)
        cv2.putText(frame, f'Status: {status}', (10, h - 60), 
                   cv2.FONT_HERSHEY_SIMPLEX, 0.8, status_color, 2)
        
        # Draw cooldown indicator
        cooldown_remaining = max(0, self.command_cooldown - (time.time() - self.last_command_time))
        if cooldown_remaining > 0:
            cooldown_bar = int((cooldown_remaining / self.command_cooldown) * 200)
            cv2.rectangle(frame, (10, h - 30), (10 + cooldown_bar, h - 10), (0, 165, 255), -1)
            cv2.putText(frame, f'Cooldown: {cooldown_remaining:.1f}s', (220, h - 15), 
                       cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        
        # Draw instructions
        cv2.putText(frame, 'Finger Controls: 2 Fingers=Jump | 5 Fingers=Start | 0 Fingers=Reset', 
                   (10, h - 100), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    
    def draw_finger_landmarks(self, frame, hand_landmarks, extended_fingers):
        """Draw hand landmarks with finger-specific highlighting"""
        if hand_landmarks:
            # Draw all landmarks
            self.mp_draw.draw_landmarks(frame, hand_landmarks, self.mp_hands.HAND_CONNECTIONS)
            
            # Highlight extended fingertips
            tip_ids = [4, 8, 12, 16, 20]
            finger_names = ['Thumb', 'Index', 'Middle', 'Ring', 'Pinky']
            
            h, w = frame.shape[:2]
            for i, (tip_id, finger_name) in enumerate(zip(tip_ids, finger_names)):
                landmark = hand_landmarks.landmark[tip_id]
                x = int(landmark.x * w)
                y = int(landmark.y * h)
                
                # Highlight if finger is extended
                if finger_name in extended_fingers:
                    cv2.circle(frame, (x, y), 15, (0, 255, 0), -1)  # Green circle
                    cv2.putText(frame, finger_name[:3], (x-20, y-20), 
                               cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 2)
                else:
                    cv2.circle(frame, (x, y), 10, (0, 0, 255), -1)  # Red circle
    
    def run_finger_detection(self):
        """Main finger detection loop"""
        print("🚀 Starting finger-based gesture detection...")
        print("🖖 Show specific finger patterns to control the game")
        
        try:
            while True:
                ret, frame = self.cap.read()
                if not ret:
                    print("❌ Failed to read from webcam")
                    break
                
                # Flip frame for mirror effect
                frame = cv2.flip(frame, 1)
                rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                
                # Process hand detection
                results = self.hands.process(rgb_frame)
                
                finger_count = 0
                extended_fingers = []
                command = None
                hand_detected = False
                
                if results.multi_hand_landmarks:
                    hand_detected = True
                    self.no_hand_counter = 0  # Reset counter
                    
                    for hand_landmarks in results.multi_hand_landmarks:
                        # Detect extended fingers
                        raw_count, raw_fingers = self.detect_extended_fingers(hand_landmarks)
                        finger_count = self.smooth_finger_detection(raw_count)
                        extended_fingers = raw_fingers
                        
                        # Analyze fin9ger pattern for commands
                        command = self.analyze_finger_pattern(finger_count, extended_fingers)
                        
                        # Draw enhanced landmarks
                        self.draw_finger_landmarks(frame, hand_landmarks, extended_fingers)
                        
                        break  # Only process first hand
                else:
                    # No hand detected
                    self.no_hand_counter += 1
                    
                    # Auto-reset after no hand for specified frames
                    if self.no_hand_counter >= self.no_hand_threshold:
                        if self.game_started:  # Only reset if game was running
                            command = 'RESET'
                            self.no_hand_counter = 0  # Reset counter after sending command
                
                # Send command to Arduino
                if command:
                    self.send_game_command(command)
                
                # Process Arduino responses
                response = self.arduino.get_arduino_response()
                if response:
                    if "GAME_OVER" in response:
                        print(f"🏁 Game Over! {response}")
                        self.game_started = False
                    elif "GAME_STARTED" in response:
                        print("🎮 Game started on Arduino!")
                        self.game_started = True
                
                # Draw comprehensive feedback
                self.draw_finger_feedback(frame, finger_count, extended_fingers, command)
                
                # Show no hand warning
                if not hand_detected:
                    cv2.putText(frame, f'No Hand Detected ({self.no_hand_counter}/{self.no_hand_threshold})', 
                               (10, 160), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
                
                # Display frame
                cv2.imshow('🖖 Arduino Runner - Finger Control', frame)
                
                # Exit on 'q'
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
        print("✅ Finger controller closed")

# Main execution
if __name__ == "__main__":
    print("🖖 ARDUINO RUNNER - FINGER GESTURE CONTROL")
    print("=" * 60)
    
    try:
        # Initialize finger gesture controller
        controller = FingerGestureController('COM5')  # Change COM port as needed
        controller.run_finger_detection()
        
    except Exception as e:
        print(f"❌ Failed to initialize: {e}")
        print("💡 Make sure Arduino is connected and bridge file exists")
