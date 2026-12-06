"""Select reproducible archive test subsets without consulting predictions."""

import hashlib
import re
from collections import defaultdict

EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".webp"}
# The archive exporter appends a distinct 32-hex suffix to variants of one named source.
EXPORT_NAME = re.compile(r"(.+)\.rf\.[0-9a-f]{32}(?:_\d+)?", re.IGNORECASE)


def image_files(directory):
    paths = sorted(
        (p for p in directory.rglob("*") if p.suffix.lower() in EXTENSIONS),
        key=lambda p: (p.as_posix().casefold(), p.as_posix()),
    )
    if not paths:
        raise ValueError(f"No reference images in {directory}")
    return paths


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def select_test_subsets(root, splits, *, classifier=False):
    """Join exact copies and known filename variants, including transitive aliases."""
    parent = {}

    def group(key):
        parent.setdefault(key, key)
        while parent[key] != key:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key

    records = []
    split_hashes = {}
    for split, paths in splits.items():
        manifest = hashlib.sha256()
        for path in paths:
            digest = sha256(path)
            rel = path.relative_to(root).as_posix()
            match = EXPORT_NAME.fullmatch(path.stem)
            if match:
                parent[group("source:" + match[1].casefold())] = group(digest)
            label = path.relative_to(root / split).parts[0] if classifier else None
            records.append((split, path, digest, label))
            manifest.update(f"{rel}\t{digest}\n".encode())
        split_hashes[split] = manifest.hexdigest()

    result = {}
    for name, use_source in (("exact", False), ("source", True)):
        reference, labels = set(), defaultdict(set)
        candidates = []
        for split, path, digest, label in records:
            key = group(digest) if use_source else digest
            labels[key].add(label)
            if split == "test":
                candidates.append((key, path))
            else:
                reference.add(key)
        selected = set()
        for key, path in candidates:
            if key not in reference and len(labels[key]) == 1:
                selected.add(path)
                reference.add(key)
        result[name] = selected
    return result, split_hashes
