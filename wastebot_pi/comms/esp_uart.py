import json
import logging
import threading
import time

import serial
import config


class ESPUART:
    ESP_BOOT_TIMEOUT = 15.0
    ACTIONS = {
        "DRIVE": {"MOVE", "STOP"},
        "ARM": {"LEFT", "RIGHT", "UP", "DOWN", "GRAB", "RELEASE", "DROP", "BIN", "PARK"},
    }

    def __init__(self, port=config.SERIAL_PORT, baud=config.SERIAL_BAUDRATE, role="DRIVE"):
        self.port, self.baud, self.role = port, baud, role
        self.logger = logging.getLogger(f"ESPUART.{role}")
        self.serial_conn = None
        self.running = False
        self.ready = threading.Event()
        self.write_lock = threading.Lock()
        self.pending = []
        self.gripped = False
        self.parked = True

    def start(self):
        if not config.ESP_ENABLED:
            self.running = True
            self.ready.set()
            return
        try:
            self.serial_conn = serial.Serial(self.port, self.baud, timeout=0.25, write_timeout=1)
            self.serial_conn.dtr = self.serial_conn.rts = False
            self.running = True
            threading.Thread(target=self._listen, daemon=True).start()
            deadline = time.monotonic() + self.ESP_BOOT_TIMEOUT
            while self.running and time.monotonic() < deadline and not self.ready.is_set():
                self.serial_conn.write(b'{"cmd":"PING"}\n')
                self.ready.wait(0.5)
            if not self.ready.is_set():
                self.logger.error("No %s handshake on %s", self.role, self.port)
                self.stop()
        except (OSError, serial.SerialException) as exc:
            self.logger.error("Cannot open %s: %s", self.port, exc)
            self.stop()

    def _invalidate(self):
        self.ready.clear()
        for request in self.pending:
            request["event"].set()
        self.pending.clear()

    def stop(self):
        with self.write_lock:
            self.running = False
            self._invalidate()
            if self.serial_conn and self.serial_conn.is_open:
                self.serial_conn.close()

    def submit(self, command):
        """Dispatch under the caller's mode lock. Waiting for completion happens separately."""
        cmd = command["cmd"]
        with self.write_lock:
            if cmd not in self.ACTIONS[self.role] or not self.running or not self.ready.is_set():
                return None
            request = {"cmd": cmd, "event": threading.Event(), "ok": False}
            if not config.ESP_ENABLED:
                if cmd in ("GRAB", "RELEASE", "DROP"):
                    self.gripped = cmd == "GRAB"
                if cmd in ("LEFT", "RIGHT", "UP", "DOWN", "PARK", "DROP"):
                    self.parked = cmd in ("PARK", "DROP")
                request["ok"] = True
                request["event"].set()
                return request
            self.pending.append(request)
            try:
                self.serial_conn.write((json.dumps(command) + "\n").encode())
            except (OSError, serial.SerialException):
                self._invalidate()
                return None
            return request

    def wait(self, request, timeout=12.0):
        if request is None:
            return False
        if not request["event"].wait(timeout):
            with self.write_lock:
                self._invalidate()
            self.logger.error("%s completion unknown. Check the board and restart.", request["cmd"])
            return False
        return request["ok"]

    def send_command(self, command, wait_for_ack=False, timeout=12.0):
        request = self.submit(command)
        return self.wait(request, timeout) if wait_for_ack else request is not None

    def _listen(self):
        while self.running:
            try:
                raw = self.serial_conn.readline()
                if not raw:
                    continue
                reply = json.loads(raw)
            except (ValueError, UnicodeDecodeError):
                continue
            except (OSError, serial.SerialException):
                self.stop()
                return
            if not isinstance(reply, dict):
                continue
            with self.write_lock:
                status = reply.get("status")
                if status == "BOOT":
                    self._invalidate()
                    continue
                if status == "INIT" and reply.get("role") != self.role:
                    self.logger.error(
                        "Expected %s on %s, received %s", self.role, self.port, reply.get("role")
                    )
                    self._invalidate()
                    continue
                if self.role == "ARM":
                    if reply.get("role") != "ARM" or not all(
                        isinstance(reply.get(k), bool) for k in ("gripped", "parked")
                    ):
                        continue
                    self.gripped, self.parked = reply["gripped"], reply["parked"]
                if status == "INIT":
                    self.ready.set()
                elif self.pending:
                    request = self.pending[0]
                    expected = "ACK" if self.role == "DRIVE" else "DONE"
                    if status == "ERROR" or (
                        status == expected and reply.get("cmd") == request["cmd"]
                    ):
                        self.pending.pop(0)
                        request["ok"] = status != "ERROR"
                        request["event"].set()
