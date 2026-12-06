// Smart Parking - test: RGB LED only (common cathode)
// Wiring: R -> 220 ohm -> GPIO25 | G -> 220 ohm -> GPIO26 | B -> 220 ohm -> GPIO32 | longest leg -> GND
// Shows the 4 spot states of the project: blue (empty), cyan (reserved),
// green (correct car), blinking red (wrong car). No library needed.

const int LED_R = 25;
const int LED_G = 26;
const int LED_B = 32;

// Common cathode: HIGH = on. If your LED is common ANODE (longest leg on 3V3), set this to true.
const bool COMMON_ANODE = false;

void setColor(bool r, bool g, bool b) {
  if (COMMON_ANODE) { r = !r; g = !g; b = !b; }
  digitalWrite(LED_R, r);
  digitalWrite(LED_G, g);
  digitalWrite(LED_B, b);
}

void show(const char* name, bool r, bool g, bool b, int ms) {
  Serial.println(name);
  setColor(r, g, b);
  delay(ms);
}

void setup() {
  Serial.begin(115200);
  pinMode(LED_R, OUTPUT);
  pinMode(LED_G, OUTPUT);
  pinMode(LED_B, OUTPUT);
  setColor(0, 0, 0);
  Serial.println("RGB LED test started");
}

void loop() {
  // 1) each colour alone: check the wiring
  show("RED",   1, 0, 0, 1000);
  show("GREEN", 0, 1, 0, 1000);
  show("BLUE",  0, 0, 1, 1000);
  show("OFF",   0, 0, 0, 500);

  // 2) the project's spot states
  show("Spot EMPTY    -> blue",  0, 0, 1, 2000);
  show("Spot RESERVED -> cyan",  0, 1, 1, 2000);
  show("Spot CORRECT  -> green", 0, 1, 0, 2000);

  Serial.println("Spot WRONG    -> blinking red");
  for (int i = 0; i < 8; i++) {
    setColor(1, 0, 0); delay(300);
    setColor(0, 0, 0); delay(300);
  }

  show("OFF", 0, 0, 0, 1000);
}
