"""Interactive hardware checks. Actuator checks go through the running controller."""

import json
import socket
import time

import config
from arm_demo import console


def test_drive():
    input("Raise the wheels and start the Pi service. Press Enter to exercise the drive.")
    with socket.create_connection(
        ("127.0.0.1", config.APP_PORT), timeout=15
    ) as client, client.makefile("rb") as lines:

        def send(data):
            client.sendall((json.dumps(data) + "\n").encode())

        send({"type": "MODE", "value": "ACTIVE"})
        for line in lines:
            mode = json.loads(line).get("mode")
            if mode in ("ARM", "ERROR"):
                raise RuntimeError(f"Drive unavailable ({mode})")
            if mode == "ACTIVE":
                break
        try:
            for action in ("FORWARD", "BACKWARD", "LEFT", "RIGHT"):
                send({"type": "CONTROL", "action": action})
                time.sleep(0.5)
                send({"type": "CONTROL", "action": "STOP"})
                time.sleep(0.5)
        finally:
            send({"type": "CONTROL", "action": "STOP"})


if __name__ == "__main__":
    choice = input(
        "1 Drive, 2 Manual arm and basket, 3 Camera (stop the Pi service first): "
    ).strip()
    if choice == "1":
        test_drive()
    elif choice == "2":
        console("127.0.0.1", config.APP_PORT)
    elif choice == "3":
        import test_detection

        test_detection.main()
