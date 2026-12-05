"""Score a selected PyTorch checkpoint or its deployed ONNX export on held-out YOLO boxes."""

import argparse
import json
from pathlib import Path

from ultralytics import YOLO
import yaml


def evaluate(args):
    data = args.data.resolve(strict=True)
    dataset = yaml.safe_load(data.read_text())
    model = YOLO(str(args.model.resolve(strict=True)), task="detect")
    names = dataset["names"]
    labels = [names[i] for i in range(len(names))]
    classes = [model.names[i] for i in range(len(model.names))]
    if [x.lower() for x in labels] != [x.lower() for x in classes]:
        raise ValueError(f"Class mismatch: dataset {labels}, detector {classes}")
    result = model.val(
        data=str(data),
        split="test",
        imgsz=640,
        device=args.device,
        batch=1 if args.model.suffix.lower() == ".onnx" else args.batch,
        workers=0,
        project=str(args.output.resolve()),
        name="test",
        plots=False,
    )
    metrics = {
        "split": "test",
        "model": args.model.name,
        "classes": classes,
        "mAP50": float(result.box.map50),
        "mAP50_95": float(result.box.map),
        "precision": float(result.box.mp),
        "recall": float(result.box.mr),
    }
    (Path(result.save_dir) / "test_metrics.json").write_text(json.dumps(metrics, indent=2))
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent / "runs")
    parser.add_argument("--batch", type=int, default=4)
    parser.add_argument("--device", default="cpu")
    evaluate(parser.parse_args())
