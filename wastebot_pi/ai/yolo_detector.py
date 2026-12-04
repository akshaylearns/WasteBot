import logging

import cv2
import numpy as np

import config


class WasteDetector:
    def __init__(self, model_path=config.YOLO_MODEL_PATH):
        self.logger = logging.getLogger("WasteDetector")
        self.net = cv2.dnn.readNetFromONNX(str(model_path))

    def detect(self, frame):
        if frame is None or not frame.size:
            return []
        if frame.shape[2] == 4:
            frame = cv2.cvtColor(frame, cv2.COLOR_BGRA2BGR)
        height, width = frame.shape[:2]
        side = 640
        gain = min(side / width, side / height)
        w, h = max(1, round(width * gain)), max(1, round(height * gain))
        left, top = (side - w) // 2, (side - h) // 2
        canvas = np.full((side, side, 3), 114, dtype=np.uint8)
        canvas[top:top + h, left:left + w] = cv2.resize(frame, (w, h))
        self.net.setInput(cv2.dnn.blobFromImage(canvas, 1 / 255.0, swapRB=True))
        rows = self.net.forward()[0].T
        scores = rows[:, 4:].max(axis=1)
        selected = scores > config.YOLO_CONF_THRESHOLD
        boxes, confidences = [], []
        for (cx, cy, bw, bh), score in zip(rows[selected, :4], scores[selected]):
            x1 = max(0, round((cx - bw / 2 - left) / gain))
            y1 = max(0, round((cy - bh / 2 - top) / gain))
            x2 = min(width, round((cx + bw / 2 - left) / gain))
            y2 = min(height, round((cy + bh / 2 - top) / gain))
            if x2 > x1 and y2 > y1:
                boxes.append([x1, y1, x2 - x1, y2 - y1])
                confidences.append(float(score))
        detections = []
        for index in np.asarray(cv2.dnn.NMSBoxes(boxes, confidences, config.YOLO_CONF_THRESHOLD, 0.45)).ravel():
            x, y, w, h = boxes[index]
            detections.append({"bbox": [x, y, x + w, y + h], "conf": confidences[index], "class": "waste"})
        return detections
