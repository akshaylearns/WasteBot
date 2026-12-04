"""
diag_serial.py - Standalone ESP32 Serial Diagnostic
=====================================================
Bypasses all app logic to directly test the UART link.
Run this script ON THE PI to confirm:
  1. The ESP32 is reachable on /dev/ttyUSB0
  2. The BIN command triggers a servo response (ACK received)
  3. STOP command works

Usage:  python3 diag_serial.py
"""

import serial
import json
import time
import sys

PORT = "/dev/ttyUSB0"
BAUD = 115200

def send_cmd(ser, cmd_dict):
    msg = json.dumps(cmd_dict) + "\n"
    print(f"  TX --> ESP: {msg.strip()}")
    ser.write(msg.encode('utf-8'))
    ser.flush()

def read_response(ser, timeout=3.0):
    """Read lines from ESP for `timeout` seconds and print them."""
    deadline = time.time() + timeout
    got_any = False
    while time.time() < deadline:
        if ser.in_waiting:
            line = ser.readline().decode('utf-8', errors='ignore').strip()
            if line:
                print(f"  RX <-- ESP: {line}")
                got_any = True
        else:
            time.sleep(0.05)
    if not got_any:
        print("  [WARNING] No response received from ESP32 within timeout!")
    return got_any

def main():
    print(f"\n=== WasteBot Serial Diagnostic ===")
    print(f"Opening {PORT} at {BAUD} baud...")

    try:
        ser = serial.Serial(PORT, BAUD, timeout=1)
    except serial.SerialException as e:
        print(f"\n[ERROR] Cannot open {PORT}: {e}")
        print("Possible fixes:")
        print("  - Check: ls /dev/ttyUSB* or ls /dev/ttyACM*")
        print("  - Try:   sudo chmod 666 /dev/ttyUSB0")
        print("  - Or change PORT in this script to /dev/ttyACM0")
        sys.exit(1)

    print(f"Port opened. Waiting 2s for ESP32 to boot/send INIT...")
    time.sleep(2)

    # Read any startup message (INIT, etc.)
    print("\n[Step 1] Reading ESP32 startup message:")
    read_response(ser, timeout=2.0)

    # Test STOP
    print("\n[Step 2] Sending STOP command:")
    send_cmd(ser, {"cmd": "STOP"})
    read_response(ser, timeout=2.0)

    # Test BIN PLASTIC OPEN
    print("\n[Step 3] Sending BIN OPEN (PLASTIC) - servo should physically move:")
    send_cmd(ser, {"cmd": "BIN", "type": "PLASTIC", "action": "OPEN"})
    read_response(ser, timeout=3.0)

    print("\nWaiting 3 seconds (servo hold time)...")
    time.sleep(3)

    # Test BIN PLASTIC CLOSE
    print("\n[Step 4] Sending BIN CLOSE (PLASTIC) - servo should return:")
    send_cmd(ser, {"cmd": "BIN", "type": "PLASTIC", "action": "CLOSE"})
    read_response(ser, timeout=3.0)

    # Test BIN PAPER OPEN
    print("\n[Step 5] Sending BIN OPEN (PAPER) - servo should move to 180deg:")
    send_cmd(ser, {"cmd": "BIN", "type": "PAPER", "action": "OPEN"})
    read_response(ser, timeout=3.0)

    time.sleep(2)
    send_cmd(ser, {"cmd": "BIN", "type": "PAPER", "action": "CLOSE"})
    read_response(ser, timeout=2.0)

    ser.close()
    print("\n=== Diagnostic Complete ===")
    print("If you saw NO 'RX <-- ESP' lines: ESP32 is not responding (firmware/wiring issue)")
    print("If servo did NOT move but ACK received: Hardware/power issue with servo on pin 18")
    print("If servo moved: Serial link is OK - issue was in the app code (now fixed)")

if __name__ == "__main__":
    main()
