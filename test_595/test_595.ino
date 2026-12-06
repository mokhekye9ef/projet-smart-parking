// Smart Parking - test: one 74HCT595 driving 2 RGB LEDs (P1, P2)
// Wiring (breadboard sheet plaque-595.svg):
//   DS (pin 14) -> GPIO23 | ST_CP (pin 12) -> GPIO16 | SH_CP (pin 11) -> GPIO4
//   VCC (16) + MR (10) -> 5V | OE (13) + GND (8) -> GND
//   Q1 Q2 Q3 -> 220 ohm -> P1 R G B | Q4 Q5 Q6 -> 220 ohm -> P2 R G B
// No library needed.

const int SR_DATA  = 23;
const int SR_LATCH = 16;
const int SR_CLOCK = 4;

// bit number of each LED colour on the 74HCT595 (Q1 = bit 1 ... Q6 = bit 6)
const int P1_R = 1, P1_G = 2, P1_B = 3;
const int P2_R = 4, P2_G = 5, P2_B = 6;

byte outputs = 0;

void push() {                                // send the byte to the chip
  digitalWrite(SR_LATCH, LOW);
  shiftOut(SR_DATA, SR_CLOCK, MSBFIRST, outputs);
  digitalWrite(SR_LATCH, HIGH);
}

void setLed(int r, int g, int b, bool R, bool G, bool B) {
  bitWrite(outputs, r, R);
  bitWrite(outputs, g, G);
  bitWrite(outputs, b, B);
}
void setP1(bool R, bool G, bool B) { setLed(P1_R, P1_G, P1_B, R, G, B); }
void setP2(bool R, bool G, bool B) { setLed(P2_R, P2_G, P2_B, R, G, B); }

void step(const char* msg, int ms) { Serial.println(msg); push(); delay(ms); }

void setup() {
  Serial.begin(115200);
  pinMode(SR_DATA, OUTPUT);
  pinMode(SR_LATCH, OUTPUT);
  pinMode(SR_CLOCK, OUTPUT);
  outputs = 0; push();                       // all LEDs off
  Serial.println("74HCT595 test started");
}

void loop() {
  // 1) each colour alone, P1 then P2 (checks every wire)
  setP1(1,0,0); setP2(0,0,0); step("P1 red",   700);
  setP1(0,1,0);               step("P1 green", 700);
  setP1(0,0,1);               step("P1 blue",  700);
  setP1(0,0,0); setP2(1,0,0); step("P2 red",   700);
  setP2(0,1,0);               step("P2 green", 700);
  setP2(0,0,1);               step("P2 blue",  700);

  // 2) parking states
  setP1(0,0,1); setP2(0,0,1); step("Both empty -> blue", 2000);
  setP1(0,1,0); setP2(0,0,1); step("P1 correct car -> green", 2000);

  Serial.println("P2 wrong car -> blinking red");
  for (int i = 0; i < 6; i++) {
    setP2(1,0,0); push(); delay(300);
    setP2(0,0,0); push(); delay(300);
  }
  outputs = 0; step("All off", 1000);
}
