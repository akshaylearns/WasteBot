import threading

import cv2
import numpy as np
from flask import Flask, Response
from werkzeug.serving import make_server

import config


class VideoStreamer:
    def __init__(self, camera, host="0.0.0.0", port=5001):
        self.camera = camera
        self.host = host
        self.port = port
        self.state_machine = None
        self.server = None
        self.stopped = threading.Event()
        self.app = Flask(__name__)
        self.app.add_url_rule("/video_feed", view_func=self.video_feed)

    def set_state_machine(self, sm):
        self.state_machine = sm

    @staticmethod
    def _jpeg_chunk(frame):
        ok, encoded = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 80])
        if not ok:
            return None
        data = encoded.tobytes()
        return (b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: " +
                str(len(data)).encode() + b"\r\n\r\n" + data + b"\r\n")

    def _frames(self):
        blank = np.zeros((480, 640, 3), dtype=np.uint8)
        cv2.putText(blank, "Video paused outside Active mode", (40, 240),
                    cv2.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
        paused = self._jpeg_chunk(blank)
        while not self.stopped.is_set():
            if self.state_machine and self.state_machine.state not in (config.STATE_ACTIVE, config.STATE_ARM):
                yield paused
                self.stopped.wait(1)
            else:
                frame = self.camera.get_frame()
                if frame is not None:
                    chunk = self._jpeg_chunk(frame)
                    if chunk:
                        yield chunk
                self.stopped.wait(0.04)

    def video_feed(self):
        return Response(self._frames(), mimetype="multipart/x-mixed-replace; boundary=frame")

    def start(self):
        self.stopped.clear()
        self.server = make_server(self.host, self.port, self.app, threaded=True)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def stop(self):
        self.stopped.set()
        if self.server:
            self.server.shutdown()
            self.server.server_close()
            self.thread.join()
