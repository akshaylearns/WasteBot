"""Evaluate Keras and FP32 TFLite on identical labeled test crops, including partial final batches."""

import argparse
import hashlib
import json
from pathlib import Path

import cv2
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from sklearn.metrics import classification_report, confusion_matrix, ConfusionMatrixDisplay
from tensorflow import keras
from ai_edge_litert.interpreter import Interpreter

ROOT = Path(__file__).resolve().parent


def evaluate(args):
    mapping = json.loads(args.labels.read_text())
    classes = sorted(mapping, key=mapping.get)
    if [mapping[c] for c in classes] != list(range(len(classes))) or not classes:
        raise ValueError("Class indices must be consecutive from zero")
    test = args.data / "test"
    extra = {p.name for p in test.iterdir() if p.is_dir()} - set(classes)
    if extra:
        raise ValueError(f"Unexpected test classes: {extra}")
    files = [
        (p, i)
        for i, c in enumerate(classes)
        for p in sorted((test / c).rglob("*"))
        if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".bmp", ".webp"}
    ]
    if not files:
        raise ValueError("No labeled test images")
    model = keras.models.load_model(args.keras, compile=False)
    lite = Interpreter(model_path=str(args.tflite))
    lite.allocate_tensors()
    inp, out = lite.get_input_details()[0], lite.get_output_details()[0]
    if (
        list(inp["shape"]) != [1, 224, 224, 3]
        or inp["dtype"] != np.float32
        or out["dtype"] != np.float32
    ):
        raise ValueError("Expected the WasteBot 224×224 RGB FP32 export")
    if model.output_shape[-1] != len(classes) or out["shape"][-1] != len(classes):
        raise ValueError("Model output and class index counts differ")
    true, keras_pred, lite_pred = [], [], []
    for start in range(0, len(files), args.batch):
        images = []
        for path, label in files[start : start + args.batch]:
            bgr = cv2.imread(str(path))
            if bgr is None:
                raise ValueError(f"Cannot decode {path}")
            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
            images.append(cv2.resize(rgb, (224, 224)).astype(np.float32) / 255.0)
            true.append(label)
        batch = np.stack(images)
        keras_pred.extend(np.argmax(model(batch, training=False).numpy(), axis=1))
        for image in batch:
            lite.set_tensor(inp["index"], image[None])
            lite.invoke()
            lite_pred.append(np.argmax(lite.get_tensor(out["index"])[0]))
    args.output.mkdir(parents=True, exist_ok=True)
    metrics = {
        "test_images": len(true),
        "keras_tflite_agreement": float(np.mean(np.equal(keras_pred, lite_pred))),
    }
    ids = list(range(len(classes)))
    # Existing experiments trained on these original folders. Reject their byte-identical
    # copies from the secondary test score, and count each remaining test image once.
    seen = set()
    for split in ("train", "valid"):
        directory = args.data / split
        if not directory.is_dir():
            raise ValueError(f"Provide {directory} to check test-set overlap")
        for path in directory.rglob("*"):
            if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".bmp", ".webp"}:
                seen.add(hashlib.sha256(path.read_bytes()).digest())
    keep = []
    for i, (path, _) in enumerate(files):
        digest = hashlib.sha256(path.read_bytes()).digest()
        if digest not in seen:
            keep.append(i)
        seen.add(digest)
    metrics["distinct_test_images_absent_from_train_and_valid"] = len(keep)
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    for ax, (name, pred) in zip(
        axes, (("keras_model", keras_pred), ("tflite_fp32_model", lite_pred))
    ):
        matrix = confusion_matrix(true, pred, labels=ids)
        metrics[name] = {
            "test_accuracy": float(np.mean(np.equal(true, pred))),
            "classification_report": classification_report(
                true, pred, labels=ids, target_names=classes, zero_division=0, output_dict=True
            ),
            "confusion_matrix": matrix.tolist(),
        }
        if keep:
            actual, predicted = np.array(true)[keep], np.array(pred)[keep]
            metrics[name]["excluding_known_duplicates"] = {
                "correct": int(np.sum(actual == predicted)),
                "total": len(keep),
                "accuracy": float(np.mean(actual == predicted)),
                "confusion_matrix": confusion_matrix(actual, predicted, labels=ids).tolist(),
            }
            print(name, "excluding known duplicates:", metrics[name]["excluding_known_duplicates"])
        ConfusionMatrixDisplay(matrix, display_labels=classes).plot(ax=ax, colorbar=False)
        ax.set_title(name)
        print(name, metrics[name]["test_accuracy"], "n =", len(true))
    fig.tight_layout()
    fig.savefig(args.output / "confusion_matrix_v2.png")
    plt.close(fig)
    (args.output / "evaluation_metrics_v2.json").write_text(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "Dataset")
    parser.add_argument("--keras", type=Path, default=ROOT / "runs/v2/waste_classifier_v2.keras")
    parser.add_argument(
        "--tflite", type=Path, default=ROOT / "runs/v2/waste_classifier_v2_fp32.tflite"
    )
    parser.add_argument("--labels", type=Path, default=ROOT / "class_indices_v2.json")
    parser.add_argument("--output", type=Path, default=ROOT / "runs/evaluation")
    parser.add_argument("--batch", type=int, default=32)
    args = parser.parse_args()
    if args.batch < 1:
        parser.error("Batch size must be positive")
    evaluate(args)
