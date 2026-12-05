"""Collapse box classes to Waste while preserving the original train/valid/test assignment."""

import argparse
import math
from pathlib import Path
import shutil
import tempfile


def prepare(source, output):
    source, output = source.resolve(), output.resolve()
    if output.exists() or output.is_relative_to(source):
        raise ValueError("Use a new output directory outside the source dataset")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        stage = Path(tmp) / "data"
        for split in ("train", "valid", "test"):
            images = source / split / "images"
            files = sorted(
                p
                for p in images.rglob("*")
                if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
            )
            if not files:
                raise ValueError(f"No images found in {images}")
            seen = set()
            for image in files:
                rel = image.relative_to(images)
                label_name = rel.with_suffix(".txt")
                if label_name in seen:
                    raise ValueError(f"Two images use the same annotation: {split}/{label_name}")
                seen.add(label_name)
                label = source / split / "labels" / label_name
                lines = []
                for line in label.read_text().splitlines():
                    parts = line.split()
                    if not parts:
                        continue
                    if len(parts) != 5 or not parts[0].isdigit():
                        raise ValueError(f"Expected class and four YOLO coordinates in {label}")
                    box = list(map(float, parts[1:]))
                    if not all(math.isfinite(v) and 0 <= v <= 1 for v in box) or min(box[2:]) <= 0:
                        raise ValueError(f"Invalid normalized box in {label}: {line}")
                    lines.append("0 " + " ".join(parts[1:]) + "\n")
                dest = stage / split / "images" / rel
                annotation = stage / split / "labels" / label_name
                dest.parent.mkdir(parents=True, exist_ok=True)
                annotation.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(image, dest)
                annotation.write_text("".join(lines))
        (stage / "data.yaml").write_text(
            "train: train/images\nval: valid/images\ntest: test/images\nnames: [Waste]\n"
        )
        stage.rename(output)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    prepare(args.source, args.output)
