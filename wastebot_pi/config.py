
from pathlib import Path

# System Configuration

# Serial Communication (Pi <-> ESP32)
SERIAL_PORT = '/dev/ttyUSB0'  # Adjust based on actual connection
SERIAL_BAUDRATE = 115200

# App Communication (Pi <-> Mobile App)
APP_HOST = '0.0.0.0'
APP_PORT = 5000

# Camera Settings
CAMERA_WIDTH = 640
CAMERA_HEIGHT = 480
CAMERA_FPS = 30

# AI Model Paths
MODEL_DIR = Path(__file__).resolve().parent / "ai"
YOLO_MODEL_PATH = str(MODEL_DIR / "yolov8.onnx")
MOBILENET_MODEL_PATH = str(MODEL_DIR / "waste_classifier_v2_fp32.tflite")

# Confidence Thresholds
YOLO_CONF_THRESHOLD = 0.35
MOBILENET_CONF_THRESHOLD = 0.7

# State Constants
STATE_IDLE = "IDLE" # Added for Soft Start
STATE_STANDBY = "STANDBY"
STATE_ACTIVE = "ACTIVE"
STATE_BUSY = "BUSY"
STATE_ERROR = "ERROR"

# Bin Mappings
BIN_PLASTIC = "PLASTIC"
BIN_PAPER = "PAPER"
BIN_OTHER = "OTHER"

# Motion Control - Speed Settings (PWM values 0-255)
SPEED_STOP = 0

# Autonomous Navigation Speed (ACTIVE mode)
SPEED_ACTIVE = 80             # Forward/backward speed during autonomous scanning
SPEED_TURN = 150              # Turning speed during autonomous scanning

# Manual Control Speeds (App-driven movement)
SPEED_MANUAL_FORWARD = 80     # User-controlled forward speed
SPEED_MANUAL_BACKWARD = 80    # User-controlled backward speed
SPEED_MANUAL_TURN = 180       # User-controlled turning speed

# Detection Confirmation
MIN_DETECTION_CYCLES = 1      # Require N consecutive detections to trigger BUSY
DETECTION_SIMILARITY_THRESHOLD = 0.5  # IoU threshold for "same object" detection

# Standby Scan Rate
# How many seconds to wait between MobileNet ROI scans in STANDBY mode.
# Increase to reduce false-positive risk on a biased model; decrease for faster reaction.
STANDBY_SCAN_INTERVAL = 2.0   # seconds (was 0.2 / 5 FPS)

# Blank Frame Guard
# Minimum pixel std-dev of the center ROI before MobileNet is allowed to run.
# Frames below this threshold are too uniform (dark, blank, featureless floor)
# to produce meaningful predictions and will be skipped to prevent bias spikes.
ROI_MIN_VARIANCE = 15.0       # 0-255 scale; raise if model still misfires on background

# Post-Stop Stabilization
POST_STOP_WAIT_TIME = 1.0     # Seconds to wait after stopping before capturing clearer image

# Visual Servoing
VISUAL_SERVO_TOLERANCE_PX = 40 # Max pixel distance allowed between frames before grabbing
MAX_VISUAL_SERVO_ATTEMPTS = 5  # Maximum attempts before skipping the grasp

# Arm Control
# Set to False to disable all arm/pick/drop commands from the main flow.
# Use arm_demo.py separately to demonstrate the arm when this is False.
ARM_ENABLED = True

# ESP32 Hardware
# Set False for a host-only run with simulated controller replies.
ESP_ENABLED = True
