import threading

import config
from .app_socket import AppSocket
from .esp_uart import ESPUART


class CommsManager:
    def __init__(self):
        self.esp = ESPUART(role="DRIVE")
        self.arm = ESPUART(port=config.ARM_SERIAL_PORT, role="ARM")
        self.app = AppSocket(
            mode_callback=self._on_app_mode_change, control_callback=self._on_app_control
        )
        self.lock = threading.RLock()
        self.mode_changed = threading.Event()
        self.generation = 0
        self.requested_mode = None
        self.mode = config.STATE_IDLE
        self.arm_request = None
        self.last_arm_id = 0

    def start(self):
        if config.ARM_ENABLED and config.ARM_SERIAL_PORT == config.SERIAL_PORT:
            raise ValueError("Assign separate serial ports to DRIVE and ARM")
        self.esp.start()
        if config.ARM_ENABLED:
            self.arm.start()
        self.app.start()

    def stop(self):
        self.app.stop()
        self._on_app_mode_change(config.STATE_IDLE)
        self.esp.stop()
        self.arm.stop()

    def _on_app_mode_change(self, mode):
        with self.lock:
            self.generation += 1
            self.mode = config.STATE_IDLE
            self.requested_mode = mode
            self.arm_request = None
            self.last_arm_id = 0
            self.mode_changed.set()
            self.esp.send_command({"cmd": "STOP"})

    def get_app_mode(self):
        with self.lock:
            mode = self.requested_mode
            self.requested_mode = None
            self.mode_changed.clear()
            return mode, self.generation

    def enable_mode(self, mode, generation):
        with self.lock:
            if generation != self.generation:
                return False
            self.mode = mode
            return True

    def _on_app_control(self, data):
        motion = {
            "FORWARD": ("F", config.SPEED_MANUAL_FORWARD),
            "BACKWARD": ("B", config.SPEED_MANUAL_BACKWARD),
            "LEFT": ("L", config.SPEED_MANUAL_TURN),
            "RIGHT": ("R", config.SPEED_MANUAL_TURN),
        }
        action = data.get("action")
        with self.lock:
            if data.get("type") == "ARM":
                request_id = data.get("id")
                if (
                    self.mode == config.STATE_ARM
                    and self.arm_request is None
                    and action in ("LEFT", "RIGHT", "UP", "DOWN", "GRAB", "RELEASE", "DROP")
                    and type(request_id) is int
                    and request_id > self.last_arm_id
                ):
                    self.last_arm_id = request_id
                    self.arm_request = (self.generation, request_id, action)
                else:
                    self.app.send_message(
                        {
                            "type": "ARM_RESULT",
                            "id": request_id,
                            "ok": False,
                            "msg": "Arm unavailable, busy, or request already handled.",
                        }
                    )
            elif action == "STOP":
                self.esp.send_command({"cmd": "STOP"})
            elif self.mode == config.STATE_ACTIVE and isinstance(action, str) and action in motion:
                if config.ARM_ENABLED and (
                    not self.arm.ready.is_set() or self.arm.gripped or not self.arm.parked
                ):
                    self.esp.send_command({"cmd": "STOP"})
                    return
                direction, speed = motion[action]
                self.esp.send_command({"cmd": "MOVE", "dir": direction, "speed": speed})

    def run_command(self, controller, command, generation):
        with self.lock:
            if generation != self.generation:
                return False
            if (
                controller is self.arm
                and self.mode == config.STATE_ARM
                and not self.esp.ready.is_set()
            ):
                return False
            request = controller.submit(command)
        return controller.wait(request)

    def finish_arm(self, request, ok, msg, fields):
        with self.lock:
            if self.arm_request == request:
                self.arm_request = None
                self.app.send_message(
                    {"type": "ARM_RESULT", "id": request[1], "ok": ok, "msg": msg, **fields}
                )

    def send_status(self, generation, state, msg, fields):
        with self.lock:
            if generation == self.generation:
                self.app.send_message({"type": "STATUS", "mode": state, "msg": msg, **fields})
