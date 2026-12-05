"""Host-only checks. Run from wastebot_pi with python -m unittest test_regressions."""

import json
import queue
import socket
import threading
import unittest
from unittest.mock import Mock, patch

import numpy as np

from comms.app_socket import AppSocket
from comms.esp_uart import ESPUART
from core.state_machine import StateMachine
from comms.comms_manager import CommsManager
import config


class AppConnectionTests(unittest.TestCase):
    def test_probe_disconnect_and_reconnect(self):
        modes = queue.Queue()
        commands = queue.Queue()
        server = AppSocket("127.0.0.1", 0, modes.put, commands.put)
        server.start()
        self.addCleanup(server.stop)
        addr = server.server_socket.getsockname()
        with socket.create_connection(addr):
            pass  # App discovery probe
        for end in (b"", b'{"type":"STOP"}\n'):
            with socket.create_connection(addr) as client:
                client.sendall(b'{"type":"MO')
                client.sendall(b'DE","value":"ACTIVE"}\n{"type":"CONTROL","action":"LEFT"}\n' + end)
                self.assertEqual(modes.get(timeout=2), "ACTIVE")
                self.assertEqual(commands.get(timeout=2)["action"], "LEFT")
            self.assertEqual(modes.get(timeout=2), "IDLE")


class SerialDouble:
    def __init__(self, role="DRIVE"):
        self.role = role
        self.rx = queue.Queue()
        self.tx = queue.Queue()
        self.is_open = True

    def write(self, data):
        command = json.loads(data)["cmd"]
        self.tx.put(command)
        if command == "PING":
            self.reply(status="INIT", role=self.role)

    def reply(self, **data):
        if self.role == "ARM":
            data = {"role": "ARM", "gripped": False, "parked": True, **data}
        self.rx.put(json.dumps(data).encode() + b"\n")

    def readline(self):
        try:
            return self.rx.get(timeout=0.05)
        except queue.Empty:
            return b""

    def close(self):
        self.is_open = False


class FirmwareReplyTests(unittest.TestCase):
    def setUp(self):
        self.port = SerialDouble("ARM")
        self.uart = ESPUART(role="ARM")
        with patch("comms.esp_uart.serial.Serial", return_value=self.port):
            self.uart.start()
        self.addCleanup(self.uart.stop)
        self.assertEqual(self.port.tx.get(timeout=1), "PING")

    def test_requires_matching_completion(self):
        req = self.uart.submit({"cmd": "GRAB"})
        self.port.reply(status="DONE", cmd="DROP")
        self.port.reply(status="ACK", cmd="GRAB")
        self.assertFalse(req["event"].wait(0.05))
        self.port.reply(status="DONE", cmd="GRAB", gripped=True)
        self.assertTrue(self.uart.wait(req, 1))
        self.assertTrue(self.uart.gripped)

    def test_timeout_disables_further_motion(self):
        self.assertFalse(self.uart.send_command({"cmd": "DOWN"}, True, 0.05))
        self.assertIsNone(self.uart.submit({"cmd": "GRAB"}))

    def test_wrong_role_cannot_arm(self):
        drive = ESPUART(role="DRIVE")
        drive.ESP_BOOT_TIMEOUT = 0.04
        port = SerialDouble("ARM")
        with patch("comms.esp_uart.serial.Serial", return_value=port):
            drive.start()
        self.assertFalse(drive.ready.is_set())
        self.assertIsNone(drive.submit({"cmd": "MOVE"}))


class PickupTests(unittest.TestCase):
    def setUp(self):
        demo = patch.object(config, "ESP_ENABLED", False)
        demo.start()
        self.addCleanup(demo.stop)
        self.c = CommsManager()
        self.c.app.send_message = Mock()
        self.c.esp.start()
        self.c.arm.start()
        self.c.arm.submit = Mock(wraps=self.c.arm.submit)
        self.c.esp.submit = Mock(wraps=self.c.esp.submit)
        self.ai = Mock()
        self.ai.run_yolo.return_value = [
            {"bbox": [2, 3, 16, 18], "frame": np.zeros((20, 20, 3), np.uint8)}
        ]
        self.ai.classify_crop.return_value = "PAPER"
        self.sm = StateMachine(self.c, self.ai)
        self.switch("ARM")
        self.number = 0

    def switch(self, mode):
        self.c._on_app_mode_change(mode)
        self.sm.transition_to(*self.c.get_app_mode())

    def act(self, action):
        self.number += 1
        self.c._on_app_control({"type": "ARM", "id": self.number, "action": action})
        self.sm.handle_arm(self.c.arm_request)
        return self.c.app.send_message.call_args.args[0]

    def test_manual_jogs_and_release_in_place(self):
        for action in ("LEFT", "RIGHT", "UP", "DOWN", "GRAB", "UP", "RELEASE"):
            self.assertTrue(self.act(action)["ok"])
        self.assertEqual(
            [call.args[0]["cmd"] for call in self.c.arm.submit.call_args_list],
            ["LEFT", "RIGHT", "UP", "DOWN", "GRAB", "UP", "RELEASE"],
        )
        self.assertFalse(self.c.arm.gripped)

    def test_class_is_bound_at_grab(self):
        self.act("GRAB")
        self.ai.classify_crop.return_value = "PLASTIC"
        self.assertTrue(self.act("DROP")["ok"])
        self.c.arm.submit.assert_called_with({"cmd": "DROP", "type": "PAPER"})
        self.assertFalse(self.act("DROP")["ok"])

    def test_unsupported_material_allows_manual_release(self):
        self.ai.classify_crop.return_value = "METAL"
        self.act("GRAB")
        self.assertFalse(self.act("DROP")["ok"])
        self.switch("ACTIVE")
        self.assertEqual(self.sm.state, "ARM")
        self.c._on_app_control({"type": "CONTROL", "action": "FORWARD"})
        self.assertNotIn("MOVE", [c.args[0]["cmd"] for c in self.c.esp.submit.call_args_list])
        self.assertTrue(self.act("RELEASE")["ok"])

    def test_disconnecting_during_inference_discards_grab(self):
        def disconnect(*args):
            self.c._on_app_mode_change("IDLE")
            return "PAPER"

        self.ai.classify_crop.side_effect = disconnect
        self.act("GRAB")
        self.c.arm.submit.assert_not_called()

    def test_failed_stop_never_enables_arm(self):
        self.c.esp.ready.clear()
        self.switch("ARM")
        self.assertEqual(self.sm.state, "ERROR")
        self.c._on_app_control({"type": "ARM", "action": "LEFT", "id": 1})
        self.assertIsNone(self.c.arm_request)

    def test_duplicates_and_overlapping_requests(self):
        data = {"type": "ARM", "id": 1, "action": "DOWN"}
        self.c._on_app_control(data)
        first = self.c.arm_request
        self.c._on_app_control({**data, "id": 2})
        self.assertEqual(first, self.c.arm_request)
        self.sm.handle_arm(first)
        self.c._on_app_control(data)
        self.assertIsNone(self.c.arm_request)
        self.assertEqual(self.c.arm.submit.call_count, 1)

    def test_mode_switch_parks_empty_arm(self):
        self.act("DOWN")
        self.switch("ACTIVE")
        self.assertEqual(self.sm.state, "ACTIVE")
        self.c.arm.submit.assert_called_with({"cmd": "PARK"})
