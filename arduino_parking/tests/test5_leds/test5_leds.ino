// TEST STEP 5 - Spot RGB LEDs (blue + green) and white path LEDs (ESP32)
// No library needed. Serial Monitor at 115200.
// Expected: W1 (entrance) is always ON (wired to 5V).
//   1) P1, P2, P3: blue 1 s, then green 1 s, then blue flashing 2 s
//   2) W2, W3, W4 (in front of P1, P2, P3), then W5 (exit) one after the other
//   3) everything ON for 2 s, then everything OFF for 1 s, repeat.

const int SPOT_BLUE[3]  = {4, 17, 14};      // P1, P2, P3 blue leg
const int SPOT_GREEN[3] = {16, 5, 26};      // P1, P2, P3 green leg
const int WHITE[4]      = {23, 15, 2, 27};  // W2, W3, W4, W5 (as wired on the board)
const char* WNAME[4]    = {"W2 (in front of P1)", "W3 (in front of P2)", "W4 (in front of P3)", "W5 (exit)"};

void allOff() {
  for (int i = 0; i < 3; i++) { digitalWrite(SPOT_BLUE[i], LOW); digitalWrite(SPOT_GREEN[i], LOW); }
  for (int i = 0; i < 4; i++) digitalWrite(WHITE[i], LOW);
}

void setup() {
  Serial.begin(115200);
  for (int i = 0; i < 3; i++) { pinMode(SPOT_BLUE[i], OUTPUT); pinMode(SPOT_GREEN[i], OUTPUT); }
  for (int i = 0; i < 4; i++) pinMode(WHITE[i], OUTPUT);
  allOff();
  Serial.println("\nTEST 5 - LEDs (W1 should be ON all the time)");
}

void loop() {
  for (int s = 0; s < 3; s++) {
    Serial.printf("P%d blue\n", s + 1);
    digitalWrite(SPOT_BLUE[s], HIGH); delay(1000); digitalWrite(SPOT_BLUE[s], LOW);
    Serial.printf("P%d green\n", s + 1);
    digitalWrite(SPOT_GREEN[s], HIGH); delay(1000); digitalWrite(SPOT_GREEN[s], LOW);
    Serial.printf("P%d blue flashing\n", s + 1);
    for (int k = 0; k < 5; k++) { digitalWrite(SPOT_BLUE[s], HIGH); delay(200); digitalWrite(SPOT_BLUE[s], LOW); delay(200); }
  }
  for (int i = 0; i < 4; i++) {
    Serial.println(WNAME[i]);
    digitalWrite(WHITE[i], HIGH); delay(1000); digitalWrite(WHITE[i], LOW); delay(200);
  }
  Serial.println("ALL ON (blue + green = cyan on the RGB LEDs)");
  for (int i = 0; i < 3; i++) { digitalWrite(SPOT_BLUE[i], HIGH); digitalWrite(SPOT_GREEN[i], HIGH); }
  for (int i = 0; i < 4; i++) digitalWrite(WHITE[i], HIGH);
  delay(2000);
  Serial.println("ALL OFF");
  allOff();
  delay(1000);
}
