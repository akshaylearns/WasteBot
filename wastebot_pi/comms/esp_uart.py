import json
import logging
import threading

import serial

import config


class ESPUART:
    ESP_BOOT_TIMEOUT = 15.0
    COMPLETION = {"PRE_PICK": "DONE", "GRIP": "DONE", "DROP": "DONE", "BIN": "ACK",
                  "MOVE": "ACK", "STOP": "ACK"}

    def __init__(self, port=config.SERIAL_PORT, baud=config.SERIAL_BAUDRATE):
        self.logger = logging.getLogger("ESPUART")
        self.port = port
        self.baud = baud
        self.serial_conn = None
        self.running = False
        self.ready = threading.Event()
        self.write_lock = threading.Lock()
        # Replies arrive in execution order. Track unawaited writes too, so
        # an earlier STOP or BIN acknowledgement cannot complete a later one.
        self.pending = []

    def start(self):
        if not config.ESP_ENABLED:
            self.running = True
            self.ready.set()
            return
        try:
            self.serial_conn = serial.Serial(self.port, self.baud, timeout=1, write_timeout=1)
            self.serial_conn.dtr = False
            self.serial_conn.rts = False
            self.running = True
            threading.Thread(target=self._listen, daemon=True).start()
            self.serial_conn.write(b'{"cmd":"PING"}\n')
            if not self.ready.wait(self.ESP_BOOT_TIMEOUT):
                self.logger.error("ESP32 handshake timed out on %s", self.port)
        except (OSError, serial.SerialException) as exc:
            self.logger.error("Cannot open ESP32 connection: %s", exc)
            self.stop()

    def _fail_pending(self):
        # Caller holds write_lock.
        for request in self.pending:
            request["event"].set()
        self.pending.clear()

    def stop(self):
        self.running = False
        with self.write_lock:
            self.ready.clear()
            self._fail_pending()
            if self.serial_conn and self.serial_conn.is_open:
                self.serial_conn.close()

    def send_command(self, cmd_dict, wait_for_ack=False, timeout=8.0):
        cmd = cmd_dict.get("cmd")
        if cmd not in self.COMPLETION or not self.running:
            return False
        if not config.ESP_ENABLED:
            self.logger.info("[DEMO] %s", cmd_dict)
            return True
        request = {"cmd": cmd, "event": threading.Event(), "ok": False}
        with self.write_lock:
            if not self.running or not self.serial_conn or not self.serial_conn.is_open:
                return False
            if not self.ready.is_set() and cmd != "STOP":
                return False
            self.pending.append(request)
            try:
                self.serial_conn.write((json.dumps(cmd_dict) + "\n").encode())
            except (OSError, serial.SerialException):
                self.ready.clear()
                self._fail_pending()
                return False
        if not wait_for_ack:
            return True
        if not request["event"].wait(timeout):
            with self.write_lock:
                self.ready.clear()
                self._fail_pending()
            self.logger.error("%s timed out. Restart the controller after checking the ESP32.", cmd)
            return False
        return request["ok"]

    def _listen(self):
        while self.running:
            try:
                line = self.serial_conn.readline()
                if not line:
                    continue
                reply = json.loads(line)
            except (ValueError, UnicodeDecodeError):
                continue  # Boot diagnostics can share the serial line.
            except (OSError, serial.SerialException):
                self.stop()
                return
            if not isinstance(reply, dict):
                continue
            with self.write_lock:
                status = reply.get("status")
                if status == "INIT":
                    self._fail_pending()
                    self.ready.set()
                elif self.pending:
                    request = self.pending[0]
                    if status == "ERROR" or (
                        reply.get("cmd") == request["cmd"] and status == self.COMPLETION[request["cmd"]]
                    ):
                        self.pending.pop(0)
                        request["ok"] = status != "ERROR"
                        request["event"].set()
