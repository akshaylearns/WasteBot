#include <ArduinoJson.h>
#include "motors.h"

Motors motors;

void setup() {
    Serial.begin(SERIAL_BAUD);
    motors.begin();
    Serial.println("{\"status\":\"BOOT\",\"role\":\"DRIVE\"}");
}

void loop() {
    if (!Serial.available()) return;
    JsonDocument request;
    String line = Serial.readStringUntil('\n');
    if (deserializeJson(request, line)) return;
    String cmd = request["cmd"] | "";
    if (cmd == "PING") {
        Serial.println("{\"status\":\"INIT\",\"role\":\"DRIVE\"}");
    } else if (cmd == "STOP") {
        motors.stop();
        Serial.println("{\"status\":\"ACK\",\"cmd\":\"STOP\"}");
    } else if (cmd == "MOVE") {
        String direction = request["dir"] | "";
        motors.move(direction.length() ? direction[0] : 'S', request["speed"] | 0);
        Serial.println("{\"status\":\"ACK\",\"cmd\":\"MOVE\"}");
    } else {
        Serial.println("{\"status\":\"ERROR\"}");
    }
}
