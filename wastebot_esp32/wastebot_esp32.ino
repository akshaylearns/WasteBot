#include <Arduino.h>
#include <ArduinoJson.h>

#include "config.h"
#include "motors.h"
#include "arm.h"

Motors motors;
Arm arm;

// Broadcast INIT for the first ~10s after boot so the Pi catches it
// even if it connects after the ESP32 has already powered on.
bool initBroadcastDone = false;
unsigned long bootTime = 0;
unsigned long lastInitBroadcast = 0;
bool piHasAcked = false; // Set true once Pi sends any valid command

void sendInit() {
    Serial.println("{\"status\": \"INIT\", \"msg\": \"WasteBot ESP32 Ready\"}");
}

void setup() {
    Serial.begin(SERIAL_BAUD);
    motors.begin();
    arm.begin();

    bootTime = millis();
    lastInitBroadcast = 0;

    // Send first INIT immediately
    sendInit();
}

void loop() {
    // Re-broadcast INIT every 2 seconds for the first 10 seconds after boot.
    // This ensures the Pi catches INIT even if it connects late.
    // Stop broadcasting once Pi has sent any valid command (piHasAcked).
    if (!piHasAcked && (millis() - bootTime) < 10000) {
        if (millis() - lastInitBroadcast > 2000) {
            sendInit();
            lastInitBroadcast = millis();
        }
    }

    if (Serial.available() > 0) {
        String jsonLine = Serial.readStringUntil('\n');

        JsonDocument doc;
        DeserializationError error = deserializeJson(doc, jsonLine);

        if (error) {
            Serial.println("{\"status\": \"ERROR\", \"msg\": \"JSON Parse failed\"}");
            return;
        }

        // Any valid command from Pi means it's connected and ready
        piHasAcked = true;

        String cmd = doc["cmd"].as<String>();

        if (cmd == "MOVE") {
            String dirStr = doc["dir"].as<String>();
            char dir = dirStr.length() > 0 ? dirStr[0] : 'S';
            int speed = doc["speed"].as<int>();

            motors.move(dir, speed);
            Serial.println("{\"status\": \"ACK\", \"cmd\": \"MOVE\"}");

        } else if (cmd == "STOP") {
            motors.stop();
            Serial.println("{\"status\": \"ACK\", \"cmd\": \"STOP\"}");

        } else if (cmd == "PRE_PICK") {
            int x = doc["x"].as<int>();
            int y = doc["y"].as<int>();

            arm.prePickSequence(x, y);
            Serial.println("{\"status\": \"DONE\", \"cmd\": \"PRE_PICK\"}");

        } else if (cmd == "GRIP") {
            int x = doc["x"].as<int>();
            int y = doc["y"].as<int>();

            arm.gripSequence(x, y);
            Serial.println("{\"status\": \"DONE\", \"cmd\": \"GRIP\"}");

        } else if (cmd == "DROP") {
            String type = doc["type"].as<String>();
            arm.dropSequence(type);
            Serial.println("{\"status\": \"DONE\", \"cmd\": \"DROP\"}");

        } else if (cmd == "BIN") {
            String type = doc["type"].as<String>();
            String action = doc["action"].as<String>();

            arm.controlBin(type, action);
            Serial.println("{\"status\": \"ACK\", \"cmd\": \"BIN\"}");

        } else if (cmd == "PING") {
            // Pi sent a PING on startup asking ESP32 to re-announce itself.
            // Respond with INIT so the Pi knows we're alive and running.
            sendInit();

        } else {
            Serial.println("{\"status\": \"ERROR\", \"msg\": \"Unknown CMD\"}");
        }
    }
}
