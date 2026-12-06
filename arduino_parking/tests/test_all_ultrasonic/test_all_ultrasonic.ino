// TEST - all 4 HC-SR04 at once (ESP32)
// ENTRY (D13 / GPIO34) · EXIT (D14 / GPIO35) · S1 (D27 / GPIO36 VP) · S2 (D26 / GPIO39 VN)
// Every ECHO goes through its 1k / 2k divider. No library needed.
// Use it for the swap test: move a sensor between positions and see if "no echo" follows
// the SENSOR (sensor faulty) or stays on the POSITION (wiring / divider faulty).

struct US { const char* name; int trig; int echo; };
US sensors[4] = {
  {"ENTRY", 13, 34},
  {"EXIT ", 14, 35},
  {"S1   ", 27, 36},
  {"S2   ", 26, 39},
};

long readCm(int trig, int echo) {
  digitalWrite(trig, LOW);  delayMicroseconds(2);
  digitalWrite(trig, HIGH); delayMicroseconds(10);
  digitalWrite(trig, LOW);
  long us = pulseIn(echo, HIGH, 30000);
  return us == 0 ? -1 : us / 58;
}

void setup() {
  Serial.begin(115200);
  for (auto &s : sensors) { pinMode(s.trig, OUTPUT); pinMode(s.echo, INPUT); }
  Serial.println("\nTEST - all ultrasonic sensors");
}

void loop() {
  for (auto &s : sensors) {
    long cm = readCm(s.trig, s.echo);
    if (cm < 0) Serial.printf("%s: no echo   ", s.name);
    else        Serial.printf("%s: %3ld cm    ", s.name, cm);
    delay(50);                                // avoid cross-talk between sensors
  }
  Serial.println();
  delay(300);
}
