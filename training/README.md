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

To remove exact copies from the classifier archive, give the cleaner a new directory. It keeps one byte-identical image, prioritizing train, then valid, then test. It excludes groups whose identical bytes have conflicting class labels. For a new performance benchmark, assign all variants of an original photo, object or capture session to one split before training. The cleaner alone leaves re-encoded variants across splits.

```sh
python training/check_splits.py /path/to/classifier/Dataset --clean-classifier /path/to/clean/Dataset
```

## MobileNetV2

The data layout is `Dataset/{train,valid,test}/{Metal,Paper,Plastic}/`. The training split needs examples of all three classes. Evaluation uses ground-truth paper and plastic only. Metal ground-truth images are excluded because the team had too few suitable metal examples. The confusion matrix retains the three model output columns so a prediction of metal on paper or plastic is counted as an error. Its metal ground-truth row is zero.

```sh
python training/mobilenet/train_mobilenet_v2.py --data /path/to/clean/Dataset
python training/mobilenet/evaluate_all_v2.py --data /path/to/clean/Dataset
```

The trainer fits a new head on ImageNet weights, then fine-tunes upper convolutional layers while keeping the backbone’s batch-normalization statistics fixed. For new models an internal rescaling layer supplies the pretrained backbone with its expected input range. The external RGB 0–1 contract stays compatible with the Pi. Early stopping in phase one determines the actual start of phase two. Both phases compete for the same best validation-loss checkpoint, which supplies both Keras and FP32 TFLite exports. Use a new `--output` directory for each run. [Keras transfer learning guide](https://keras.io/guides/transfer_learning/)

The evaluator gives Keras and TFLite the same OpenCV resize and RGB 0–1 scaling used by the Pi and includes the partial last batch. It checks the deployed label order and scores the highest-probability class on each labeled image. On the rover, the image is a detector crop and a confidence threshold of 0.70 can reject a prediction.

Both archive evaluators report three views of the eligible paper and plastic images. The first includes every eligible test file. The second keeps one test image per SHA-256 digest and drops any digest present in the supplied train or validation folders. The third also joins files with the same case-insensitive basename before a recognized `.rf.<32 hex digits>` export suffix. Exact copies can connect aliases with different names. The first file in sorted order represents each remaining group, and only eligible representatives are scored. The classifier excludes groups with conflicting material labels from the filtered scores. These filename groups are a proxy for original photos. Distinct photos of one physical item can still cross splits, and reused names can group unrelated photos. Each report records hashes of the model and input manifests.

To evaluate the archived project weights from this workspace:

```sh
python training/mobilenet/evaluate_all_v2.py --data Mobilenet/Mobiledataset/Dataset --keras Mobilenet/waste_classifier_v2.keras --tflite wastebot_pi/ai/waste_classifier_v2_fp32.tflite --output training/mobilenet/runs/archive-evaluation
```

The archived Keras and Pi TFLite weights agreed on all 1,246 eligible images. Both scored 1,220 / 1,246 on the raw split, 987 / 1,008 after excluding exact duplicates and 87 / 94 after grouping apparent source photos. Of the seven mistakes in the last subset, three items were predicted as metal. The saved historical report used a different file set and included a metal row in its aggregate. Its paper and plastic rows contain 848 correct predictions from 880 examples. [Replay metrics](mobilenet/archive_replay_metrics.json) · [Historical metrics](mobilenet/evaluation_metrics_v2.json)

## YOLOv8

Start with images and YOLO annotations under `{train,valid,test}/{images,labels}`. An empty annotation file represents a background image. The preparation script preserves each split, converts each polygon to its enclosing box, keeps existing box rows intact and collapses material IDs to one Waste class. The local test set mixes polygon and box rows in seven files. Converting each row separately preserves the meaning of both formats. The original preparation script pooled and randomly re-split the test data.

```sh
python training/yolo/prepare_waste_dataset.py /path/to/labeled-source training/yolo/WasteDataset
python training/check_splits.py training/yolo/WasteDataset
python training/yolo/train_and_export_waste.py --weights yolov8m.pt --data training/yolo/WasteDataset/data.yaml
python training/yolo/evaluate_detector.py --model wastebot_pi/ai/yolov8.onnx --data training/yolo/WasteDataset/data.yaml --material-source /path/to/labeled-source
```

The trainer freezes the first ten YOLO modules, fine-tunes from the checkpoint produced by that particular run, and compares the two checkpoints on validation mAP50–95. It exports the winner at the Pi’s fixed 640 × 640 input size. The original fast example trained at 160 pixels for one epoch. The archived two-stage scripts hard-coded workstation paths and checkpoint folder names, which could select an older run. The revised entry point accepts `--weights`, `--device`, phase lengths and batch size. A local pretrained checkpoint avoids a first-run download.

To reproduce the detector replay using the original local archive, run the following command. The archive YAML refers to the training workstation. The explicit archive root supplies the current location. The evaluator reads the annotations into a fresh temporary copy, checks that every test image was scored, and recomputes precision–recall curves for each filtered subset.

```sh
python training/yolo/evaluate_detector.py --model wastebot_pi/ai/yolov8.onnx --data Yolofinal/WasteDataset/data.yaml --archive-root Yolofinal/WasteDataset --material-source Yolofinal/CombinedDataset
```

The material check matches image bytes and annotation coordinates across the original splits. Of 1,686 test images, 1,293 had only the documented paper and plastic IDs. The other 393 contained 740 rows with ID 22, whose material the YAML does not identify. The evaluator drops the entire affected image so its objects cannot become unlabeled background. The one-class detector has no material-specific outputs. [Verified detector results](yolo/archive_replay_metrics.json)

mAP50 measures average precision at a box overlap (IoU) of 0.50. mAP50–95 averages across IoU thresholds from 0.50 to 0.95. Ultralytics uses a confidence floor of 0.001 for the curves, NMS IoU 0.70, and at most 300 detections per image. Its summary precision and recall use the F1-selected operating point. The Pi uses confidence 0.35 and NMS IoU 0.45. The archive has no empty-scene test images, so it cannot establish a false-alarm rate on an empty floor. [Ultralytics validation documentation](https://docs.ultralytics.com/modes/val/)

The old `eval_summary.txt` scored PyTorch and TFLite versions of a two-material detector. The Pi loads a one-class ONNX graph. Its SHA-256 differs from all three detector ONNX exports in the training archive. The archived split can be replayed against the deployed file, but its exact original training membership has not been established.
