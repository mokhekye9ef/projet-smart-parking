// TEST - S1 and S2 HC-SR04 on THEIR OWN wiring (columns 13-16 and 18-21) (ESP32)
// S1: VCC = D27 V · Trig = D27 S · Echo = a13 -> 1k c13-c15 -> a15 -> VP (GPIO36) S · 2k e15-e16 · a16 -> GND rail · Gnd = D27 G
// S2: VCC = D26 V · Trig = D26 S · Echo = a18 -> 1k c18-c20 -> a20 -> VN (GPIO39) S · 2k e20-e21 · a21 -> GND rail · Gnd = D26 G
// No library needed. Serial Monitor at 115200.

const int S1_TRIG = 27, S1_ECHO = 36;   // VP
const int S2_TRIG = 26, S2_ECHO = 39;   // VN
const int CAR_CM = 8;

long readCm(int trig, int echo) {
  digitalWrite(trig, LOW);  delayMicroseconds(2);
  digitalWrite(trig, HIGH); delayMicroseconds(10);
  digitalWrite(trig, LOW);
  long us = pulseIn(echo, HIGH, 30000);
  return us == 0 ? -1 : us / 58;               // -1 = no echo
}

void show(const char* name, long cm) {
  if (cm < 0)            Serial.printf("%s: NO ECHO        ", name);
  else if (cm < CAR_CM)  Serial.printf("%s: %3ld cm  CAR   ", name, cm);
  else                   Serial.printf("%s: %3ld cm  free  ", name, cm);
}

void setup() {
  Serial.begin(115200);
  pinMode(S1_TRIG, OUTPUT); pinMode(S1_ECHO, INPUT);
  pinMode(S2_TRIG, OUTPUT); pinMode(S2_ECHO, INPUT);
  Serial.println("\nTEST - S1 (cols 13-16) and S2 (cols 18-21) on their own wiring");
}

void loop() {
  show("S1 (D27 / VP)", readCm(S1_TRIG, S1_ECHO));
  delay(50);
  Serial.print("|  ");
  show("S2 (D26 / VN)", readCm(S2_TRIG, S2_ECHO));
  Serial.println();
  delay(400);
}
