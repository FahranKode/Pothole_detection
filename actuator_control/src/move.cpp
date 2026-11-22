#include "omni_wheel.hpp"

void Motor::init() {
    pinMode(in1, OUTPUT);
    pinMode(in2, OUTPUT);
    stop(); // Pastikan motor mati saat inisialisasi awal
}

void Motor::drive(uint8_t speed){
    if (speed>0){
        analogWrite(in1, speed);
        digitalWrite(in2, LOW);
    }
    else{
        digitalWrite(in1, LOW);
        analogWrite(in2, -speed);
    }

}
void MechanumWheel::stopAll() {
    frontLeft.stop();
    frontRight.stop();
    backLeft.stop();
    backRight.stop();
}


void MechanumWheel::drive(int vx, int vy, int omega) {
float rawFL = vy + vx + omega;
  float rawFR = vy - vx - omega;
  float rawRL = vy - vx + omega;
  float rawRR = vy + vx - omega;

  int maxVal=max(abs(rawFL), max(abs(rawFR), max(abs(rawRL), abs(rawRR))));
  if (maxVal>255){
    rawFL=rawFL/maxVal*255;
    rawFR=rawFR/maxVal*255;
    rawRL=rawRL/maxVal*255;
    rawRR=rawRR/maxVal*255;
  }
  // bikin fungsi atau ubah fungsi motor biar bisa handle -255 dan 255
  frontLeft.drive(rawFL);
  frontRight.drive(rawFR);
  backLeft.drive(rawRL);
  backRight.drive(rawRR);
}

// void Motor::forward(uint8_t speed) {
//     analogWrite(in1, speed);
//     digitalWrite(in2, LOW);
// }

// void Motor::backward(uint8_t speed) {
//     digitalWrite(in1, LOW);
//     analogWrite(in2, speed);
// }

void Motor::stop() {
    digitalWrite(in1, LOW);
    digitalWrite(in2, LOW);
}

// void MechanumWheel::moveForward(uint8_t speed) {
//     frontLeft.forward(speed);
//     frontRight.forward(speed);
//     backLeft.forward(speed);
//     backRight.forward(speed);
// }

// void MechanumWheel::moveBackward(uint8_t speed) {
//     frontLeft.backward(speed);
//     frontRight.backward(speed);
//     backLeft.backward(speed);
//     backRight.backward(speed);
// }

// void MechanumWheel::strafeLeft(uint8_t speed) {
//     frontLeft.backward(speed);
//     frontRight.forward(speed);
//     backLeft.forward(speed);
//     backRight.backward(speed);
// }

// void MechanumWheel::strafeRight(uint8_t speed) {
//     frontLeft.forward(speed);
//     frontRight.backward(speed);
//     backLeft.backward(speed);
//     backRight.forward(speed);
// }

// void MechanumWheel::rotateLeft(uint8_t speed) {
//     frontLeft.backward(speed);
//     frontRight.forward(speed);
//     backLeft.backward(speed);
//     backRight.forward(speed);
// }

// void MechanumWheel::rotateRight(uint8_t speed) {
//     frontLeft.forward(speed);
//     frontRight.backward(speed);
//     backLeft.forward(speed);
//     backRight.backward(speed);
// }




