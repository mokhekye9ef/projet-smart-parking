// TEST STEP 2 - Entry and exit HC-SR04 (ESP32)
// Prints both distances twice per second. No library needed.
// Expected: about 2-400 cm with nothing in front, the value drops when you put your hand
// in front of a sensor, and "CAR" appears below 10 cm.

const int ENTRY_TRIG = 13, ENTRY_ECHO = 34;   // shared TRIG bus (GPIO13), ECHO through the 1k / 2k divider
const int EXIT_TRIG  = 13, EXIT_ECHO  = 35;   // same TRIG bus, ECHO through the 1k / 2k divider

long readCm(int trig, int echo) {
  digitalWrite(trig, LOW);  delayMicroseconds(2);
  digitalWrite(trig, HIGH); delayMicroseconds(10);
  digitalWrite(trig, LOW);
  long us = pulseIn(echo, HIGH, 25000);
  return us == 0 ? -1 : us / 58;              // -1 = no echo
}

void show(const char* name, long cm) {
  Serial.printf("%s: ", name);
  if (cm < 0) Serial.print("no echo (check wiring)");
  else        Serial.printf("%3ld cm%s", cm, cm < 10 ? "  <-- CAR" : "");
}

void setup() {
  Serial.begin(115200);
  pinMode(ENTRY_TRIG, OUTPUT); pinMode(ENTRY_ECHO, INPUT);
  pinMode(EXIT_ECHO, INPUT);
  Serial.println("\nTEST 2 - gate sensors");
}

void loop() {
  show("ENTRY", readCm(ENTRY_TRIG, ENTRY_ECHO));
  delay(40);                                  // let the first echo die out
  Serial.print("   |   ");
  show("EXIT", readCm(EXIT_TRIG, EXIT_ECHO));
  Serial.println();
  delay(460);
}
