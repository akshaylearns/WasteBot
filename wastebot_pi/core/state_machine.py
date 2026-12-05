import logging
import time

import config


SORTABLE = (config.BIN_PAPER, config.BIN_PLASTIC)


class StateMachine:
    def __init__(self, comms_manager, ai_manager):
        self.comms, self.ai = comms_manager, ai_manager
        self.logger = logging.getLogger("StateMachine")
        self.running = True
        self.state = config.STATE_IDLE
        self.generation = 0
        self.material = "UNKNOWN"
        self.held_material = "UNKNOWN"
        self.next_scan = self.next_status = 0.0
        self.notice = ""

    def fields(self):
        return {
            "material": self.material,
            "held_material": self.held_material,
            "gripped": self.comms.arm.gripped,
            "arm_ready": self.comms.arm.ready.is_set(),
        }

    def status(self):
        self.comms.send_status(self.generation, self.state, self.notice, self.fields())
        self.next_status = time.monotonic() + 1

    def transition_to(self, requested, generation):
        self.generation = generation
        self.material = "UNKNOWN"
        self.notice = ""
        arm = self.comms.arm
        mode = requested
        if (
            requested in (config.STATE_ACTIVE, config.STATE_ARM)
            and not self.comms.esp.ready.is_set()
        ):
            mode, self.notice = (
                config.STATE_ERROR,
                "Drive controller unavailable. Check its serial link.",
            )
        elif requested == config.STATE_ARM or (requested == config.STATE_ACTIVE and arm.gripped):
            mode = config.STATE_ARM
            if not arm.ready.is_set() or not self.comms.run_command(
                self.comms.esp, {"cmd": "STOP"}, generation
            ):
                mode, self.notice = (
                    config.STATE_ERROR,
                    "Check both controllers. A wheel stop and ready arm are required.",
                )
        elif requested == config.STATE_ACTIVE and config.ARM_ENABLED:
            if not arm.ready.is_set() or (
                not arm.parked and not self.comms.run_command(arm, {"cmd": "PARK"}, generation)
            ):
                mode, self.notice = (
                    config.STATE_ERROR,
                    "Drive locked. Check the arm and its parked position.",
                )
        if self.comms.enable_mode(mode, generation):
            self.state = mode
            self.next_scan = 0.0
            self.status()

    def identify(self):
        targets = self.ai.run_yolo()
        if len(targets) > 1:
            # With several objects, classify only an unambiguous center target.
            h, w = targets[0]["frame"].shape[:2]
            targets = [
                t
                for t in targets
                if t["bbox"][0] <= w / 2 <= t["bbox"][2] and t["bbox"][1] <= h / 2 <= t["bbox"][3]
            ]
        if len(targets) != 1:
            return "UNKNOWN"
        target = targets[0]
        return self.ai.classify_crop(target["bbox"], target["frame"])

    def handle_arm(self, request):
        generation, _, action = request
        arm = self.comms.arm
        cmd = {"cmd": action}
        label = self.held_material
        if action == "GRAB" and not arm.gripped:
            label = self.identify()
            self.material = label
        if action == "GRAB" and arm.gripped:
            ok, msg = False, "Gripper is already closed."
        elif action == "DROP" and (not arm.gripped or label not in SORTABLE):
            ok, msg = (
                False,
                "Basket drop requires a held paper or plastic item. Release opens the gripper here.",
            )
        else:
            if action == "DROP":
                cmd["type"] = label
            ok = self.comms.run_command(arm, cmd, generation)
            msg = (
                f"{action.title()} completed."
                if ok
                else "Arm command unconfirmed. Inspect the arm and link."
            )
            if ok and action == "GRAB":
                self.held_material = label
            elif ok and action in ("DROP", "RELEASE"):
                self.held_material = "UNKNOWN"
        self.comms.finish_arm(request, ok, msg, self.fields())

    def handle_standby(self):
        if self.comms.arm.gripped:
            return
        for target in self.ai.run_yolo():
            frame = target["frame"]
            h, w = frame.shape[:2]
            x1, y1, x2, y2 = target["bbox"]
            if abs((x1 + x2 - w) / 2) > 150 or abs((y1 + y2 - h) / 2) > 150:
                continue
            result = self.ai.run_mobilenet_roi(frame)
            if (
                not result
                or result["confidence"] < config.MOBILENET_CONF_THRESHOLD
                or result["label"] not in SORTABLE
            ):
                return
            label = result["label"]
            self.comms.send_status(
                self.generation,
                self.state,
                f"Detected {label} ({result['confidence']:.2f})",
                self.fields(),
            )
            if config.ARM_ENABLED:
                cmd = {"cmd": "BIN", "type": label, "action": "OPEN"}
                if self.comms.run_command(self.comms.arm, cmd, self.generation):
                    self.comms.mode_changed.wait(3)
                    # Complete the lid cycle before handling a newly requested mode.
                    if not self.comms.arm.send_command(
                        {**cmd, "action": "CLOSE"}, wait_for_ack=True
                    ):
                        raise RuntimeError("Lid close unconfirmed")
            return

    def run(self):
        while self.running:
            requested, generation = self.comms.get_app_mode()
            try:
                if requested is not None:
                    self.transition_to(requested, generation)
                    continue
                if self.state in (config.STATE_ACTIVE, config.STATE_ARM) and (
                    not self.comms.esp.ready.is_set()
                    or (config.ARM_ENABLED and not self.comms.arm.ready.is_set())
                ):
                    raise RuntimeError(
                        "Controller disconnected. Inspect the robot and restart its serial links."
                    )
                request = self.comms.arm_request
                if self.state == config.STATE_ARM and request:
                    self.handle_arm(request)
                elif time.monotonic() >= self.next_scan:
                    if self.state == config.STATE_STANDBY:
                        self.handle_standby()
                    elif (
                        self.state in (config.STATE_ACTIVE, config.STATE_ARM)
                        and not self.comms.arm.gripped
                    ):
                        self.material = self.identify()
                    self.next_scan = time.monotonic() + (
                        config.STANDBY_SCAN_INTERVAL if self.state == config.STATE_STANDBY else 0.5
                    )
                if time.monotonic() >= self.next_status:
                    self.status()
            except Exception as exc:
                self.logger.exception("Controller operation failed")
                if self.comms.arm_request:
                    self.comms.finish_arm(self.comms.arm_request, False, str(exc), self.fields())
                self.comms.esp.send_command({"cmd": "STOP"})
                self.transition_to(config.STATE_ERROR, generation)
                self.notice = str(exc)
                self.status()
            time.sleep(0.02)
