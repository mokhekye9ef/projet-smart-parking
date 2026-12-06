// Smart Parking - test: HC-SR04 + HW-508 buzzer + RGB LED (common cathode)
// Car present  -> LED GREEN + one beep when it arrives
// No car       -> LED RED
// No library needed.

// ---------- Pins ----------
const int TRIG = 13;
const int ECHO = 34;        // through the 1k / 2k divider
const int BUZZER = 27;      // HW-508 "S"
const int LED_R = 25;       // through 220 ohm
const int LED_G = 26;       // through 220 ohm
const int LED_B = 32;       // through 220 ohm (not used here, kept OFF)

// ---------- Settings ----------
const int CAR_CM = 10;      // closer than this = car present
const int FREQ = 2000;      // beep pitch
const int SILENT_LEVEL = LOW;   // set to HIGH if the buzzer never stops

bool present = false;
int nearCount = 0;          // simple debounce

void beep(int ms) {
  tone(BUZZER, FREQ);
  delay(ms);
  noTone(BUZZER);
  digitalWrite(BUZZER, SILENT_LEVEL);
}

void setColor(bool r, bool g, bool b) {
  digitalWrite(LED_R, r);
  digitalWrite(LED_G, g);
  digitalWrite(LED_B, b);
}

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
  pinMode(LED_R, OUTPUT);
  pinMode(LED_G, OUTPUT);
  pinMode(LED_B, OUTPUT);
  digitalWrite(BUZZER, SILENT_LEVEL);

  // start-up check: R, G, B one after the other + a short beep
  setColor(1, 0, 0); delay(400);
  setColor(0, 1, 0); delay(400);
  setColor(0, 0, 1); delay(400);
  beep(100);
  setColor(1, 0, 0);                 // start as "no car" = red
  Serial.println("Test ready: put your hand in front of the sensor");
}

void loop() {
  long d = readDistanceCm();
  bool near = d < CAR_CM;

  // debounce: need 2 readings in a row to change state
  nearCount = near ? min(nearCount + 1, 3) : max(nearCount - 1, 0);
  bool nowPresent = nearCount >= 2;

  if (nowPresent != present) {
    present = nowPresent;
    if (present) {
      setColor(0, 1, 0);             // GREEN
      beep(150);                     // one beep when the car arrives
      Serial.println(">>> Car present: GREEN");
    } else {
      setColor(1, 0, 0);             // RED
      Serial.println(">>> No car: RED");
    }
  }

  Serial.printf("Distance: %ld cm\n", d);
  delay(100);
}
