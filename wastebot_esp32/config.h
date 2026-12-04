
#ifndef CONFIG_H
#define CONFIG_H

// --- Serial Configuration ---
#define SERIAL_BAUD 115200

// --- TB6612FNG motor control signals (classic ESP32) ---
// Left Motors
#define ENA 13
#define IN1 12
#define IN2 14

// Right Motors
#define ENB 25
#define IN3 26
#define IN4 27

// --- Servo Pins ---
// Arm joint and gripper signals
#define PIN_SERVO_BASE 32
#define PIN_SERVO_SHOULDER 33
#define PIN_SERVO_ELBOW 4
#define PIN_SERVO_WRIST 15
#define PIN_SERVO_GRIPPER_TILT 16
#define PIN_SERVO_GRIPPER 5

// Bin Lid (SG90)
#define PIN_SERVO_BIN 18

// TB6612FNG Specific
// No extra code pin needed for STBY if wired to 3.3V,
// BUT if wired to a GPIO, define it here:
// #define PIN_STBY 23

#endif
