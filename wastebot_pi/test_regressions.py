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
        for end in (b'', b'{"type":"STOP"}\n'):
            with socket.create_connection(addr) as client:
                client.sendall(b'{"type":"MO')
                client.sendall(b'DE","value":"ACTIVE"}\n{"type":"CONTROL","action":"LEFT"}\n' + end)
                self.assertEqual(modes.get(timeout=2), "ACTIVE")
                self.assertEqual(commands.get(timeout=2)["action"], "LEFT")
            self.assertEqual(modes.get(timeout=2), "IDLE")


class SerialDouble:
    def __init__(self):
        self.rx = queue.Queue()
        self.tx = queue.Queue()
        self.is_open = True

    def write(self, data):
        command = json.loads(data)["cmd"]
        self.tx.put(command)
        if command == "PING":
            self.reply(status="INIT")

    def reply(self, **data):
        self.rx.put(json.dumps(data).encode() + b'\n')

    def readline(self):
        try:
            return self.rx.get(timeout=.05)
        except queue.Empty:
            return b''

    def close(self):
        self.is_open = False


class FirmwareReplyTests(unittest.TestCase):
    def setUp(self):
        self.port = SerialDouble()
        self.uart = ESPUART()
        with patch("comms.esp_uart.serial.Serial", return_value=self.port):
            self.uart.start()
        self.addCleanup(self.uart.stop)
        self.assertEqual(self.port.tx.get(timeout=1), "PING")

    def test_waits_for_matching_completion(self):
        result = queue.Queue()
        thread = threading.Thread(target=lambda: result.put(self.uart.send_command({"cmd":"GRIP"}, True)))
        thread.start()
        self.assertEqual(self.port.tx.get(timeout=1), "GRIP")
        self.port.reply(status="ACK", cmd="MOVE")
        self.port.reply(status="ACK", cmd="GRIP")
        self.assertRaises(queue.Empty, result.get, timeout=.05)
        self.port.reply(status="DONE", cmd="GRIP")
        self.assertTrue(result.get(timeout=1))
        thread.join(timeout=1)

    def test_silence_disables_further_actuation(self):
        self.assertFalse(self.uart.send_command({"cmd": "BIN"}, True, timeout=.05))
        self.assertFalse(self.uart.send_command({"cmd": "GRIP"}))


class PickupTests(unittest.TestCase):
    def setUp(self):
        self.ai = Mock()
        self.comms = Mock()
        self.comms.mode_changed = threading.Event()
        self.comms.mode_changed.wait = lambda seconds: self.comms.mode_changed.is_set()
        self.comms.send_esp_command.return_value = True
        self.sm = StateMachine(self.comms, self.ai)
        self.target = {"bbox": [80, 100, 130, 140], "frame": np.zeros((480, 640, 3), np.uint8)}
        self.sm.current_target = self.target
        self.ai.classify_crop.return_value = "PAPER"

    def commands(self):
        return [call.args[0]["cmd"] for call in self.comms.send_esp_command.call_args_list]

    def test_lost_target_skips_grip(self):
        self.ai.run_yolo.return_value = []
        self.sm.handle_busy()
        self.assertEqual(self.commands(), ["PRE_PICK"])

    def test_complete_sequence_waits_for_each_stage(self):
        self.ai.run_yolo.return_value = [self.target]
        self.sm.handle_busy()
        self.assertEqual(self.commands(), ["PRE_PICK", "GRIP", "BIN", "DROP", "BIN"])
        self.assertTrue(all(call.kwargs["wait_for_ack"] for call in self.comms.send_esp_command.call_args_list))

    def test_failed_grip_skips_drop(self):
        self.ai.run_yolo.return_value = [self.target]
        self.comms.send_esp_command.side_effect = [True, False]
        with self.assertRaises(RuntimeError):
            self.sm.handle_busy()
        self.assertEqual(self.commands(), ["PRE_PICK", "GRIP"])
