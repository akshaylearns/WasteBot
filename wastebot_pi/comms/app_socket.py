import json
import logging
import socket
import threading

import config


class AppSocket:
    def __init__(self, host=config.APP_HOST, port=config.APP_PORT, mode_callback=None, control_callback=None):
        self.logger = logging.getLogger("AppSocket")
        self.host = host
        self.port = port
        self.mode_callback = mode_callback
        self.control_callback = control_callback
        self.send_lock = threading.Lock()
        self.client_socket = None
        self.server_socket = None
        self.running = False

    def start(self):
        server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            server.bind((self.host, self.port))
            server.listen(1)
            server.settimeout(0.5)
        except OSError:
            server.close()
            raise
        self.server_socket = server
        self.running = True
        self.thread = threading.Thread(target=self._run_server, daemon=True)
        self.thread.start()

    def stop(self):
        self.running = False
        client = self.client_socket
        if client is not None:
            try:
                client.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        if self.server_socket is not None:
            self.server_socket.close()

    def _run_server(self):
        while self.running:
            try:
                client, addr = self.server_socket.accept()
            except socket.timeout:
                continue
            except OSError:
                if self.running:
                    self.logger.exception("Accept failed")
                break
            session_started = False
            with client:
                self.client_socket = client
                try:
                    with client.makefile("rb") as lines:
                        for line in lines:
                            try:
                                data = json.loads(line)
                            except (ValueError, UnicodeDecodeError):
                                continue
                            if not isinstance(data, dict):
                                continue
                            kind = data.get("type")
                            if kind == "STOP":
                                break
                            if kind == "MODE" and data.get("value") in (
                                config.STATE_IDLE, config.STATE_STANDBY, config.STATE_ACTIVE, config.STATE_ARM
                            ):
                                session_started = True
                                if self.mode_callback:
                                    self.mode_callback(data["value"])
                            elif kind in ("CONTROL", "ARM") and session_started and self.control_callback:
                                self.control_callback(data)
                except OSError as exc:
                    self.logger.info("Client %s disconnected: %s", addr, exc)
                finally:
                    self.client_socket = None
                    # Discovery makes a short TCP connection without sending a mode.
                    if session_started and self.mode_callback:
                        self.mode_callback(config.STATE_IDLE)

    def send_message(self, msg_dict):
        client = self.client_socket
        if client is not None:
            try:
                with self.send_lock:
                    client.sendall((json.dumps(msg_dict) + "\n").encode("utf-8"))
            except OSError as exc:
                self.logger.info("Could not deliver status: %s", exc)
