"""Regression checks for the archive's mixed labels and overlapping image splits."""

import tempfile
import unittest
from pathlib import Path

from evaluation_sets import image_files, select_test_subsets
from yolo.prepare_waste_dataset import detection_labels, material_test_images


class ArchiveEvaluationTests(unittest.TestCase):
    def test_aliases_and_conflicting_labels(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)

            def image(split, label, source, sequence, content):
                path = root / split / label / f"{source}.rf.{sequence:032x}.jpg"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
                return path

            image("train", "Paper", "a", 1, b"train")
            image("valid", "Plastic", "v", 1, b"valid")
            image("test", "Paper", "alias", 1, b"train")
            alias = image("test", "Paper", "alias", 2, b"edited")
            first = image("test", "Paper", "new", 1, b"new")
            second = image("test", "Paper", "new", 2, b"new variant")
            image("test", "Paper", "conflict", 1, b"ambiguous")
            image("test", "Metal", "conflict", 2, b"ambiguous")
            splits = {s: image_files(root / s) for s in ("train", "valid", "test")}
            selected, _ = select_test_subsets(root, splits, classifier=True)
            self.assertEqual(selected["exact"], {alias, first, second})
            self.assertEqual(selected["source"], {first})

    def test_mixed_polygon_and_box_rows(self):
        with tempfile.TemporaryDirectory() as temp:
            label = Path(temp) / "mixed.txt"
            label.write_text("1 0.5 0.5 0.25 0.5\n0 0 0 1 0 1 1\n")
            boxes, polygons = detection_labels(label, classes=2)
            self.assertEqual(polygons, 1)
            self.assertEqual(boxes, ["1 0.5 0.5 0.25 0.5\n", "0 0.5 0.5 1.0 1.0\n"])
            self.assertTrue(detection_labels(label)[0][0].startswith("0 "))
            with self.assertRaises(ValueError):
                detection_labels(label, classes=1)
            label.write_text("")
            self.assertEqual(detection_labels(label), ([], 0))
            label.write_text("0 0 0 0 0 0 0\n")
            with self.assertRaises(ValueError):
                detection_labels(label)

    def test_collapsed_waste_labels_require_matching_material_sources(self):
        with tempfile.TemporaryDirectory() as temp:
            root, source = Path(temp) / "waste", Path(temp) / "original"
            for base, split in ((root, "test"), (source, "train")):
                for kind in ("images", "labels"):
                    (base / split / kind).mkdir(parents=True)
            (source / "data.yaml").write_text("names: [paper, plastic]\n")
            images = []
            for name, class_id in (
                ("paper", 0),
                ("plastic", 1),
                ("unknown", 22),
                ("wrong-photo", 0),
            ):
                image = root / "test/images" / (name + ".jpg")
                image.write_bytes(name.encode())
                images.append(image)
                (source / "train/images" / image.name).write_bytes(
                    b"different" if name == "wrong-photo" else image.read_bytes()
                )
                coords = " 0.5 0.5 0.2 0.2\n"
                (root / "test/labels" / (name + ".txt")).write_text("0" + coords)
                (source / "train/labels" / (name + ".txt")).write_text(str(class_id) + coords)
            # A newly prepared archive stores boxes, while its source may still store polygons.
            (root / "test/labels/plastic.txt").write_text("0 0.5 0.5 1 1\n")
            (source / "train/labels/plastic.txt").write_text("1 0 0 1 0 1 1\n")
            selected, info = material_test_images(root, images, source)
            self.assertEqual(selected, set(images[:2]))
            self.assertEqual(info["out_of_scope_annotation_rows_by_id"], {22: 1})
            self.assertEqual(info["unmatched_or_ambiguous_images"], 1)
