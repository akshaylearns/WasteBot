"""Count exact image duplicates across the train, validation and test folders."""

import argparse
import hashlib
import shutil
import tempfile
from collections import defaultdict
from pathlib import Path


def audit(dataset):
    hashes = {}
    for split in ("train", "valid", "test"):
        images = [
            p
            for p in (dataset / split).rglob("*")
            if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
        ]
        if not images:
            raise ValueError(f"No images in {dataset/split}")
        hashes[split] = {hashlib.sha256(p.read_bytes()).digest() for p in images}
        print(f"{split}: {len(images)} images, {len(hashes[split])} distinct")
    shared = 0
    for a, b in (("train", "valid"), ("train", "test"), ("valid", "test")):
        count = len(hashes[a] & hashes[b])
        shared += count
        print(f"{a}/{b}: {count} shared image hashes")
    return shared


def clean_classifier(dataset, output):
    """Keep one copy, prioritizing train then valid then test. Exclude contradictory labels."""
    dataset, output = dataset.resolve(), output.resolve()
    if output.exists() or output.is_relative_to(dataset):
        raise ValueError("Use a new output directory outside the original dataset")
    groups = defaultdict(list)
    classes = {"Metal", "Paper", "Plastic"}
    for split in ("train", "valid", "test"):
        directory = dataset / split
        folders = {p.name for p in directory.iterdir() if p.is_dir()}
        if not folders.issubset(classes) or not folders:
            raise ValueError(f"Expected material class folders in {directory}")
        for p in sorted(directory.rglob("*")):
            if p.suffix.lower() in {".jpg", ".jpeg", ".png", ".bmp", ".webp"}:
                relative = p.relative_to(dataset)
                groups[hashlib.sha256(p.read_bytes()).digest()].append(relative)
    output.parent.mkdir(parents=True, exist_ok=True)
    conflicts = 0
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        stage = Path(temp) / "clean"
        for split in ("train", "valid", "test"):
            for label in classes:
                (stage / split / label).mkdir(parents=True)
        for paths in groups.values():
            if len({p.parts[1] for p in paths}) > 1:
                conflicts += 1
                continue
            rel = paths[0]
            (stage / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(dataset / rel, stage / rel)
        stage.rename(output)
    print(
        f"Wrote {len(groups)-conflicts} unique classifier images. Excluded {conflicts} contradictory groups."
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument(
        "--clean-classifier", type=Path, help="Write a separate deduplicated material dataset"
    )
    args = parser.parse_args()
    if args.clean_classifier:
        clean_classifier(args.dataset, args.clean_classifier)
    else:
        raise SystemExit(1 if audit(args.dataset) else 0)
