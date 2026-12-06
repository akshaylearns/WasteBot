"""Score the deployed three-output classifier on paper and plastic ground truth."""

import argparse
import json
import sys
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
sys.path.insert(0, str(ROOT.parent))
from evaluation_sets import image_files, sha256, select_test_subsets


def evaluate(args):
    mapping = json.loads(args.labels.read_text())
    classes = sorted(mapping, key=mapping.get)
    if mapping != {"Metal": 0, "Paper": 1, "Plastic": 2}:
        raise ValueError("Expected the deployed label order Metal, Paper, Plastic")
    test = args.data / "test"
    extra = {p.name for p in test.iterdir() if p.is_dir()} - set(classes)
    if extra:
        raise ValueError(f"Unexpected test classes: {extra}")
    splits = {s: image_files(args.data / s) for s in ("train", "valid", "test")}
    focus = ["Paper", "Plastic"]
    files = []
    for path in splits["test"]:
        material = path.relative_to(test).parts[0]
        if material not in mapping:
            raise ValueError(f"Test image outside the declared class folders: {path}")
        if material in focus:
            files.append((path, mapping[material]))
    if not files:
        raise ValueError("No paper or plastic test images")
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
    subsets, manifests = select_test_subsets(args.data, splits, classifier=True)
    scored_files = {p for p, _ in files}
    for selected in subsets.values():
        selected.intersection_update(scored_files)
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
        "archive_test_files": len(splits["test"]),
        "excluded_metal_test_files": len(splits["test"]) - len(true),
        "evaluated_ground_truth": focus,
        "class_order": classes,
        "model_sha256": {"keras": sha256(args.keras), "tflite": sha256(args.tflite)},
        "manifest_sha256": manifests,
        "keras_tflite_agreement": float(np.mean(np.equal(keras_pred, lite_pred))),
    }
    ids = list(range(len(classes)))
    metrics["distinct_test_images_absent_from_train_and_valid"] = len(subsets["exact"])
    fig, axes = plt.subplots(1, 2, figsize=(10, 4))
    for ax, (name, pred) in zip(
        axes, (("keras_model", keras_pred), ("tflite_fp32_model", lite_pred))
    ):
        matrix = confusion_matrix(true, pred, labels=ids)
        metrics[name] = {
            "correct": int(np.sum(np.equal(true, pred))),
            "test_accuracy": float(np.mean(np.equal(true, pred))),
            "classification_report": classification_report(
                true,
                pred,
                labels=[mapping[c] for c in focus],
                target_names=focus,
                zero_division=0,
                output_dict=True,
            ),
            "confusion_matrix": matrix.tolist(),
        }
        for key, report in (
            ("exact", "excluding_known_duplicates"),
            ("source", "excluding_source_variants"),
        ):
            keep = [i for i, (path, _) in enumerate(files) if path in subsets[key]]
            actual, predicted = np.array(true)[keep], np.array(pred)[keep]
            metrics[name][report] = {
                "correct": int(np.sum(actual == predicted)),
                "total": len(keep),
                "accuracy": float(np.mean(actual == predicted)) if keep else None,
                "confusion_matrix": confusion_matrix(actual, predicted, labels=ids).tolist(),
            }
            print(name, report, metrics[name][report])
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
