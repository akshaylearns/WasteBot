"""Fine-tune a pretrained YOLOv8 detector in two phases and export a fixed-size deployment graph."""

import argparse
from pathlib import Path

from ultralytics import YOLO
import yaml

ROOT = Path(__file__).resolve().parent


def train(args):
    data = str(args.data.resolve(strict=True))
    names = yaml.safe_load(args.data.read_text())["names"]
    if len(names) != 1 or names[0].lower() != "waste":
        raise ValueError("The deployed detector expects a single class named Waste")
    common = dict(
        data=data,
        imgsz=640,
        batch=args.batch,
        workers=0,
        device=args.device,
        project=str(args.output.resolve()),
        optimizer="AdamW",
        seed=42,
    )
    head = YOLO(args.weights)
    head.train(**common, name="frozen", freeze=10, epochs=args.head_epochs, lr0=0.001)
    # trainer.best resolves the actual run directory even when Ultralytics increments its name.
    head_best = Path(head.trainer.best)
    fine = YOLO(str(head_best))
    fine.train(**common, name="fine", freeze=0, epochs=args.fine_epochs, lr0=0.0001)
    # Select with validation data. The held-out test split is used only for reporting.
    best = None
    best_score = -1.0
    for path in (head_best, Path(fine.trainer.best)):
        candidate = YOLO(str(path))
        score = candidate.val(
            data=data,
            split="val",
            imgsz=640,
            batch=args.batch,
            device=args.device,
            workers=0,
            plots=False,
            project=common["project"],
        ).box.map
        if score > best_score:
            best, best_score = candidate, score
    if len(best.names) != 1 or best.names[0].lower() != "waste":
        raise ValueError("The deployed detector expects a single class named Waste")
    exported = best.export(
        format="onnx",
        imgsz=640,
        batch=1,
        dynamic=False,
        nms=False,
        half=False,
        opset=12,
        simplify=False,
        device="cpu",
    )
    print("Selected checkpoint:", best.ckpt_path)
    print("Exported ONNX:", exported)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--weights", default="yolov8m.pt")
    parser.add_argument("--data", type=Path, default=ROOT / "WasteDataset/data.yaml")
    parser.add_argument("--output", type=Path, default=ROOT / "runs")
    parser.add_argument("--head-epochs", type=int, default=50)
    parser.add_argument("--fine-epochs", type=int, default=30)
    parser.add_argument("--batch", type=int, default=4)
    parser.add_argument("--device", default=None, help="cpu or a CUDA device index")
    args = parser.parse_args()
    if min(args.head_epochs, args.fine_epochs, args.batch) < 1:
        parser.error("Epochs and batch size must be positive")
    train(args)
