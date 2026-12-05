# Training and testing the vision models

The deployed YOLOv8 graph locates one class, Waste. MobileNetV2 assigns metal, paper or plastic to the detected crop. The Pi can sort paper and plastic into its basket. Both deployed weights remain the original project artifacts. New training runs write to separate folders.

Run the examples from the repository root. For a Python 3.11 or 3.12 training environment, install `training/requirements.txt`. Datasets are local inputs. The Pi and the phone need no training environment.

## Check the split first

```sh
python training/check_splits.py /path/to/classifier/Dataset
python training/check_splits.py /path/to/WasteDataset
```

This check compares SHA-256 hashes across train, valid and test and exits with status 1 if a hash crosses a split. A hash can appear in all three comparisons.

| Local archive | Train / valid / test image counts | Train–valid shared hashes | Train–test | Valid–test |
| --- | --- | ---: | ---: | ---: |
| MobileNet material images | 13,335 / 1,665 / 1,670 | 307 | 312 | 42 |
| YOLO Waste bounding boxes | 11,800 / 3,372 / 1,686 | 573 | 317 | 113 |

To build a separate classifier dataset suitable for retraining, give the cleaner a new directory. It keeps one byte-identical image, prioritizing train, then valid, then test. It excludes groups whose identical bytes have conflicting class labels. Visually similar frames, re-encodings and different views of the same physical object require grouping by capture session or source object before splitting.

```sh
python training/check_splits.py /path/to/classifier/Dataset --clean-classifier /path/to/clean/Dataset
```

## MobileNetV2

The data layout is `Dataset/{train,valid,test}/{Metal,Paper,Plastic}/`. The training split needs examples of all three classes. The evaluator keeps all three rows and columns in the confusion matrix when a test class is absent.

```sh
python training/mobilenet/train_mobilenet_v2.py --data /path/to/clean/Dataset
python training/mobilenet/evaluate_all_v2.py --data /path/to/clean/Dataset
```

The trainer fits a new head on ImageNet weights, then fine-tunes upper convolutional layers while keeping the backbone’s batch-normalization statistics fixed. For new models an internal rescaling layer supplies the pretrained backbone with its expected input range. The external RGB 0–1 contract stays compatible with the Pi. Early stopping in phase one determines the actual start of phase two. Both phases compete for the same best validation-loss checkpoint, which supplies both Keras and FP32 TFLite exports. Use a new `--output` directory for each run. [Keras transfer learning guide](https://keras.io/guides/transfer_learning/)

The evaluator reads each test image once for inference and gives both models the same OpenCV RGB resize and scaling as the Pi. It records test accuracy, per-class support, confusion matrices, and agreement. It also reports a second score using one copy of each test image absent from the supplied training and validation folders. This comparison requires the original training and validation files for the weights being checked. A partial last batch is included.

To evaluate the archived project weights from this workspace:

```sh
python training/mobilenet/evaluate_all_v2.py --data Mobilenet/Mobiledataset/Dataset --keras Mobilenet/waste_classifier_v2.keras --tflite wastebot_pi/ai/waste_classifier_v2_fp32.tflite --output training/mobilenet/runs/archive-evaluation
```

The archived Keras and Pi TFLite weights predicted the same class on every image. Both classified 1,634 of 1,670 correctly (97.84%) and 1,265 of 1,296 correctly (97.61%) after excluding exact duplicates. The report's 1,056-image evaluation used a different set. The archives do not establish which capture sessions supplied every image. [Replay metrics](mobilenet/archive_replay_metrics.json) · [Historical metrics](mobilenet/evaluation_metrics_v2.json)

## YOLOv8

Start with YOLO detection images and corresponding box labels under `{train,valid,test}/{images,labels}`. An empty label file represents a background image. The preparation script preserves each split and relative filename, validates box coordinates, and collapses the material IDs to a single Waste class. It writes a portable dataset YAML into a new directory. The original preparation script pooled and randomly re-split the test data.

```sh
python training/yolo/prepare_waste_dataset.py /path/to/labeled-source training/yolo/WasteDataset
python training/check_splits.py training/yolo/WasteDataset
python training/yolo/train_and_export_waste.py --weights yolov8m.pt --data training/yolo/WasteDataset/data.yaml
python training/yolo/evaluate_detector.py --model wastebot_pi/ai/yolov8.onnx --data training/yolo/WasteDataset/data.yaml
```

The trainer freezes the first ten YOLO modules, fine-tunes from the checkpoint produced by that particular run, and compares the two checkpoints on validation mAP50–95. It exports the winner at the Pi’s fixed 640 × 640 input size. The original fast example trained at 160 pixels for one epoch. The archived two-stage scripts hard-coded workstation paths and checkpoint folder names, which could select an older run. The revised entry point accepts `--weights`, `--device`, phase lengths and batch size. A local pretrained checkpoint avoids a first-run download.

The separate evaluator checks label order and uses the test split explicitly for either a PyTorch checkpoint or the actual ONNX export. It writes mAP50, mAP50–95, precision and recall into the evaluation run’s `test_metrics.json`. When comparing exports, use the same test manifest and image size. [Ultralytics validation documentation](https://docs.ultralytics.com/modes/val/)
