
#ifndef ARM_H
#define ARM_H

#include <Arduino.h>
#include <ESP32Servo.h> // Requires ESP32Servo library
#include "config.h"

class Arm {
private:
    Servo base;
    Servo shoulder;
    Servo elbow;
    Servo gripper;
    Servo binLid;
    Servo wrist;
    Servo gripperTilt; // Extra servo to manually pivot gripper up/down

    // Current states for smooth movement
    int curBase = 90, curShoulder = 0, curElbow = 180, curWrist = 90, curGripperTilt = 90;

    // Default Angles
    const int GRIPPER_OPEN = 90;
    const int GRIPPER_CLOSE = 180;
    const int LID_CLOSED = 90;
    const int LID_PLASTIC_OPEN = 0;
    const int LID_PAPER_OPEN = 180;
    const int HOME_BASE = 90;
    const int HOME_SHOULDER = 0;   // Folded position
    const int HOME_ELBOW = 180;    // Folded position
    const int HOME_WRIST = 90;     // Folded position
    const int HOME_GRIPPER_TILT = 90;

public:
    void begin() {
        // Allow allocation of timers 0 and 1 for servos (supports up to 8 servos)
        // Leave timers 2 and 3 free for DC motor analogWrite() to prevent PWM frequency conflicts
        ESP32PWM::allocateTimer(0);
        ESP32PWM::allocateTimer(1);

        base.setPeriodHertz(50);
        base.attach(PIN_SERVO_BASE, 500, 2400);

        shoulder.setPeriodHertz(50);
        shoulder.attach(PIN_SERVO_SHOULDER, 500, 2400);

        elbow.setPeriodHertz(50);
        elbow.attach(PIN_SERVO_ELBOW, 500, 2400);

        gripper.setPeriodHertz(50);
        gripper.attach(PIN_SERVO_GRIPPER, 500, 2400);

        binLid.setPeriodHertz(50);
        binLid.attach(PIN_SERVO_BIN, 500, 2400);

        wrist.setPeriodHertz(50);
        wrist.attach(PIN_SERVO_WRIST, 500, 2400);

        gripperTilt.setPeriodHertz(50);
        gripperTilt.attach(PIN_SERVO_GRIPPER_TILT, 500, 2400);

        // The software positions already equal home, so reset() alone
        // would skip the first joint writes after attaching the servos.
        base.write(curBase);
        shoulder.write(curShoulder);
        elbow.write(curElbow);
        wrist.write(curWrist);
        gripperTilt.write(curGripperTilt);
        reset();
    }

    void smoothMoveAll(int tBase, int tShoulder, int tElbow, int tWrist, int tGripperTilt, int stepDelay = 15) {
        // Continue looping until all servos reach their target
        while (curBase != tBase || curShoulder != tShoulder || curElbow != tElbow || curWrist != tWrist || curGripperTilt != tGripperTilt) {
            if (curBase < tBase) curBase++; else if (curBase > tBase) curBase--;
            if (curShoulder < tShoulder) curShoulder++; else if (curShoulder > tShoulder) curShoulder--;
            if (curElbow < tElbow) curElbow++; else if (curElbow > tElbow) curElbow--;
            if (curWrist < tWrist) curWrist++; else if (curWrist > tWrist) curWrist--;
            if (curGripperTilt < tGripperTilt) curGripperTilt++; else if (curGripperTilt > tGripperTilt) curGripperTilt--;

            base.write(curBase);
            shoulder.write(curShoulder);
            elbow.write(curElbow);
            wrist.write(curWrist);
            gripperTilt.write(curGripperTilt);
            delay(stepDelay);
        }
    }

    void reset() {
        smoothMoveAll(HOME_BASE, HOME_SHOULDER, HOME_ELBOW, HOME_WRIST, HOME_GRIPPER_TILT, 10);
        gripper.write(GRIPPER_OPEN);
        binLid.write(LID_CLOSED);
    }

    bool prePickSequence(int x, int y) {
        // Base: Safer mapping [30, 150] instead of full inversion
        int targetBase = map(x, 0, 640, 150, 30);
        targetBase = constrain(targetBase, 30, 150);

        int targetShoulder, targetElbow, targetWrist;

        // Piecewise Y mapping to handle perspective distortion
        if (y < 240) { // Upper half of frame (farther)
            targetShoulder = map(y, 0, 240, 160, 100);
        } else { // Lower half of frame (closer)
            targetShoulder = map(y, 240, 480, 100, 40);
        }

        // Apply ground height compensation: as shoulder goes down, elbow must adapt
        // Link elbow to shoulder with offset for coordinated motion
        targetElbow = constrain(180 - targetShoulder + 10, 0, 180);

        // Wrist compensation to keep gripper horizontal
        targetWrist = constrain(180 - targetElbow - targetShoulder + 90, 0, 180);

        // Hover slightly above the object for Visual Servoing
        // E.g. lower shoulder slightly less than full depth
        targetShoulder = constrain(targetShoulder - 15, 0, 180);

        smoothMoveAll(targetBase, targetShoulder, targetElbow, targetWrist, 90, 10);
        return true;
    }

    bool gripSequence(int x, int y) {
        int targetBase = map(x, 0, 640, 150, 30);
        targetBase = constrain(targetBase, 30, 150);

        // Re-calculate the final exact bottom position
        int targetShoulder;
        if (y < 240) {
            targetShoulder = map(y, 0, 240, 160, 100);
        } else {
            targetShoulder = map(y, 240, 480, 100, 40);
        }

        int targetElbow = constrain(180 - targetShoulder + 10, 0, 180);
        int targetWrist = constrain(180 - targetElbow - targetShoulder + 90, 0, 180);

        // Move to the final depth and grip (passing 90 for the GripperTilt to hold it stable)
        smoothMoveAll(targetBase, targetShoulder, targetElbow, targetWrist, 90, 15);
        delay(300); // Give physical arm time to settle

        gripper.write(GRIPPER_CLOSE);
        delay(500);

        // Lift up to home smoothly
        smoothMoveAll(HOME_BASE, HOME_SHOULDER, HOME_ELBOW, HOME_WRIST, HOME_GRIPPER_TILT, 15);
        return true;
    }

    void dropSequence(String type) {
        int targetBase = 180;
        if (type == "PLASTIC") {
            targetBase = 180;
        } else if (type == "PAPER") {
            targetBase = 180;
        }

        // Move to drop zone
        smoothMoveAll(targetBase, curShoulder, curElbow, curWrist, HOME_GRIPPER_TILT, 15);

        gripper.write(GRIPPER_OPEN);
        delay(500);

        // Return home
        reset();
    }

    void controlBin(String type, String action) {
        if (action == "OPEN") {
            if (type == "PLASTIC") {
                binLid.write(LID_PLASTIC_OPEN);
            } else if (type == "PAPER") {
                binLid.write(LID_PAPER_OPEN);
            }
        } else {
            binLid.write(LID_CLOSED);
        }
        delay(500); // Wait for servo to move
    }
};

#endif
