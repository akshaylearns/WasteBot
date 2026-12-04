import logging

import cv2
import numpy as np

import config
from .camera import Camera
from .mobilenet_classifier import WasteClassifier
from .yolo_detector import WasteDetector


class AIManager:
    def __init__(self):
        self.logger = logging.getLogger("AIManager")
        self.camera = Camera()
        self.detector = WasteDetector()
        self.classifier = WasteClassifier()

    def start(self):
        self.camera.start()

    def stop(self):
        self.camera.stop()

    def run_mobilenet_roi(self, frame=None):
        if frame is None:
            frame = self.camera.get_frame()
        if frame is None:
            return None
        h, w = frame.shape[:2]
        x, y = max(0, (w - 300) // 2), max(0, (h - 300) // 2)
        crop = frame[y:y + 300, x:x + 300]
        if np.std(cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)) < config.ROI_MIN_VARIANCE:
            return None
        return self.classifier.predict(crop)

    def run_yolo(self):
        frame = self.camera.get_frame()
        if frame is None:
            return []
        detections = self.detector.detect(frame)
        for target in detections:
            target["frame"] = frame
        return sorted(detections, key=lambda d: (d["bbox"][2] - d["bbox"][0]) *
                      (d["bbox"][3] - d["bbox"][1]), reverse=True)

    def classify_crop(self, bbox, frame=None):
        if frame is None:
            frame = self.camera.get_frame()
        if frame is None:
            return "UNKNOWN"
        h, w = frame.shape[:2]
        x1, y1, x2, y2 = bbox
        if min(w, x2) <= max(0, x1) or min(h, y2) <= max(0, y1):
            return "UNKNOWN"
        result = self.classifier.predict(frame[max(0, y1):min(h, y2), max(0, x1):min(w, x2)])
        if result and result["confidence"] >= config.MOBILENET_CONF_THRESHOLD:
            return result["label"]
        return "UNKNOWN"
