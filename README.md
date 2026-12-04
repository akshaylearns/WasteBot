# WasteBot

WasteBot is a final-year hardware project for collecting and sorting dry waste. An operator drives a four-wheel chassis from a Flutter app. A Raspberry Pi 4 uses a camera and two vision models to locate an item and classify its material. An ESP32 controls the wheels, robotic arm and sorting lid. The mechanism has destinations for **paper** and **plastic**. The classifier also recognizes **metal**, which the controller skips.

![Two views of the WasteBot chassis, electronics and bin from the final project report](docs/prototype.jpg)

**Prototype status.** The team built the chassis and documented the phone-to-Pi connection. The single-ESP automatic pickup was unreliable on the physical prototype. The repository contains that controller with software corrections. Operator-triggered pickup using a second ESP32 is a proposed next iteration. The interim presentation also explored LiDAR and SLAM. The runtime here uses app-directed driving. [Two-controller feasibility study and bench plan](docs/pickup-study.md)

## How it works

| State | What happens |
| --- | --- |
| Idle | The Pi listens for an app mode request. A network discovery probe can connect and disconnect without starting the robot. |
| Standby | The chassis is stationary. When YOLO sees an object near the center of the frame, MobileNet checks the center crop. A confident paper or plastic prediction can open the corresponding side of the lid. |
| Active | The app provides steering and live video. YOLO locates candidates. The Pi stops the chassis and checks the target again after it settles. |
| Busy | The Pi locks manual driving, checks the target crop and, if the arm is enabled, requests hover, grip, lid open, drop and lid close. It skips a lost target. A firmware reply confirms that a routine finished. Physical grasp and deposit still require observation. |
| Error | A failed actuator command halts the sequence. Inspect the mechanism and link before selecting a mode again. After a UART reply timeout, restart the Pi controller to establish a fresh handshake. |

The app uses newline-delimited JSON over TCP port **5000**. It sends `MODE` and `CONTROL` messages and receives `STATUS`. Active-mode video uses MJPEG at `http://<pi-ip>:5001/video_feed`. The Pi talks to the ESP32 over USB serial at **115200 baud**. Startup uses `PING` / `INIT`. Wheel and lid commands return `ACK`. Arm operations return `DONE`. The current phone controls steer the chassis.

## Repository

| Path | Contents |
| --- | --- |
| [wastebot_pi](wastebot_pi/) | Python controller, camera, ONNX detector, TFLite classifier, networking, mock server and hardware diagnostics |
| [wastebot_esp32](wastebot_esp32/) | Single-controller Arduino sketch, motor driver, servo routines and pin assignments |
| [mobile](mobile/) | Flutter application and tests. Android is the documented phone target. |
| [training](training/) | MobileNetV2 training, evaluation and recorded metrics, plus a YOLO training/export example |
| [docs](docs/) | Prototype photo, second-ESP study and [LinkedIn post draft](docs/linkedin-post.md) |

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

On a phone, connect to the same Wi-Fi and enter the computer’s LAN IP and port `5000`. On the standard Android emulator, use `10.0.2.2` for the host. Select **Activate**, then press a direction and Stop. Watch the commands in the mock terminal. Video and physical motion require the robot controller. The app’s locked dependencies require Flutter 3.32 or later and Dart 3.8 or later.

## Bring up the hardware

The final report lists a Raspberry Pi 4 (8 GB), camera, microSD, four geared DC motors, a 4WD chassis, TB6612FNG motor driver, ESP32, servo arm, battery and buck converters. The firmware defines **six arm/gripper outputs plus one lid output**. Check the actual harness against the firmware, especially where the bill of materials and physical assembly differ.

| Classic ESP32 signal | GPIO |
| --- | --- |
| Left motor PWM, IN1, IN2 | 13, 12, 14 |
| Right motor PWM, IN3, IN4 | 25, 26, 27 |
| Base, shoulder, elbow | 32, 33, 4 |
| Wrist, gripper tilt, gripper | 15, 16, 5 |
| Sorting lid | 18 |

1. **Firmware.** In Arduino IDE, open [the sketch](wastebot_esp32/wastebot_esp32.ino) and select the classic **ESP32 Dev Module**. The verified build used Arduino-ESP32 **3.3.7**, ArduinoJson **7.4.3** and ESP32Servo **3.2.0**. Confirm the TB6612FNG standby input is enabled. Use a servo supply matched to the actuators and a common signal ground. The sketch commands home angles as it starts. Check clearance, lift the drive wheels and establish joint limits on the bench before enabling power to the actuators.
2. **Pi environment.** Use 64-bit Raspberry Pi OS with a system Python supported by the LiteRT wheel. Bookworm with Python 3.11 is a suitable starting point. From the repository root, run the commands below. Setup uses the OS Picamera2 package for CSI cameras and a virtual environment that can see the system camera bindings. USB cameras use OpenCV.

   ```sh
   cd wastebot_pi
   bash setup_pi.sh
   ls -l /dev/serial/by-id/
   ```

