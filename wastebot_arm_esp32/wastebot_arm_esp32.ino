#include <ArduinoJson.h>
#include <ESP32Servo.h>
#include "config.h"

Servo base, shoulder, elbow, wrist, tilt, gripper, lid;
int baseAngle = HOME_BASE, shoulderAngle = HOME_SHOULDER;
bool gripped = false;

void attachServo(Servo &servo, int pin, int angle) {
    servo.setPeriodHertz(50);
    servo.attach(pin, 500, 2400);
    servo.write(angle);
}

void moveBase(int target) {
    while (baseAngle != target) {
        baseAngle += target > baseAngle ? 1 : -1;
        base.write(baseAngle);
        delay(12);
    }
}

void moveShoulder(int target) {
    while (shoulderAngle != target) {
        shoulderAngle += target > shoulderAngle ? 1 : -1;
        shoulder.write(shoulderAngle);
        elbow.write(constrain(190 - shoulderAngle, 0, 180));
        delay(12);
    }
}

void setGrip(bool closed) {
    gripper.write(closed ? GRIP_CLOSED : GRIP_OPEN);
    delay(500);
    gripped = closed;
}

void setLid(const String &material, bool open) {
    lid.write(open ? (material == "PAPER" ? LID_PAPER : LID_PLASTIC) : LID_CLOSED);
    delay(500);
}

void reply(const String &cmd, const char *status) {
    JsonDocument response;
    response["role"] = "ARM";
    response["cmd"] = cmd;
    response["status"] = status;
    response["gripped"] = gripped;
    response["parked"] = baseAngle == HOME_BASE && shoulderAngle == HOME_SHOULDER;
    serializeJson(response, Serial);
    Serial.println();
}

void setup() {
    Serial.begin(115200);
    attachServo(base, BASE_PIN, HOME_BASE);
    attachServo(shoulder, SHOULDER_PIN, HOME_SHOULDER);
    attachServo(elbow, ELBOW_PIN, 180);
    attachServo(wrist, WRIST_PIN, 90);
    attachServo(tilt, TILT_PIN, 90);
    attachServo(gripper, GRIPPER_PIN, GRIP_OPEN);
    attachServo(lid, LID_PIN, LID_CLOSED);
    reply("BOOT", "BOOT");
}

void loop() {
    if (!Serial.available()) return;
    JsonDocument request;
    String line = Serial.readStringUntil('\n');
    if (deserializeJson(request, line)) return;
    String cmd = request["cmd"] | "";
    String material = request["type"] | "";
    bool hasBin = material == "PAPER" || material == "PLASTIC";
    if (cmd == "PING") {
        reply(cmd, "INIT");
        return;
    }
    if (cmd == "LEFT") moveBase(min(BASE_MAX, baseAngle + JOG_STEP));
    else if (cmd == "RIGHT") moveBase(max(BASE_MIN, baseAngle - JOG_STEP));
    else if (cmd == "UP") moveShoulder(max(HOME_SHOULDER, shoulderAngle - JOG_STEP));
    else if (cmd == "DOWN") moveShoulder(min(SHOULDER_MAX, shoulderAngle + JOG_STEP));
    else if (cmd == "GRAB" && !gripped) setGrip(true);
    else if (cmd == "RELEASE") setGrip(false);
    else if (cmd == "PARK" && !gripped) {
        moveShoulder(HOME_SHOULDER);
        moveBase(HOME_BASE);
    } else if (cmd == "DROP" && gripped && hasBin) {
        moveShoulder(HOME_SHOULDER);
        setLid(material, true);
        moveBase(BASKET_BASE);
        setGrip(false);
        moveBase(HOME_BASE);
        setLid(material, false);
    } else if (cmd == "BIN" && hasBin && !gripped) {
        String action = request["action"] | "";
        if (action != "OPEN" && action != "CLOSE") { reply(cmd, "ERROR"); return; }
        setLid(material, action == "OPEN");
    } else {
        reply(cmd, "ERROR");
        return;
    }
    reply(cmd, "DONE");
}
