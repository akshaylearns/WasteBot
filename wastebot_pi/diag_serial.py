"""With the Pi service stopped, identify the two serial controllers without sending motion commands."""

import config
from comms.esp_uart import ESPUART


def main():
    ok = True
    for port, role in ((config.SERIAL_PORT, "DRIVE"), (config.ARM_SERIAL_PORT, "ARM")):
        link = ESPUART(port=port, role=role)
        try:
            link.start()
            print(port, role, "ready" if link.ready.is_set() else "missing or wrong role")
            ok = ok and link.ready.is_set()
        finally:
            link.stop()
    return ok


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