3. **Configuration.** In [config.py](wastebot_pi/config.py), check `SERIAL_PORT` (default `/dev/ttyUSB0`), camera dimensions (640 × 480), detection thresholds and drive PWM against the assembly. `ESP_ENABLED = False` simulates all ESP replies. `ARM_ENABLED = False` skips arm and lid commands from the Pi’s normal flow. Standalone hardware diagnostics can move actuators independently of these settings.
4. **Controller.** Connect the ESP32 over USB, attach the camera and run the controller from the Pi folder.

   ```sh
   bash run_wastebot.sh
   ```

5. **Phone.** Enter the Pi’s LAN IP and port `5000`. Start in Standby and select **Activate** for steering and video. Stop and disconnect returns the Pi to Idle, and the app can reconnect. Use Ctrl+C in the Pi terminal to end the process. If the camera falls back to the labeled mock image, check the camera connection before attempting a vision trial.

## Vision models and evidence

The repository includes both runtime weights. [The ONNX detector](wastebot_pi/ai/yolov8.onnx) accepts one 640 × 640 RGB image scaled to 0–1 and produces one `Waste` class. The report describes YOLOv8n and two material classes in a detector experiment. The later one-class export is the file used by this controller. Material classification comes from [the FP32 MobileNetV2 model](wastebot_pi/ai/waste_classifier_v2_fp32.tflite), using 224 × 224 RGB inputs scaled to 0–1 and output order metal, paper, plastic.

| Evaluation | Result | What was measured |
| --- | --- | --- |
| Phase II report, §5.2.2 and saved v2 evaluation | 96.78% on 1,056 images | Image classification. The test split contained 176 metal, 208 paper and 672 plastic examples. [Saved metrics and confusion matrix](training/mobilenet/evaluation_metrics_v2.json) |
| Desktop replay using the published Pi classifier | 1,634 / 1,670 correct (97.84%) | The available local test folder contained 424 metal, 574 paper and 672 plastic images. This is a different file set from the report. |
| Physical pickup | Success rate unmeasured | The team observed unreliable automatic pickup. Neither image score measures correct-bin deposits. |

**Training.** Running the robot requires only the bundled inference models. To repeat the MobileNet experiment with your own data, place `Dataset/{train,valid,test}/{Metal,Paper,Plastic}` beside [the training script](training/mobilenet/train_mobilenet_v2.py). Use a separate training environment with TensorFlow, NumPy, Matplotlib, scikit-learn and tqdm. Run the training script followed by [evaluate_all_v2.py](training/mobilenet/evaluate_all_v2.py). These scripts write checkpoints and metrics in their own folder. The [YOLO training/export example](training/yolo/train_and_export_waste.py) uses Ultralytics, CUDA device 0 and a one-class YOLO dataset specified by `training/yolo/WasteDataset/data.yaml`. Its one-epoch run illustrates export. Recreating the exact detector weights requires the corresponding training data and run. The ONNX metadata identifies the upstream Ultralytics license as AGPL-3.0. [Ultralytics licensing](https://www.ultralytics.com/license)

## Software checks and corrections

From `wastebot_pi/` with the runtime dependencies installed, run `python -m unittest -v test_regressions`. From `mobile/`, run `flutter analyze` and `flutter test`. The Pi tests use a loopback TCP connection and simulated serial replies. The mobile tests exercise navigation from the splash screen and fragmented UTF-8 status messages. The checked-in code passed six Pi regression tests, two Flutter tests and Flutter static analysis. The Android debug APK built and the firmware compiled for the classic ESP32. A host smoke test ran the Pi entry point with both real models, a synthetic camera frame and simulated ESP replies. It exercised steering, MJPEG delivery and disconnect-to-Idle. Physical pickup remains to be validated on the bench.

- **Inference.** Corrected detector input scaling, preserved image proportions and mapped boxes back to camera coordinates. Paired the documented v2 classifier with its training labels and preprocessing. Removed the second softmax that suppressed confidence below the standby threshold.
- **Pickup.** The Pi now waits for command-specific firmware replies, preserves the frame associated with the target, skips uncertain materials, and abandons a lost target. The ESP32 initializes joint outputs at home and uses dedicated motor PWM channels.
- **Phone and Pi connection.** Fixed split JSON messages, device discovery ending the server, and manual drive commands crossing a mode change. The controller requests a wheel stop on disconnect. A running single-board arm movement can finish before the firmware reads its next command.
- **Repository.** Separated the mobile app, training examples and public documentation. Git ignores the local datasets, training runs, virtual environments, generated builds, superseded notes and original academic submissions. The two inference weights are included for a fresh checkout.

## Team and source material

Akshay Deepak Sudarshana, Athul Sathyan, Bhagya Lekshmi S and Christy Shiju George. Guided by Dr. Ram Mohan N R, Department of Computer Science and Engineering, St. Thomas College of Engineering & Technology, Chengannur. Final-year B.Tech project submitted to APJ Abdul Kalam Technological University, April 2026.

Project evidence comes from the team’s *Group 4 Phase II report* (especially §§5.1–5.4), *Interim Evaluation* slides 34–43, saved model evaluations, and the checked-in app, Pi and firmware sources. The prototype photo is Figure 5.3 from the report. The original academic files remain in the local project archive.
