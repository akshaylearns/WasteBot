"""Score a selected PyTorch checkpoint or its deployed ONNX export on held-out YOLO boxes."""

import argparse
import hashlib
import json
import shutil
import sys
import tempfile
from functools import partial
from pathlib import Path

import ultralytics
from ultralytics import YOLO
from ultralytics.models.yolo.detect import DetectionValidator
from ultralytics.utils.metrics import DetMetrics
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from evaluation_sets import image_files, sha256, select_test_subsets
from prepare_waste_dataset import detection_labels, material_test_images


def scores(result, count):
    boxes = int(result.nt_per_class.sum()) if result.nt_per_class is not None else 0
    return {
        "images": count,
        "boxes": boxes,
        "mAP50": float(result.box.map50) if boxes else None,
        "mAP50_95": float(result.box.map) if boxes else None,
        "precision": float(result.box.mp) if boxes else None,
        "recall": float(result.box.mr) if boxes else None,
    }


class ArchiveValidator(DetectionValidator):
    """Calculate each subset's AP from its own per-image matches in the same inference pass."""

    def __init__(self, *, labels, subsets, **kwargs):
        super().__init__(**kwargs)
        self.subsets = subsets
        self.image_order = []
        self.labels = labels

    def init_metrics(self, model):
        super().init_metrics(model)
        session = getattr(model, "session", None)
        if session is not None:
            import onnxruntime

            self.metrics.onnx_runtime = {
                "version": onnxruntime.__version__,
                "providers": session.get_providers(),
            }
        classes = [self.names[i] for i in range(len(self.names))]
        if [x.casefold() for x in self.labels] != [x.casefold() for x in classes]:
            raise ValueError(f"Class mismatch: dataset {self.labels}, detector {classes}")

    def update_metrics(self, preds, batch):
        super().update_metrics(preds, batch)
        self.image_order.extend(Path(p).resolve() for p in batch["im_file"])

    def get_stats(self):
        if self.subsets is None:
            self.metrics.test_images = len(self.image_order)
            return super().get_stats()
        if (
            len(self.image_order) != len(self.subsets["all"])
            or set(self.image_order) != self.subsets["all"]
        ):
            raise ValueError("Validator skipped or repeated a declared test image")
        reports = {}
        for name in ("exact", "source"):
            indices = [i for i, path in enumerate(self.image_order) if path in self.subsets[name]]
            subset = DetMetrics(names=self.names)
            for i in indices:
                subset.update_stats({key: values[i] for key, values in self.metrics.stats.items()})
            if indices and any(len(x) for x in subset.stats["target_cls"]):
                subset.process()
            reports[name] = scores(subset, len(indices))
        self.metrics.archive_subsets = reports
        self.metrics.test_images = len(self.image_order)
        return super().get_stats()


def archive_view(root, dataset, destination, material_source):
    """Build a fresh test-only copy so stale label caches and workstation paths cannot affect scoring."""
    split_dirs = {"train": "train/images", "val": "valid/images", "test": "test/images"}
    if any(dataset.get(k) != v for k, v in split_dirs.items()):
        raise ValueError(
            "Archive audit expects train/images, valid/images and test/images in the YAML"
        )
    splits = {s: image_files(root / s / "images") for s in ("train", "valid", "test")}
    selections, hashes = select_test_subsets(root, splits)
    test_images = splits["test"]
    material_info = None
    if material_source is not None:
        eligible, material_info = material_test_images(root, test_images, material_source)
        test_images = [p for p in test_images if p in eligible]
        if not test_images:
            raise ValueError(
                "No test images could be verified against the paper and plastic source labels"
            )
    manifest = hashlib.sha256()
    counts = {"annotation_rows": 0, "polygon_rows": 0, "background_images": 0, "mixed_images": 0}
    views = {"all": set(), "exact": set(), "source": set()}
    for original in test_images:
        image = destination / original.relative_to(root)
        relative = original.relative_to(root / "test/images").with_suffix(".txt")
        label = root / "test/labels" / relative
        if not label.is_file():
            raise ValueError(
                f"Missing annotation for {original.name} (use an empty file for background)"
            )
        manifest.update(f"{relative.as_posix()}\t{sha256(label)}\n".encode())
        image.parent.mkdir(parents=True, exist_ok=True)
        annotation = destination / "test/labels" / relative
        annotation.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(original, image)
        boxes, polygons = detection_labels(label, classes=len(dataset["names"]))
        counts["annotation_rows"] += len(boxes)
        counts["polygon_rows"] += polygons
        counts["background_images"] += not boxes
        counts["mixed_images"] += 0 < polygons < len(boxes)
        annotation.write_text("".join(boxes))
        views["all"].add(image)
        for key, selected in selections.items():
            if original in selected:
                views[key].add(image)
    data = destination / "data.yaml"
    data.write_text(
        yaml.safe_dump(
            {
                "path": destination.as_posix(),
                "train": (root / "train/images").as_posix(),
                "val": (root / "valid/images").as_posix(),
                "test": "test/images",
                "names": dataset["names"],
            }
        )
    )
    hashes["test_labels"] = manifest.hexdigest()
    return data, views, hashes, counts, material_info


