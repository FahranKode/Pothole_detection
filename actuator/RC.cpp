#define BLYNK_TEMPLATE_ID "TMPL6ARk29A_C"
#define BLYNK_TEMPLATE_NAME "Proyek Sem 3"
#define BLYNK_AUTH_TOKEN "Ku3jyftXqEAYwnq-UQkgw-27POAB1R0X"

#include <WiFi.h>
#include <BlynkSimpleEsp32.h>
#include <ESP32Servo.h>

char ssid[] = "POCO X3 NFC";
char pass[] = "a245c94882a5";

#define FL_IN1 25
#define FL_IN2 26
#define FR_IN3 14  
#define FR_IN4 27
-
#define RL_IN1 32
#define RL_IN2 33
#define RR_IN3 19  
#define RR_IN4 18

#define SERVO_PIN 23
const int SERVO_STOP_US = 1500;   
const int SERVO_MAX_DELTA = 200;  

const int MIN_PWM = 40;
const int DEADZONE = 25;

Servo steeringServo;

int steering = 0;      
int throttle = 0;      
int maxSpeedPct = 60;  
unsigned long lastReconnectAttempt = 0;

void driveDRV8833(int inA, int inB, int speed) {
  speed = constrain(speed, -255, 255);

  if (abs(speed) < DEADZONE) {
    analogWrite(inA, 0);
    analogWrite(inB, 0);
    return;
  }

  int maxPwm = map(maxSpeedPct, 0, 100, 0, 255);
  int effectiveMin = min(MIN_PWM, maxPwm);
  int pwmOut = map(abs(speed), DEADZONE, 255, effectiveMin, maxPwm);

  if (speed > 0) {
    analogWrite(inA, pwmOut);
    analogWrite(inB, 0);
  } else {
    analogWrite(inA, 0);
    analogWrite(inB, pwmOut);
  }
}

void updateOmniDrive() {
  int servoPulse = SERVO_STOP_US;
  if (abs(steering) >= DEADZONE) {
    servoPulse = SERVO_STOP_US + map(steering, -255, 255, -SERVO_MAX_DELTA, SERVO_MAX_DELTA);
  }
  steeringServo.writeMicroseconds(servoPulse);

  int leftSpeed  = constrain(throttle + steering, -255, 255);
  int rightSpeed = constrain(throttle - steering, -255, 255);

  driveDRV8833(FL_IN1, FL_IN2, leftSpeed);
  driveDRV8833(FR_IN3, FR_IN4, rightSpeed);
  driveDRV8833(RL_IN1, RL_IN2, leftSpeed);
  driveDRV8833(RR_IN3, RR_IN4, rightSpeed);
}

void stopAllMotors() {
  throttle = 0;
  steering = 0;
  updateOmniDrive();
}

BLYNK_WRITE(V2) {
  steering = param.asInt();
  updateOmniDrive();
}

BLYNK_WRITE(V3) {
  throttle = param.asInt();
  updateOmniDrive();
}

BLYNK_WRITE(V6) {
  maxSpeedPct = constrain(param.asInt(), 15, 100);
  updateOmniDrive();
}

BLYNK_CONNECTED() {
  Serial.println("Blynk Cloud Online!");
  stopAllMotors();
  Blynk.virtualWrite(V2, 0);
  Blynk.virtualWrite(V3, 0);
  Blynk.syncVirtual(V6);
}

void setup() {
  Serial.begin(115200);

  ESP32PWM::allocateTimer(0);
  steeringServo.setPeriodHertz(50);
  steeringServo.attach(SERVO_PIN, 500, 2400);
  steeringServo.writeMicroseconds(SERVO_STOP_US);

  int allPins[] = {
    FL_IN1, FL_IN2, FR_IN3, FR_IN4,
    RL_IN1, RL_IN2, RR_IN3, RR_IN4
  };
  for (int i = 0; i < 8; i++) {
    pinMode(allPins[i], OUTPUT);
    analogWrite(allPins[i], 0);
  }

  delay(500);

  WiFi.mode(WIFI_STA);
  WiFi.begin(ssid, pass);
  WiFi.setSleep(false);
  Blynk.config(BLYNK_AUTH_TOKEN, "sgp1.blynk.cloud", 80);
}

void loop() {
  if (WiFi.status() == WL_CONNECTED) {
    if (Blynk.connected()) {
      Blynk.run();
    } else if (millis() - lastReconnectAttempt > 5000) {
      lastReconnectAttempt = millis();
      Blynk.connect();
    }
  } else {
    stopAllMotors();
    if (millis() - lastReconnectAttempt > 5000) {
      lastReconnectAttempt = millis();
      WiFi.disconnect();
      WiFi.begin(ssid, pass);
    }
  }
}