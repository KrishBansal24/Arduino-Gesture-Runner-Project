# Arduino Gesture Runner Project

A real-time gesture-controlled runner game built with Arduino + Python Computer Vision.

This project combines:
- An Arduino LCD runner game with obstacle generation, sound feedback, and scoring.
- A Python gesture controller using MediaPipe hand tracking from a laptop webcam.
- Serial communication between Python and Arduino for low-latency game control.

## Achievement

Our team won 2nd Prize in LogicX at BPIT (Bhagwan Parshuram Institute of Technology) with this project.

## Project Structure

- arduino_gesture_runner.ino
  - Main Arduino game code (LCD runner, obstacles, sounds, score handling, serial command handling).
- arduino_bridge.py
  - Python serial bridge with thread-safe command/response queues.
- finger_gesture_control.py
  - Main gesture controller (recommended): robust finger-pattern detection + command cooldown + visual feedback.
- gesture_game_control.py
  - Earlier/alternate gesture controller version kept for reference.

## How It Works

1. Python reads webcam frames using OpenCV.
2. MediaPipe detects hand landmarks.
3. Finger patterns are converted into game commands.
4. Commands are sent over serial to Arduino:
   - J = Jump
   - S = Start
   - R = Reset
5. Arduino updates the game state and sends responses back:
   - ACK_JUMP / ACK_START / ACK_RESET
   - GAME_STARTED
   - GAME_OVER:<score>

## Hardware Requirements

- Arduino board (UNO/Nano compatible with sketch)
- 16x2 I2C LCD (address used: 0x27)
- Buzzer (PIN 8)
- PWM LED (PIN 9)
- Joystick button input (PIN 2, INPUT_PULLUP)
- Jumper wires and breadboard
- USB cable for Arduino-PC serial connection
- Laptop webcam

## Pin Mapping (from sketch)

- BUZZER_PIN: 8
- LED_PWM_PIN: 9
- JOY_BTN_PIN: 2
- Autostartpin: 1
- PIN_READWRITE: 10
- PIN_CONTRAST: 12

## Software Requirements

- Arduino IDE
- Python 3.8+
- Required Python packages:
  - opencv-python
  - mediapipe
  - pyserial

Install Python dependencies:

pip install opencv-python mediapipe pyserial

## Setup and Run

1. Upload Arduino sketch
- Open arduino_gesture_runner.ino in Arduino IDE.
- Select your board and COM port.
- Upload the sketch.

2. Verify serial port in Python files
- Default port is COM5 in both Python controllers.
- If your board appears on a different port (for example COM3), update it in:
  - arduino_bridge.py (usage example section)
  - finger_gesture_control.py (controller initialization)

3. Start gesture control
- Run the main controller:

python finger_gesture_control.py

4. Use gestures in front of webcam
- Two fingers (peace sign / index+middle): Jump
- Five fingers (open hand): Start game
- No hand for consecutive frames: Reset game
- Press q to quit

## Gameplay Notes

- The Arduino game runs at roughly 10 FPS (delay(100)).
- Obstacles are randomly generated on upper/lower terrain.
- Game over sends final score to Python and updates best score on LCD.
- Joystick button can also control start/jump as backup input.

## Troubleshooting

- Webcam not opening:
  - Ensure no other app is using the camera.
- Arduino connection failed:
  - Confirm COM port and close Serial Monitor if open.
- No commands reaching Arduino:
  - Match baud rate (9600) in both Arduino and Python.
- Gesture mis-detection:
  - Improve lighting and keep one hand clearly visible.

## Future Improvements

- Left/right hand awareness for better thumb detection.
- Config file for COM port and gesture mappings.
- Logging and replay of gesture-command timelines.
- Packaging Python app as a desktop executable.

## Credits

Built by the BPIT LogicX team behind Arduino Gesture Runner.