def evaluate(args):
    data = args.data.resolve(strict=True)
    dataset = yaml.safe_load(data.read_text())
    model = YOLO(str(args.model.resolve(strict=True)), task="detect")
    names = dataset["names"]
    labels = [names[i] for i in range(len(names))]
    if not dataset.get("test"):
        raise ValueError("An explicit test split is required")
    archive_root = args.archive_root
    if (
        archive_root is None
        and not dataset.get("path")
        and dataset["test"] == "test/images"
        and dataset.get("train") == "train/images"
        and dataset.get("val") == "valid/images"
    ):
        archive_root = data.parent
    args.output.mkdir(parents=True, exist_ok=True)
    audit = {}
    if args.material_source is not None and not archive_root:
        raise ValueError(
            "Specify the standard archive layout with --archive-root for a material audit"
        )
    with tempfile.TemporaryDirectory(dir=args.output.resolve()) as temp:
        subsets = None
        if archive_root:
            data, subsets, hashes, counts, material_info = archive_view(
                archive_root.resolve(strict=True), dataset, Path(temp), args.material_source
            )
            audit["manifest_sha256"] = hashes
            audit["annotations"] = counts
            if material_info is not None:
                audit["material_selection"] = material_info
        result = model.val(
            validator=partial(ArchiveValidator, labels=labels, subsets=subsets),
            data=str(data),
            split="test",
            imgsz=640,
            device=args.device,
            batch=1 if args.model.suffix.lower() == ".onnx" else args.batch,
            workers=0,
            project=str(args.output.resolve()),
            name="test",
            plots=False,
            conf=0.001,
            iou=0.7,
            max_det=300,
            half=False,
        )
    if subsets is not None:
        audit["subsets"] = result.archive_subsets
    if hasattr(result, "onnx_runtime"):
        audit["onnx_runtime"] = result.onnx_runtime
    metrics = {
        "split": "test",
        "model": args.model.name,
        "model_sha256": sha256(args.model),
        "classes": [result.names[i] for i in range(len(result.names))],
        "ultralytics_version": ultralytics.__version__,
        "image_size": 640,
        "confidence_floor": 0.001,
        "nms_iou": 0.7,
        "max_detections": 300,
        **scores(result, result.test_images),
        **audit,
    }
    (Path(result.save_dir) / "test_metrics.json").write_text(json.dumps(metrics, indent=2))
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument(
        "--material-source",
        type=Path,
        help="Original material-labeled dataset. Exclude entire test images with unresolved or out-of-scope annotations.",
    )
    parser.add_argument(
        "--archive-root",
        type=Path,
        help="Audit the supplied train, valid and test folders and score exact/source-filtered subsets",
    )
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent / "runs")
    parser.add_argument("--batch", type=int, default=4)
    parser.add_argument("--device", default="cpu")
    evaluate(parser.parse_args())
