import socket
import json
import time
import argparse
import sys

def test_connection(host='127.0.0.1', port=5000):
    print("==========================================")
    print("   WASTEBOT APP CONNECTION TESTER")
    print("==========================================")
    print(f"Attempting to connect to {host}:{port}...")

    try:
        # Create TCP socket
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(5) # 5 second connection timeout
        s.connect((host, port))
        print("SUCCESS: Connected to server!")

        # Give a moment to ensure connection is stable
        time.sleep(0.5)

        # ---------------------------------------------------------
        # 1. Test MODE Command
        # ---------------------------------------------------------
        print("\n[TEST 1] Sending MODE Change Request...")
        mode_msg = {"type": "MODE", "value": "ACTIVE"}
        json_str = json.dumps(mode_msg)
        print(f"  -> Sending: {json_str}")

        try:
            s.sendall((json_str + "\n").encode('utf-8'))
            print("  -> Sent successfully.")
        except Exception as e:
            print(f"  -> FAILED to send: {e}")

        time.sleep(1)

        # ---------------------------------------------------------
        # 2. Test CONTROL Command (Manual Movement)
        # ---------------------------------------------------------
        print("\n[TEST 2] Sending CONTROL Command (Forward)...")
        ctrl_msg = {"type": "CONTROL", "action": "FORWARD"}
        json_str = json.dumps(ctrl_msg)
        print(f"  -> Sending: {json_str}")

        try:
            s.sendall((json_str + "\n").encode('utf-8'))
            print("  -> Sent successfully.")
        except Exception as e:
            print(f"  -> FAILED to send: {e}")

        time.sleep(1)

        # ---------------------------------------------------------
        # 3. Connection Keep-Alive / Listening
        # ---------------------------------------------------------
        print("\n[TEST 3] Listening for server responses (Press Ctrl+C to finish)...")
        s.settimeout(1.0) # Short timeout for loop

        start_time = time.time()
        duration = 5 # Listen for 5 seconds by default then exit, or loop forever

        try:
            while time.time() - start_time < duration:
                try:
                    data = s.recv(1024)
                    if not data:
                        print("Server closed connection.")
                        break
                    print(f"  <- RECEIVED: {data.decode('utf-8').strip()}")
                except socket.timeout:
                    pass
        except KeyboardInterrupt:
            print("Interrupted by user.")

        print("\nClosing connection...")
        s.close()
        print("Test passed/completed.")

    except ConnectionRefusedError:
        print("\nCRITICAL ERROR: Connection Refused.")
        print("  1. Is the server running?")
        print("  2. If running on Pi, are you using the correct IP?")
        print("  3. Check if firewall is blocking port 5000.")
    except socket.timeout:
        print("\nERROR: Connection timed out.")
    except Exception as e:
        print(f"\nERROR: Unexpected error: {e}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='WasteBot App Connection Tester')
    parser.add_argument("--host", default="127.0.0.1", help="Target Server IP (use 127.0.0.1 for local, or Pi's IP)")
    parser.add_argument("--port", type=int, default=5000, help="Target Server Port (default: 5000)")

    args = parser.parse_args()

    test_connection(args.host, args.port)
