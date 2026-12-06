// TEST STEP 3 - Spot sensors P1, P2, P3 (ESP32)
// P1: HC-SR04 (Trig = shared bus GPIO13, Echo GPIO39/VN through divider) · P2: FC-51 (GPIO32) · P3: Sharp GP2Y0A21 (GPIO33, analog)
// No library needed. Serial Monitor at 115200.
// Expected: each spot shows "free", and "CAR" when a toy car (or your hand) is at its sensor.
// P3: note the mV value with the spot empty and with the car parked, then set P3_CAR_MV between them.

const int P1_TRIG = 13, P1_ECHO = 39;          // shared TRIG bus · VN
const int P2_FC51 = 32;                        // OUT LOW = car
const int P3_SHARP = 33;                       // analog (yellow wire)
const int SPOT_CM = 8;
const int P3_CAR_MV = 1400;

long readCm(int trig, int echo) {
  digitalWrite(trig, LOW);  delayMicroseconds(2);
  digitalWrite(trig, HIGH); delayMicroseconds(10);
  digitalWrite(trig, LOW);
  long us = pulseIn(echo, HIGH, 25000);
  return us == 0 ? -1 : us / 58;
}

void setup() {
  Serial.begin(115200);
  pinMode(P1_TRIG, OUTPUT); pinMode(P1_ECHO, INPUT);
  pinMode(P2_FC51, INPUT);
  analogSetPinAttenuation(P3_SHARP, ADC_11db);
  Serial.println("\nTEST 3 - spot sensors P1, P2, P3");
}

void loop() {
  long d1 = readCm(P1_TRIG, P1_ECHO);
  int  r2 = digitalRead(P2_FC51);
  int  mv = analogReadMilliVolts(P3_SHARP);
  float cm3 = mv > 300 ? 27.86 * pow(mv / 1000.0, -1.15) : 99;   // approx. distance

  if (d1 < 0) Serial.print("P1 (HC-SR04): NO ECHO      | ");
  else        Serial.printf("P1 (HC-SR04): %s %4ld cm | ", d1 < SPOT_CM ? "CAR " : "free", d1);
  Serial.printf("P2 (FC-51): %s raw=%d | ", r2 == LOW ? "CAR " : "free", r2);
  Serial.printf("P3 (Sharp): %s %4d mV ~%2.0f cm\n", mv > P3_CAR_MV ? "CAR " : "free", mv, cm3);
  delay(400);
}
