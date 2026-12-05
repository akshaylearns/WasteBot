"""Bench console for the running Pi controller. Uses the same interlocks as the phone."""

import argparse
import json
import socket


def console(host, port):
    actions = {"left", "right", "up", "down", "grab", "release", "drop"}
    with socket.create_connection((host, port), timeout=20) as client, client.makefile(
        "rb"
    ) as lines:

        def send(payload):
            client.sendall((json.dumps(payload) + "\n").encode())

        def read_until(predicate):
            for line in lines:
                message = json.loads(line)
                if predicate(message):
                    print(message)
                    return message
            raise ConnectionError("Controller disconnected")

        def mode(value):
            send({"type": "MODE", "value": value})
            return read_until(
                lambda m: m.get("type") == "STATUS" and m.get("mode") in (value, "ERROR")
            )

        if mode("ARM")["mode"] != "ARM":
            return
        request_id = 0
        while True:
            action = input("Left, right, up, down, grab, release, drop or quit: ").strip().lower()
            if action == "quit":
                return
            if action not in actions:
                continue
            request_id += 1
            send({"type": "ARM", "id": request_id, "action": action.upper()})
            read_until(lambda m: m.get("type") == "ARM_RESULT" and m.get("id") == request_id)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5000)
    args = parser.parse_args()
    console(args.host, args.port)
