#ifndef MOTORS_H
#define MOTORS_H

#include <Arduino.h>
#include "config.h"

class Motors {
public:
    void begin() {
        pinMode(ENA, OUTPUT);
        pinMode(IN1, OUTPUT);
        pinMode(IN2, OUTPUT);
        pinMode(ENB, OUTPUT);
        pinMode(IN3, OUTPUT);
        pinMode(IN4, OUTPUT);

        // Force DC motors to use high LEDC channels (14 & 15) mapped to Timer 3
        // This physically prevents them from overwriting the Timer 0/1 frequencies used by the Servos
#if defined(ESP_ARDUINO_VERSION_MAJOR) && ESP_ARDUINO_VERSION_MAJOR >= 3
        ledcAttachChannel(ENA, 1000, 8, 14);
        ledcAttachChannel(ENB, 1000, 8, 15);
#else
        // ESP32 Core 2.x explicit channel allocation
        ledcSetup(14, 1000, 8);
        ledcAttachPin(ENA, 14);
        ledcSetup(15, 1000, 8);
        ledcAttachPin(ENB, 15);
#endif
        stop();
    }

    void _setMotorSpeed(int speedA, int speedB) {
#if defined(ESP_ARDUINO_VERSION_MAJOR) && ESP_ARDUINO_VERSION_MAJOR >= 3
        ledcWrite(ENA, speedA);
        ledcWrite(ENB, speedB);
#else
        ledcWrite(14, speedA);
        ledcWrite(15, speedB);
#endif
    }

    void stop() {
        digitalWrite(IN1, LOW);
        digitalWrite(IN2, LOW);
        digitalWrite(IN3, LOW);
        digitalWrite(IN4, LOW);
        _setMotorSpeed(0, 0);
    }

    void move(char dir, int speed) {
        // Clamp speed 0-255
        if (speed < 0) speed = 0;
        if (speed > 255) speed = 255;

        switch(dir) {
            case 'F': // Forward
                _setMotorSpeed(speed, speed);
                digitalWrite(IN1, HIGH); digitalWrite(IN2, LOW);
                digitalWrite(IN3, HIGH); digitalWrite(IN4, LOW);
                break;
            case 'B': // Backward
                _setMotorSpeed(speed, speed);
                digitalWrite(IN1, LOW); digitalWrite(IN2, HIGH);
                digitalWrite(IN3, LOW); digitalWrite(IN4, HIGH);
                break;
            case 'L': // Left: Right motor forward, Left motor backward
                _setMotorSpeed(speed, speed);
                digitalWrite(IN1, LOW); digitalWrite(IN2, HIGH); // Left backward
                digitalWrite(IN3, HIGH); digitalWrite(IN4, LOW); // Right forward
                break;
            case 'R': // Right: Left motor forward, Right motor backward
                _setMotorSpeed(speed, speed);
                digitalWrite(IN1, HIGH); digitalWrite(IN2, LOW); // Left forward
                digitalWrite(IN3, LOW); digitalWrite(IN4, HIGH); // Right backward
                break;
            default:
                stop();
                break;
        }
    }
};

#endif
