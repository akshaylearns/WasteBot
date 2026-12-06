"""Collapse box classes to Waste while preserving the original train/valid/test assignment."""

import argparse
from collections import Counter, defaultdict
import filecmp
import hashlib
import math
from pathlib import Path
import shutil
import tempfile
import yaml


def material_test_images(root, images, source):
    """Recover material IDs from matching source images before labels were collapsed to Waste."""
    names = yaml.safe_load((source / "data.yaml").read_text())["names"]
    items = names.items() if isinstance(names, dict) else enumerate(names)
    allowed = {
        int(i): name.casefold() for i, name in items if name.casefold() in ("paper", "plastic")
    }
    if set(allowed.values()) != {"paper", "plastic"}:
        raise ValueError("The source YAML must identify paper and plastic classes")
    candidates = defaultdict(list)
    for split in ("train", "valid", "test"):
        directory = source / split / "labels"
        for label in directory.rglob("*.txt"):
            candidates[label.relative_to(directory)].append((source / split / "images", label))

    def rows(path):
        return sorted(
            (tuple(map(float, parts[1:])), int(parts[0]))
            for line in path.read_text().splitlines()
            if (parts := line.split())
        )

    selected, unknown = set(), Counter()
    unmatched = 0
    manifest = hashlib.sha256()
    for image in images:
        rel = image.relative_to(root / "test/images")
        label_name = rel.with_suffix(".txt")
        geometry = [coords for coords, _ in rows(root / "test/labels" / label_name)]
        matches = set()
        for directory, label in candidates[label_name]:
            original = directory / rel
            if original.is_file() and filecmp.cmp(image, original, shallow=False):
                original_rows = rows(label)
                original_geometry = [coords for coords, _ in original_rows]
                if original_geometry != geometry and all(len(coords) == 4 for coords in geometry):
                    # prepare() writes enclosing boxes for polygon annotations.
                    box_lines, _ = detection_labels(label)
                    original_geometry = sorted(tuple(map(float, line.split()[1:])) for line in box_lines)
                if original_geometry == geometry:
                    matches.add(tuple(i for _, i in original_rows))
        if len(matches) != 1:
            unmatched += 1
            continue
        ids = matches.pop()
        manifest.update(f"{rel.as_posix()}\t{','.join(map(str, ids))}\n".encode())
        if any(i not in allowed for i in ids):
            unknown.update(i for i in ids if i not in allowed)
        else:
            selected.add(image)
    return selected, {
        "source_classes": allowed,
        "archive_test_images": len(images),
        "eligible_images": len(selected),
        "images_with_out_of_scope_ids": len(images) - len(selected) - unmatched,
        "out_of_scope_annotation_rows_by_id": dict(unknown),
        "unmatched_or_ambiguous_images": unmatched,
        "source_material_manifest_sha256": manifest.hexdigest(),
    }


def detection_labels(label, *, classes=None):
    """Convert each YOLO polygon to its enclosing box; keep box rows as boxes."""
    boxes, polygons = [], 0
    for index, line in enumerate(label.read_text().splitlines(), 1):
        parts = line.split()
        if not parts:
            continue
        if not parts[0].isdigit() or (classes is not None and int(parts[0]) >= classes):
            raise ValueError(f"Invalid class in {label}:{index}")
        values = list(map(float, parts[1:]))
        if not all(math.isfinite(v) and 0 <= v <= 1 for v in values):
            raise ValueError(f"Invalid normalized coordinates in {label}:{index}")
        if len(values) == 4:
            box = values
        elif len(values) >= 6 and len(values) % 2 == 0:
            xs, ys = values[::2], values[1::2]
            box = [
                (min(xs) + max(xs)) / 2,
                (min(ys) + max(ys)) / 2,
                max(xs) - min(xs),
                max(ys) - min(ys),
            ]
            polygons += 1
        else:
            raise ValueError(f"Expected a box or a polygon in {label}:{index}")
        if min(box[2:]) <= 0:
            raise ValueError(f"Degenerate box in {label}:{index}")
        class_id = 0 if classes is None else int(parts[0])
        boxes.append(" ".join([str(class_id), *map(str, box)]) + "\n")
    return boxes, polygons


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
                lines, _ = detection_labels(label)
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
