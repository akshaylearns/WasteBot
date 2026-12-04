import queue
import threading

import config
from .app_socket import AppSocket
from .esp_uart import ESPUART


class CommsManager:
    def __init__(self):
        self.app_mode_queue = queue.Queue()
        self.mode_changed = threading.Event()
        self.control_lock = threading.Lock()
        self.manual_control_locked = True
        self.esp = ESPUART()
        self.app = AppSocket(mode_callback=self._on_app_mode_change, control_callback=self._on_app_control)

    def set_manual_control_lock(self, locked):
        with self.control_lock:
            self.manual_control_locked = locked or self.mode_changed.is_set()

    def start(self):
        self.esp.start()
        self.app.start()

    def stop(self):
        self.app.stop()
        self._on_app_mode_change(config.STATE_IDLE)
        self.esp.stop()

    def _on_app_mode_change(self, mode):
        with self.control_lock:
            self.manual_control_locked = True
            self.mode_changed.set()
            self.esp.send_command({"cmd": "STOP"})
            self.app_mode_queue.put(mode)

    def get_app_mode(self):
        with self.control_lock:
            try:
                mode = self.app_mode_queue.get_nowait()
            except queue.Empty:
                return None
            if self.app_mode_queue.empty():
                self.mode_changed.clear()
            return mode

    def _on_app_control(self, data):
        motion = {"FORWARD": ("F", config.SPEED_MANUAL_FORWARD), "BACKWARD": ("B", config.SPEED_MANUAL_BACKWARD),
                  "LEFT": ("L", config.SPEED_MANUAL_TURN), "RIGHT": ("R", config.SPEED_MANUAL_TURN)}
        action = data.get("action")
        with self.control_lock:
            if action == "STOP":
                self.esp.send_command({"cmd": "STOP"})
            elif not self.manual_control_locked and action in motion:
                direction, speed = motion[action]
                self.esp.send_command({"cmd": "MOVE", "dir": direction, "speed": speed})

    def send_esp_command(self, command, wait_for_ack=False):
        return self.esp.send_command(command, wait_for_ack=wait_for_ack)

    def send_app_status(self, state, msg=""):
        self.app.send_message({"type": "STATUS", "mode": state, "msg": msg})
