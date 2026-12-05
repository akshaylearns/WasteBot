import logging
import sys
import time
import socket
from comms.app_socket import AppSocket

# Configure logging to show all details
logging.basicConfig(
    level=logging.DEBUG, format="%(asctime)s - %(levelname)s - %(message)s", stream=sys.stdout
)


def get_ip_address():
    """Finds the local IP address of the Pi."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        # Doesn't need to be reachable
        s.connect(("10.255.255.255", 1))
        IP = s.getsockname()[0]
    except Exception:
        IP = "127.0.0.1"
    finally:
        s.close()
    return IP


def on_mode_change(new_mode):
    print(f"\n[SERVER] >> APP REQUESTED MODE CHANGE: {new_mode}")
    # Simulate acceptance
    print(f"[SERVER] >> Mode updated to {new_mode}\n")


def on_control_command(data):
    action = data.get("action")
    print(f"\n[SERVER] >> APP MANUAL CONTROL: {action}")
    print(f"          Full Data: {data}\n")


def main():
    current_ip = get_ip_address()

    print("\n" + "=" * 50)
    print("   WASTEBOT CONNECTION TEST SERVER")
    print("=" * 50)
    print("INSTRUCTIONS:")
    print("1. Keep this script running.")
    print("2. Connect your Mobile Phone to the SAME WiFi network as this Pi.")
    print("3. Open the WasteBot Mobile App.")
    print(f"4. Enter this IP Address in the App:  {current_ip}")
    print("5. Click 'Connect'")
    print("=" * 50 + "\n")

    # Initialize the server
    state = {
        "mode": "IDLE",
        "gripped": False,
        "material": "PAPER",
        "held_material": "UNKNOWN",
        "arm_ready": True,
    }

    def report_mode(mode):
        state["mode"] = "ARM" if mode == "ACTIVE" and state["gripped"] else mode
        on_mode_change(state["mode"])
        server.send_message({"type": "STATUS", "msg": "Mock paper target", **state})

    def control(data):
        on_control_command(data)
        if data.get("type") != "ARM":
            return
        action = data["action"]
        ok = state["mode"] == "ARM" and (action != "DROP" or state["gripped"])
        if ok and action in ("GRAB", "RELEASE", "DROP"):
            state["gripped"] = action == "GRAB"
            state["held_material"] = "PAPER" if state["gripped"] else "UNKNOWN"
        server.send_message(
            {
                "type": "ARM_RESULT",
                "id": data.get("id"),
                "ok": ok,
                "msg": "Simulated " + action,
                **state,
            }
        )

    server = AppSocket(mode_callback=report_mode, control_callback=control)

    # Ensure the socket logger is visible
    server.logger.setLevel(logging.INFO)

    print(f"Starting Server on {server.host}:{server.port}...")
    server.start()

    print("Waiting for Mobile App to connect...\n")

    try:
        while True:
            # Keep main thread alive
            time.sleep(1)

    except KeyboardInterrupt:
        print("\nStopping server...")
    finally:
        server.stop()
        print("Server stopped.")


if __name__ == "__main__":
    main()
