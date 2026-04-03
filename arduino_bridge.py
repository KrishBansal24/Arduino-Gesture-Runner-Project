import serial
import time
import threading
from queue import Queue

class ArduinoBridge:
    def __init__(self, port='COM5', baud_rate=9600):
        """Initialize Arduino serial connection"""
        try:
            self.arduino = serial.Serial(port, baud_rate, timeout=1)
            time.sleep(2)  # Wait for Arduino to initialize
            print(f"✅ Arduino connected on {port}")
            
            # Thread-safe queues for communication
            self.command_queue = Queue()
            self.response_queue = Queue()
            
            # Start communication thread
            self.running = True
            self.comm_thread = threading.Thread(target=self._communication_loop)
            self.comm_thread.daemon = True
            self.comm_thread.start()
            
        except Exception as e:
            print(f"❌ Arduino connection failed: {e}")
            self.arduino = None
    
    def _communication_loop(self):
        """Background thread for Arduino communication"""
        while self.running and self.arduino:
            try:
                # Send commands from queue
                if not self.command_queue.empty():
                    command = self.command_queue.get()
                    self.arduino.write(command.encode())
                    print(f"📤 Sent to Arduino: {command}")
                
                # Read responses from Arduino
                if self.arduino.in_waiting > 0:
                    response = self.arduino.readline().decode().strip()
                    if response:
                        self.response_queue.put(response)
                        print(f"📥 Arduino says: {response}")
                
                time.sleep(0.01)  # Small delay to prevent CPU overload
                
            except Exception as e:
                print(f"❌ Communication error: {e}")
                break
    
    def send_jump(self):
        """Send jump command to Arduino"""
        if self.arduino:
            self.command_queue.put('J')
            return True
        return False
    
    def send_start(self):
        """Send start game command to Arduino"""
        if self.arduino:
            self.command_queue.put('S')
            return True
        return False
    
    def send_reset(self):
        """Send reset command to Arduino"""
        if self.arduino:
            self.command_queue.put('R')
            return True
        return False
    
    def get_arduino_response(self):
        """Get latest response from Arduino"""
        if not self.response_queue.empty():
            return self.response_queue.get()
        return None
    
    def close(self):
        """Close Arduino connection"""
        self.running = False
        if self.arduino:
            self.arduino.close()
            print("🔄 Arduino connection closed")

# Usage example for your gesture detection file
if __name__ == "__main__":
    # Test the bridge
    bridge = ArduinoBridge('COM5')  # Change COM port as needed
    
    print("Testing Arduino Bridge...")
    print("Commands: j=jump, s=start, r=reset, q=quit")
    
    try:
        while True:
            command = input("Enter command: ").lower()
            
            if command == 'j':
                bridge.send_jump()
            elif command == 's':
                bridge.send_start()
            elif command == 'r':
                bridge.send_reset()
            elif command == 'q':
                break
            
            # Check for Arduino responses
            response = bridge.get_arduino_response()
            if response:
                print(f"Arduino response: {response}")
            
            time.sleep(0.1)
            
    except KeyboardInterrupt:
        pass
    finally:
        bridge.close()
