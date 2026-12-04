import serial
import time
import json
import os
import subprocess

# specific to config
SERIAL_PORT = '/dev/ttyUSB0'
BAUD_RATE = 115200

def setup_serial():
    try:
        ser = serial.Serial(SERIAL_PORT, BAUD_RATE, timeout=2)
        print(f"[SUCCESS] Connected to {SERIAL_PORT}")
        return ser
    except Exception as e:
        print(f"[ERROR] Could not connect to {SERIAL_PORT}: {e}")
        return None

def send_command(ser, cmd_dict):
    msg = json.dumps(cmd_dict) + "\n"
    ser.write(msg.encode('utf-8'))
    print(f"Sent: {msg.strip()}")
    time.sleep(0.5)
    while ser.in_waiting:
        raw_line = ser.readline()
        line = raw_line.decode('utf-8', errors='replace').strip()
        print(f"Received: {line}")

def test_motors(ser):
    print("\n--- Motor Test ---")
    print("WARNING: Robot may move! clear the area.")
    input("Press Enter to continue...")

    print("Moving Forward...")
    send_command(ser, {"cmd": "MOVE", "dir": "F", "speed": 100})
    time.sleep(1)

    print("Stopping...")
    send_command(ser, {"cmd": "STOP"})
    time.sleep(1)

    print("Moving Backward...")
    send_command(ser, {"cmd": "MOVE", "dir": "B", "speed": 100})
    time.sleep(1)

    print("Stopping...")
    send_command(ser, {"cmd": "STOP"})
    time.sleep(1)

    print("Moving Left...")
    send_command(ser, {"cmd": "MOVE", "dir": "L", "speed": 100})
    time.sleep(1)

    print("Stopping...")
    send_command(ser, {"cmd": "STOP"})
    time.sleep(1)

    print("Moving Right...")
    send_command(ser, {"cmd": "MOVE", "dir": "R", "speed": 100})
    time.sleep(1)

    print("Stopping...")
    send_command(ser, {"cmd": "STOP"})

def test_arm(ser):
    print("\n--- Arm Test ---")
    print("Testing Pre-Pick Sequence at (10, 10)...")
    send_command(ser, {"cmd": "PRE_PICK", "x": 10, "y": 10})
    time.sleep(3) # Wait for animation

    print("Testing Grip Sequence at (10, 10)...")
    send_command(ser, {"cmd": "GRIP", "x": 10, "y": 10})
    time.sleep(3) # Wait for animation

    print("Testing Drop Sequence for PLASTIC...")
    send_command(ser, {"cmd": "DROP", "type": "PLASTIC"})
    time.sleep(2)

    print("Testing Drop Sequence for PAPER...")
    send_command(ser, {"cmd": "DROP", "type": "PAPER"})

def test_bin_servo(ser):
    print("\n--- Bin Servo Test (0°, 90°, 180°) ---")
    print("Testing 90 degrees (Closed state)...")
    send_command(ser, {"cmd": "BIN", "type": "PLASTIC", "action": "CLOSE"})
    time.sleep(1)

    print("Testing 0 degrees (Opening Plastic Lid)...")
    send_command(ser, {"cmd": "BIN", "type": "PLASTIC", "action": "OPEN"})
    time.sleep(2)

    print("Returning to 90 degrees (Closed state)...")
    send_command(ser, {"cmd": "BIN", "type": "PLASTIC", "action": "CLOSE"})
    time.sleep(1)

    print("Testing 180 degrees (Opening Paper Lid)...")
    send_command(ser, {"cmd": "BIN", "type": "PAPER", "action": "OPEN"})
    time.sleep(2)

    print("Returning to 90 degrees (Closed state)...")
    send_command(ser, {"cmd": "BIN", "type": "PAPER", "action": "CLOSE"})
    time.sleep(1)

def test_camera():
    print("\n--- Camera Test ---")
    try:
        # Try libcamera (newer OS) or raspistill (legacy)
        ret = subprocess.call("which libcamera-still", shell=True, stdout=subprocess.DEVNULL)
        if ret == 0:
            cmd = "libcamera-still -o test_image.jpg --immediate"
        else:
            cmd = "raspistill -o test_image.jpg"

        print(f"Running: {cmd}")
        result = subprocess.call(cmd, shell=True)
        if result == 0:
            print("[SUCCESS] Image captured: test_image.jpg")
        else:
            print("[ERROR] Camera command failed.")
    except Exception as e:
        print(f"[ERROR] Camera test exception: {e}")

def main():
    ser = setup_serial()

    while True:
        print("\n=== WasteBot Hardware Test Menu ===")
        print("1. Test Motors")
        print("2. Test Arm")
        print("3. Test Bin Servo")
        print("4. Test Camera")
        print("5. Exit")

        choice = input("Select option (1-5): ")

        if choice == '1':
            if ser: test_motors(ser)
            else: print("Serial not connected.")
        elif choice == '2':
            if ser: test_arm(ser)
            else: print("Serial not connected.")
        elif choice == '3':
            if ser: test_bin_servo(ser)
            else: print("Serial not connected.")
        elif choice == '4':
            test_camera()
        elif choice == '5':
            if ser: ser.close()
            break
        else:
            print("Invalid choice.")

if __name__ == "__main__":
    main()
