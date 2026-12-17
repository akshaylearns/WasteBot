# WasteBot

WasteBot is a final-year hardware project for collecting and sorting dry waste. An operator drives a four-wheel chassis from a Flutter app. A Raspberry Pi 4 uses a camera and two vision models to locate an item and classify its material. A drive ESP32 controls the wheels. A second ESP32 controls the arm, gripper and sorting lid. The mechanism has destinations for **paper** and **plastic**. The classifier also has a **metal** output. An operator can release such an item manually.

![Two views of the WasteBot chassis, electronics and bin from the final project report](docs/prototype.jpg)

**Prototype status.** The team built the chassis and documented the phone-to-Pi connection. The single-ESP automatic pickup was unreliable on the physical prototype. The current software gives the operator direct control of pickup through live video and uses a fixed pose for basket delivery. Both ESP32 sketches compile. Physical grasp, direction of travel for each joint, servo limits and basket alignment need bench verification. The earlier single-controller version is available at Git commit `5824f4c`. [Design background and bench plan](docs/pickup-study.md)

[Model evaluation results](#model-evaluation-results) · [Run the app without the robot](#run-the-app-without-the-robot) · [Hardware setup](#bring-up-the-hardware) · [What goes to GitHub](#what-goes-to-github)

## Pick up and sort an item

1. In **Standby**, the stationary rover can sort a presented item by opening its lid. Choose **Activate** to drive with live video. Drive until the item is within reach.
2. Tap **Control arm**. The Pi waits for the drive ESP32 to acknowledge Stop before enabling the arm controls. Video stays live.
3. Use **Left**, **Right**, **Up** and **Down**. Each tap requests one bounded 5° jog. Left/right rotate the base, and up/down move the shoulder and coupled elbow. The arm starts folded at the upper limit. Watch the gripper as you position it.
4. Tap **Grab**. YOLO locates the item and MobileNet classifies the crop from the same frame. With several detections, only one box enclosing the center of the image is accepted for classification. The Pi saves that material and closes the jaws at the current pose. The operator can continue jogging with the gripper closed.
5. **Release** opens the jaws immediately at the current position. **Drop in basket** is available for a closed gripper with a saved paper or plastic classification. In one routine the arm lifts, selects the corresponding lid position, rotates to the fixed basket angle, releases, returns home and closes the lid. Metal, uncertain predictions and ambiguous targets remain eligible for manual release. Drive resumes with an open, parked arm.

The app uses newline-delimited JSON over TCP port **5000**. `MODE` selects drive, arm or standby. `CONTROL` addresses the wheels. Numbered `ARM` requests receive `ARM_RESULT`. The Pi permits one arm request at a time, discards queued requests on disconnect and never retries a physical motion automatically. Video uses MJPEG at `http://<pi-ip>:5001/video_feed`. An accepted basket sequence runs to completion on the arm ESP32 if the phone disconnects. A controller reply confirms that the commanded sequence finished. The hardware has no grasp sensor.

## Repository

| Path | Contents |
| --- | --- |
| [wastebot_pi](wastebot_pi/) | Python controller, camera, ONNX detector, TFLite classifier, networking, mock server and hardware diagnostics |
| [wastebot_esp32](wastebot_esp32/) | Drive ESP32 Arduino sketch and TB6612FNG motor control |
| [wastebot_arm_esp32](wastebot_arm_esp32/) | Arm ESP32 Arduino sketch, bounded joint jogs, gripper and fixed basket pose |
| [mobile](mobile/) | Flutter application and tests. Android is the documented phone target. |
| [training](training/) | Dataset audit, transfer learning and test-set evaluation for both models |
| [docs](docs/) | Prototype photo, second-ESP study and [LinkedIn post draft](docs/linkedin-post.md) |

### What goes to GitHub

Use this repository as the publishing folder. A Git push sends commits, so the original project archive can stay beside the source. From the repository root, `git ls-tree -r --name-only HEAD` lists the exact files in the current commit. Before committing more work, `git diff --cached --name-status` shows what is staged. To see why a local file is excluded, run `git check-ignore -v -- Mobilenet.zip` with its path.

| Include in Git | Keep local |
| --- | --- |
| README, Git configuration files, project photo, design study and LinkedIn draft | `Documents/`, `archive/`, original reports, slides and project ZIPs |
| Both ESP32 sketches, Pi source and diagnostics, Flutter source, platform projects, assets, tests and dependency lockfile | APKs, app bundles, build folders, SDK caches, virtual environments and machine-specific project files |
| Training and evaluation scripts, requirements, class map, evaluation JSON files and `datasets/mobilenet/` | `Mobilenet/`, `Mobilenet.zip`, `Yolofinal/`, raw images/labels, checkpoints, experiment outputs and logs. Put additional local datasets under `datasets/`. |
| `wastebot_pi/ai/yolov8.onnx` and `wastebot_pi/ai/waste_classifier_v2_fp32.tflite`, which the Pi loads at startup | Other detector and classifier weights |

Use Git for the first push. The deployed ONNX file is 103,625,495 bytes (98.82 MiB). GitHub accepts it through Git with a large-file warning. The browser upload limit is 25 MiB and the regular Git limit is 100 MiB. [GitHub file limits](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github)

The repository includes the [MobileNet training, validation and test images](datasets/mobilenet/) with the original Roboflow attribution and CC BY 4.0 notice. Use `--data datasets/mobilenet` with the MobileNet training and evaluation commands. The archived YOLO datasets remain local because their source and redistribution terms could not be verified. The detector training and evaluation scripts document the required YOLO dataset layout. [Training instructions](training/README.md)

## Run the app without the robot

Use Python 3 on a computer and the Flutter SDK with an Android phone or emulator. The mock server uses the Python standard library and logs the commands the phone sends.

```sh
python wastebot_pi/mock_server.py
```

In a second terminal, from the repository root:

```sh
cd mobile
flutter pub get
flutter run
```

On a phone, connect to the same Wi-Fi and enter the computer’s LAN IP and port `5000`. On the standard Android emulator, use `10.0.2.2` for the host. Select **Activate**, then press a direction and Stop. Tap **Control arm** to test each jog, Grab, Release and Drop in basket. The mock supplies a paper target and logs the commands. Video and physical motion require the robot controller. The app’s locked dependencies require Flutter 3.32 or later and Dart 3.8 or later.

## Bring up the hardware

The final report lists a Raspberry Pi 4 (8 GB), camera, microSD, four geared DC motors, a 4WD chassis, TB6612FNG motor driver, ESP32, servo arm, battery and buck converters. The revision uses two classic ESP32 boards and two USB serial connections. Move all six arm/gripper signals and the lid signal to the arm board. Check the actual harness against the firmware, especially where the bill of materials and physical assembly differ.

| Board and signal | GPIO |
| --- | --- |
| Drive board · Left motor PWM, IN1, IN2 | 13, 12, 14 |
| Drive board · Right motor PWM, IN3, IN4 | 25, 26, 27 |
| Arm board · Base, shoulder, elbow | 32, 33, 4 |
| Arm board · Wrist, gripper tilt, gripper | 15, 16, 5 |
| Arm board · Sorting lid | 18 |

1. **Firmware.** In Arduino IDE, upload [the drive sketch](wastebot_esp32/wastebot_esp32.ino) to the wheel controller and [the arm sketch](wastebot_arm_esp32/wastebot_arm_esp32.ino) to the servo controller. For each upload, select the classic **ESP32 Dev Module**. The verified build used Arduino-ESP32 **3.3.7**, ArduinoJson **7.4.3** and ESP32Servo **3.2.0**. Confirm the TB6612FNG standby input is enabled. Use a servo supply matched to the actuators and a common signal ground. The arm commands home angles on startup. With actuator power isolated, verify signal wiring. Then bench-check direction, end stops, lid angles, and the 180° basket pose in [arm configuration](wastebot_arm_esp32/config.h). Check clearance, lift the drive wheels and establish joint limits on the bench before enabling power to the actuators.
2. **Pi environment.** Use 64-bit Raspberry Pi OS with a system Python supported by the LiteRT wheel. Bookworm with Python 3.11 is a suitable starting point. From the repository root, run the commands below. Setup uses the OS Picamera2 package for CSI cameras and a virtual environment that can see the system camera bindings. USB cameras use OpenCV.

   ```sh
   cd wastebot_pi
   bash setup_pi.sh
   ls -l /dev/serial/by-id/
   ```

3. **Configuration.** Set `SERIAL_PORT` for the drive board and `ARM_SERIAL_PORT` for the arm board in [config.py](wastebot_pi/config.py). Defaults are `/dev/ttyUSB0` and `/dev/ttyUSB1`. Prefer stable USB identifiers. On startup the Pi verifies the reported DRIVE and ARM roles at 115200 baud. With the service stopped, run `venv/bin/python diag_serial.py` to check both links. `ESP_ENABLED = False` simulates both boards. `ARM_ENABLED = False` explicitly allows drive-only operation without the arm board.
4. **Controller.** Connect both ESP32s over USB, attach the camera and run the controller from the Pi folder.

   ```sh
   bash run_wastebot.sh
   ```

5. **Phone.** Enter the Pi’s LAN IP and port `5000`. Start in Standby and select **Activate** for steering and video. Stop and disconnect returns the Pi to Idle, and the app can reconnect. Use Ctrl+C in the Pi terminal to end the process. If the camera falls back to the labeled mock image, check the camera connection before attempting a vision trial.

## Model evaluation results

**Paper and plastic were the two evaluated materials.** The team had too few suitable metal images to evaluate that material reliably. The Pi uses YOLOv8 to locate waste in a frame and MobileNetV2 to classify the crop. Each model was evaluated on its own archived test set.

Both archives contain copies of test photos in the training or validation folders. The tables show all eligible test images, then two increasingly strict selections. The **Exact files** row keeps one copy per file hash and removes hashes seen in training or validation. The **Source photos** row also groups re-encoded variants by their export filenames and removes groups shared with either split. This last row is the figure we report for the project. Filenames can miss different views of the same item, and the original training image lists for the deployed weights are unavailable. [Split audit and reproduction commands](training/README.md)

### MobileNetV2 material classification

The FP32 classifier takes a 224 × 224 RGB image scaled to 0–1. Its three outputs are ordered metal, paper, plastic. For each test image the evaluator scores the highest-probability output. On the rover, a material prediction must also reach 0.70 confidence to select a basket. All 424 metal-labeled test files were excluded. A paper or plastic item predicted as metal counts as an error. The archived Keras model and the deployed TFLite model agreed on all 1,246 eligible images. [Deployed classifier](wastebot_pi/ai/waste_classifier_v2_fp32.tflite) · [Classifier results and confusion matrices](training/mobilenet/archive_replay_metrics.json)

| Test selection | Correct / images | Accuracy | Macro precision | Macro recall | Macro F1 |
| --- | ---: | ---: | ---: | ---: | ---: |
| All eligible images | 1,220 / 1,246 | 97.91% | 98.42% | 97.95% | 98.18% |
| Exact files | 987 / 1,008 | 97.92% | 98.46% | 97.95% | 98.20% |
| Source photos | 87 / 94 | **92.55%** | 95.34% | 92.57% | **93.91%** |

Precision measures how often a prediction of a material was correct. Recall measures how many images of that material the classifier identified. F1 is their harmonic mean. Each macro score gives paper and plastic equal weight. The table below shows all 94 source photos, grouped by their actual label.

| Actual material | Images | Predicted metal | Predicted paper | Predicted plastic | Precision | Recall | F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Paper | 41 | 2 | 38 | 1 | 92.68% | 92.68% | 92.68% |
| Plastic | 53 | 1 | 3 | 49 | 98.00% | 92.45% | 95.15% |

**Historical result.** An earlier saved confusion matrix gives 1,022 / 1,056 (96.78%) across three material rows, including metal. Its paper and plastic rows alone give 848 / 880 (96.36%). The original image list for that run is unavailable. [Original metrics](training/mobilenet/evaluation_metrics_v2.json)

### YOLOv8 waste detection

The deployed ONNX detector takes a 640 × 640 RGB image scaled to 0–1 and draws boxes for one class, `Waste`. The report also describes an earlier two-material YOLOv8n experiment. The results below measure how well the deployed detector locates paper and plastic objects. We matched the one-class annotations to the original material labels and excluded 393 of 1,686 test images containing an undocumented class ID, `22`. Its material is unknown. [Deployed detector](wastebot_pi/ai/yolov8.onnx) · [Detector results](training/yolo/archive_replay_metrics.json)

| Test selection | Images | Labeled objects | Precision | Recall | mAP50 | mAP50–95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| All eligible images | 1,293 | 3,331 | 0.8559 | 0.7775 | 0.8534 | 0.6863 |
| Exact files | 1,273 | 3,239 | 0.8548 | 0.7758 | 0.8516 | 0.6835 |
| Source photos | 679 | 1,969 | 0.8746 | 0.8002 | **0.8864** | **0.7256** |

Detector scores range from 0 to 1. Precision is the fraction of predicted boxes that match a labeled object. Recall is the fraction of labeled objects found. Both are reported at the confidence threshold selected by the evaluator for best F1. Mean average precision at 0.50 (mAP50) summarizes the precision–recall curve when a match requires an intersection over union (IoU) of at least 0.50 between the predicted and labeled boxes. mAP50–95 averages that measure over ten IoU thresholds from 0.50 to 0.95. [Ultralytics validation metrics](https://docs.ultralytics.com/modes/val/)

Every eligible detector test image contains waste. Measuring false alarms on an empty floor requires background scenes. Measuring physical grasp and correct-bin delivery rates requires trials on the rover. The ONNX file identifies its upstream Ultralytics license as AGPL-3.0. [Ultralytics licensing](https://www.ultralytics.com/license)

## Software checks

| Run from | Command | What it checks |
| --- | --- | --- |
| Repository root | `python -m unittest discover -s training -p test_evaluation.py -v` | Duplicate filtering, material label matching and mixed box/polygon annotations |
| `wastebot_pi/` with runtime dependencies installed | `python -m unittest -v test_regressions` | Controller roles, phone reconnection, manual release and class-dependent basket delivery |
| `mobile/` after `flutter pub get` | `flutter analyze`, `flutter test`, then `flutter build apk --debug` | Dart analysis, phone controls and Android debug build |

A desktop integration run used the bundled detector and classifier on an archived image, with both ESP32s simulated. The Pi identified plastic, served a decodable camera frame in Arm mode, acknowledged all four jogs, Grab, Release and the fixed drop, and returned to Idle on disconnect. For a physical bench trial, first confirm that driving is locked in Arm mode, then try each direction unloaded and verify both basket routes with lightweight samples. Count successful lifts and correct-bin deposits separately.

## Team and source material

Akshay Deepak Sudarshana, Athul Sathyan, Bhagya Lekshmi S and Christy Shiju George. Guided by Dr. Ram Mohan N R, Department of Computer Science and Engineering, St. Thomas College of Engineering & Technology, Chengannur. Final-year B.Tech project submitted to APJ Abdul Kalam Technological University, April 2026.

Project evidence comes from the team’s *Group 4 Phase II report* (especially §§5.1–5.4), *Interim Evaluation* slides 34–43, saved model evaluations, and the checked-in app, Pi and firmware sources. The prototype photo is Figure 5.3 from the report. The original academic files remain in the local project archive.
