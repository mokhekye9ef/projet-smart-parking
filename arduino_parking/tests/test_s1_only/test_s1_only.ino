// TEST - only S1 HC-SR04 (breadboard columns 13-16) (ESP32)
// VCC = D27 V (or 5V rail) · Trig = D27 S · Gnd = D27 G
// Echo = a13 -> 1k (c13-c15) -> a15 -> VP (GPIO36) S pin · 2k (e15-e16) · jumper a16 -> GND rail
// Serial Monitor at 115200. No library needed.

const int TRIG = 27;
const int ECHO = 36;      // VP

void setup() {
  Serial.begin(115200);
  pinMode(TRIG, OUTPUT);
  pinMode(ECHO, INPUT);
  digitalWrite(TRIG, LOW);
  Serial.println("\nTEST - S1 only (Trig GPIO27, Echo GPIO36/VP)");
}

void loop() {
  int idle = digitalRead(ECHO);                 // must be 0 when nothing happens

  digitalWrite(TRIG, LOW);  delayMicroseconds(2);
  digitalWrite(TRIG, HIGH); delayMicroseconds(10);
  digitalWrite(TRIG, LOW);
  long us = pulseIn(ECHO, HIGH, 30000);         // echo pulse length in microseconds

  if (us == 0) {
    Serial.printf("NO ECHO   (echo pin at rest = %d)\n", idle);
  } else {
    long cm = us / 58;
    Serial.printf("%4ld cm   (pulse %5ld us)  %s\n", cm, us, cm < 8 ? "<-- CAR" : "");
  }
  delay(300);
}
