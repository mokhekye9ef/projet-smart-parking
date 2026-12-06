// TEST - the two SG90 barriers (entry on GPIO18, exit on GPIO19)
// Library: ESP32Servo · Board: ESP32 Dev Module · Serial Monitor 115200
// Automatic loop: entry opens/closes, then exit opens/closes, then both together.
// Or type in the Serial Monitor: 1 = open entry, 2 = close entry, 3 = open exit, 4 = close exit, a = auto loop on/off

#include <ESP32Servo.h>

const int SERVO_ENTRY = 18, SERVO_EXIT = 19;
const int GATE_CLOSED = 0, GATE_OPEN = 90;

Servo entryGate, exitGate;
bool autoLoop = true;

void move(Servo &s, int angle, const char *msg) {
  s.write(angle);
  Serial.println(msg);
}

void setup() {
  Serial.begin(115200);
  ESP32PWM::allocateTimer(0); ESP32PWM::allocateTimer(1);
  ESP32PWM::allocateTimer(2); ESP32PWM::allocateTimer(3);
  entryGate.setPeriodHertz(50); exitGate.setPeriodHertz(50);
  bool a = entryGate.attach(SERVO_ENTRY, 500, 2400);
  bool b = exitGate.attach(SERVO_EXIT, 500, 2400);
  Serial.printf("\nTEST SERVOS - entry attach %s (GPIO%d), exit attach %s (GPIO%d)\n",
                a ? "OK" : "FAILED", SERVO_ENTRY, b ? "OK" : "FAILED", SERVO_EXIT);
  entryGate.write(GATE_CLOSED); exitGate.write(GATE_CLOSED);
  Serial.println("Commands: 1 open entry · 2 close entry · 3 open exit · 4 close exit · a auto on/off");
  delay(1000);
}

void loop() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '1') move(entryGate, GATE_OPEN,   "Entry -> OPEN");
    if (c == '2') move(entryGate, GATE_CLOSED, "Entry -> CLOSED");
    if (c == '3') move(exitGate,  GATE_OPEN,   "Exit -> OPEN");
    if (c == '4') move(exitGate,  GATE_CLOSED, "Exit -> CLOSED");
    if (c == 'a') { autoLoop = !autoLoop; Serial.printf("Auto loop %s\n", autoLoop ? "ON" : "OFF"); }
  }
  if (!autoLoop) return;

  move(entryGate, GATE_OPEN,   "Entry -> OPEN");   delay(1500);
  move(entryGate, GATE_CLOSED, "Entry -> CLOSED"); delay(1500);
  move(exitGate,  GATE_OPEN,   "Exit -> OPEN");    delay(1500);
  move(exitGate,  GATE_CLOSED, "Exit -> CLOSED");  delay(1500);
  entryGate.write(GATE_OPEN); exitGate.write(GATE_OPEN);     Serial.println("BOTH -> OPEN");   delay(1500);
  entryGate.write(GATE_CLOSED); exitGate.write(GATE_CLOSED); Serial.println("BOTH -> CLOSED"); delay(2500);
}
