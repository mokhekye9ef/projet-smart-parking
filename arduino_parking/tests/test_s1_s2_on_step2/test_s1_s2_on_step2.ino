// TEST - S1 and S2 HC-SR04 plugged on the STEP 2 wiring (ESP32)
// S1 sensor -> entry wires : VCC = D13 V · Trig = D13 S · Echo = a3 (divider -> GPIO34) · Gnd = D13 G
// S2 sensor -> exit wires  : VCC = D14 V · Trig = D14 S · Echo = a8 (divider -> GPIO35) · Gnd = D14 G
// No library needed. Serial Monitor at 115200.

const int S1_TRIG = 13, S1_ECHO = 34;   // S1 sensor on the entry wiring
const int S2_TRIG = 14, S2_ECHO = 35;   // S2 sensor on the exit wiring
const int CAR_CM = 10;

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
  Serial.println("\nTEST - S1 and S2 sensors on the step 2 wiring");
}

void loop() {
  show("S1 sensor (entry wiring)", readCm(S1_TRIG, S1_ECHO));
  delay(50);                                    // avoid cross-talk
  Serial.print("|  ");
  show("S2 sensor (exit wiring)", readCm(S2_TRIG, S2_ECHO));
  Serial.println();
  delay(400);
}
