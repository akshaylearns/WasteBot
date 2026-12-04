from pathlib import Path

import cv2
import numpy as np

import config

try:
    from tflite_runtime.interpreter import Interpreter
except ImportError:
    from ai_edge_litert.interpreter import Interpreter


class WasteClassifier:
    def __init__(self, model_path=config.MOBILENET_MODEL_PATH):
        model = Path(model_path)
        self.interpreter = Interpreter(model_path=str(model))
        self.interpreter.allocate_tensors()
        self.input = self.interpreter.get_input_details()[0]
        self.output = self.interpreter.get_output_details()[0]
        # The v2 training generator uses RGB / 255 and alphabetical class indices.
        self.v2 = model.name == "waste_classifier_v2_fp32.tflite"
        self.classes = ["METAL", "PAPER", "PLASTIC"] if self.v2 else ["PAPER", "PLASTIC", "OTHER"]
        if model.name == "waste_classifier_mobilenet_int8.tflite":
            self.classes = ["METAL", "PAPER", "PLASTIC"]
        sidecar = Path(str(model) + ".classes")
        if sidecar.is_file():
            self.classes = [s.strip().upper() for s in sidecar.read_text().splitlines() if s.strip()]
        if len(self.classes) != self.output["shape"][-1]:
            raise ValueError("Classifier label count does not match its output tensor")

    def predict(self, image):
        if image is None or not image.size:
            return None
        _, height, width, _ = self.input["shape"]
        rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
        rgb = cv2.resize(rgb, (width, height)).astype(np.float32)
        dtype = self.input["dtype"]
        if np.issubdtype(dtype, np.integer):
            # Historical INT8 export embeds its input rescaling in the graph.
            scale, zero = self.input["quantization"]
            limits = np.iinfo(dtype)
            pixels = np.clip(np.rint(rgb / scale + zero), limits.min, limits.max)
        else:
            pixels = rgb / 255.0 if self.v2 else rgb / 127.5 - 1.0
        self.interpreter.set_tensor(self.input["index"], pixels[None].astype(dtype))
        self.interpreter.invoke()
        scores = self.interpreter.get_tensor(self.output["index"])[0].astype(np.float32)
        if np.issubdtype(self.output["dtype"], np.integer):
            scale, zero = self.output["quantization"]
            scores = (scores - zero) * scale
        # The supplied TFLite graphs already end in SOFTMAX.
        index = int(np.argmax(scores))
        return {"label": self.classes[index], "confidence": float(scores[index])}
