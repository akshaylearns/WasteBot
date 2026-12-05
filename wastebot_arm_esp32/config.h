#pragma once

// Classic ESP32. Verify joint directions and limits on the actual arm.
constexpr int BASE_PIN = 32, SHOULDER_PIN = 33, ELBOW_PIN = 4, WRIST_PIN = 15;
constexpr int TILT_PIN = 16, GRIPPER_PIN = 5, LID_PIN = 18;
constexpr int HOME_BASE = 90, HOME_SHOULDER = 0;
constexpr int BASE_MIN = 30, BASE_MAX = 150, SHOULDER_MAX = 150;
constexpr int JOG_STEP = 5;
constexpr int BASKET_BASE = 180;
constexpr int GRIP_OPEN = 90, GRIP_CLOSED = 180;
constexpr int LID_PAPER = 180, LID_PLASTIC = 0, LID_CLOSED = 90;
