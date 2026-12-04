import logging
import time

import config


class StateMachine:
    def __init__(self, comms_manager, ai_manager):
        self.logger = logging.getLogger("StateMachine")
        self.comms = comms_manager
        self.ai = ai_manager
        self.state = config.STATE_IDLE
        self.running = True
        self.current_target = None
        self.last_detection = None
        self.detection_count = 0
        self.next_scan = 0.0
        self.next_status = 0.0

    @staticmethod
    def _calculate_iou(a, b):
        width = max(0, min(a[2], b[2]) - max(a[0], b[0]))
        height = max(0, min(a[3], b[3]) - max(a[1], b[1]))
        intersection = width * height
        union = (a[2]-a[0]) * (a[3]-a[1]) + (b[2]-b[0]) * (b[3]-b[1]) - intersection
        return intersection / union if union > 0 else 0

    def _match(self, target, detections):
        if not detections:
            return None
        best = max(detections, key=lambda d: self._calculate_iou(target["bbox"], d["bbox"]))
        if self._calculate_iou(target["bbox"], best["bbox"]) >= config.DETECTION_SIMILARITY_THRESHOLD:
            return best
        return None

    def transition_to(self, state):
        self.comms.set_manual_control_lock(state != config.STATE_ACTIVE)
        self.state = state
        self.detection_count = 0
        self.last_detection = None
        if state != config.STATE_BUSY:
            self.current_target = None
        self.comms.send_app_status(state, "Mode changed")

    def run(self):
        handlers = {config.STATE_ACTIVE: self.handle_active, config.STATE_STANDBY: self.handle_standby,
                    config.STATE_BUSY: self.handle_busy}
        while self.running:
            requested = self.comms.get_app_mode()
            if requested == "SHUTDOWN":
                break
            if requested is not None:
                self.transition_to(requested)
                continue
            if time.monotonic() >= self.next_status:
                self.comms.send_app_status(self.state)
                self.next_status = time.monotonic() + 5
            handler = handlers.get(self.state)
            if handler:
                try:
                    handler()
                except (RuntimeError, OSError) as exc:
                    self.logger.error("Collection halted: %s", exc)
                    self.comms.send_esp_command({"cmd": "STOP"})
                    self.transition_to(config.STATE_ERROR)
            time.sleep(0.02)

    def _command(self, cmd):
        if not self.comms.send_esp_command(cmd, wait_for_ack=True):
            raise RuntimeError(f"ESP32 did not complete {cmd['cmd']}")

    def handle_standby(self):
        if time.monotonic() < self.next_scan:
            return
        self.next_scan = time.monotonic() + config.STANDBY_SCAN_INTERVAL
        for target in self.ai.run_yolo():
            frame = target["frame"]
            h, w = frame.shape[:2]
            x1, y1, x2, y2 = target["bbox"]
            if abs((x1 + x2 - w) / 2) > 150 or abs((y1 + y2 - h) / 2) > 150:
                continue
            result = self.ai.run_mobilenet_roi(frame)
            if not result or result["confidence"] < config.MOBILENET_CONF_THRESHOLD:
                return
            label = result["label"]
            if label in (config.BIN_PAPER, config.BIN_PLASTIC) and self.comms.app_mode_queue.empty():
                self.comms.send_app_status(self.state, f"Detected {label} ({result['confidence']:.2f})")
                if config.ARM_ENABLED:
                    self._command({"cmd": "BIN", "type": label, "action": "OPEN"})
                    # Always close an opened lid, including when the app changes mode.
                    self.comms.mode_changed.wait(3.0)
                    self._command({"cmd": "BIN", "type": label, "action": "CLOSE"})
                self.next_scan = time.monotonic() + config.STANDBY_SCAN_INTERVAL
            return

    def handle_active(self):
        detections = self.ai.run_yolo()
        if not detections:
            self.last_detection = None
            self.detection_count = 0
            return
        target = detections[0]
        same = self.last_detection and self._match(self.last_detection, [target])
        self.detection_count = self.detection_count + 1 if same else 1
        self.last_detection = target
        if self.detection_count < config.MIN_DETECTION_CYCLES or self.comms.mode_changed.is_set():
            return
        self.comms.set_manual_control_lock(True)
        self._command({"cmd": "STOP"})
        if self.comms.mode_changed.wait(config.POST_STOP_WAIT_TIME):
            return
        self.current_target = self._match(target, self.ai.run_yolo())
        if self.current_target is None:
            self.transition_to(config.STATE_ACTIVE)
        else:
            self.transition_to(config.STATE_BUSY)

    def handle_busy(self):
        target = self.current_target
        label = self.ai.classify_crop(target["bbox"], target["frame"])
        if label not in (config.BIN_PLASTIC, config.BIN_PAPER) or not config.ARM_ENABLED:
            self.comms.send_app_status(self.state, f"Detected {label}. Pickup skipped.")
            self.transition_to(config.STATE_ACTIVE)
            return
        # The firmware's pixel-to-angle mapping assumes a 640 x 480 frame.
        # The tolerance below measures target drift, not gripper alignment.
        for _ in range(config.MAX_VISUAL_SERVO_ATTEMPTS):
            if self.comms.mode_changed.is_set():
                return
            x, y = self._arm_coordinates(target)
            self._command({"cmd": "PRE_PICK", "x": x, "y": y})
            if self.comms.mode_changed.wait(1.0):
                return
            target = self._match(target, self.ai.run_yolo())
            if target is None:
                break
            nx, ny = self._arm_coordinates(target)
            if max(abs(nx-x), abs(ny-y)) <= config.VISUAL_SERVO_TOLERANCE_PX:
                if self.comms.mode_changed.is_set():
                    return
                self._command({"cmd": "GRIP", "x": nx, "y": ny})
                if self.comms.mode_changed.is_set():
                    return
                self._command({"cmd": "BIN", "type": label, "action": "OPEN"})
                try:
                    if not self.comms.mode_changed.is_set():
                        self._command({"cmd": "DROP", "type": label})
                finally:
                    self._command({"cmd": "BIN", "type": label, "action": "CLOSE"})
                if not self.comms.mode_changed.is_set() and self._match(target, self.ai.run_yolo()):
                    self.logger.warning("Target still visible after the pickup attempt")
                break
        self.transition_to(config.STATE_ACTIVE)

    @staticmethod
    def _arm_coordinates(target):
        x1, y1, x2, y2 = target["bbox"]
        h, w = target["frame"].shape[:2]
        return round((x1+x2) * 320 / w), round((y1+y2) * 240 / h)
