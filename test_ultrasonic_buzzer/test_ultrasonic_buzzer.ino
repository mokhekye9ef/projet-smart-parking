// Smart Parking - test: HC-SR04 + HW-508 buzzer module
// Works like a car parking sensor: the closer the object, the faster the beeps.
// No library needed. Uses tone(), so it works with a passive OR an active buzzer.

const int TRIG = 13;
const int ECHO = 34;       // through the 1k / 2k divider
const int BUZZER = 27;     // HW-508 "S" pin

const int FREQ = 2000;     // beep pitch in Hz (try 1000..4000)
const int MAX_CM = 30;     // start beeping below this distance
const int STOP_CM = 5;     // continuous tone below this distance

// If the buzzer sounds ALL THE TIME (even when it should be silent),
// your module is "active LOW": change this to HIGH.
const int SILENT_LEVEL = LOW;

void beepOn()  { tone(BUZZER, FREQ); }
void beepOff() { noTone(BUZZER); digitalWrite(BUZZER, SILENT_LEVEL); }

long readDistanceCm() {
  digitalWrite(TRIG, LOW);  delayMicroseconds(2);
  digitalWrite(TRIG, HIGH); delayMicroseconds(10);
  digitalWrite(TRIG, LOW);
  long us = pulseIn(ECHO, HIGH, 25000);
  if (us == 0) return 999;
  return us / 58;
}

void setup() {
  Serial.begin(115200);
  pinMode(TRIG, OUTPUT);
  pinMode(ECHO, INPUT);
  pinMode(BUZZER, OUTPUT);
  beepOff();

  // start-up: 2 short beeps = buzzer works
  for (int i = 0; i < 2; i++) { beepOn(); delay(120); beepOff(); delay(120); }
  Serial.println("Test ready: move your hand toward the sensor");
}

void loop() {
  long d = readDistanceCm();
  Serial.printf("Distance: %ld cm\n", d);

  if (d <= STOP_CM) {                 // very close: continuous tone
    beepOn();
    delay(100);
  } else if (d < MAX_CM) {            // closer = shorter pause between beeps
    int pause = map(d, STOP_CM, MAX_CM, 50, 600);
    beepOn();  delay(60);
    beepOff(); delay(pause);
  } else {                            // nothing near: silent
    beepOff();
    delay(100);
  }
}
