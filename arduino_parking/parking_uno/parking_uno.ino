// Automated parking - Arduino UNO + Sensor Shield V5
//
// Layout: 4 spots in 2 facing rows      S1  S2
//                                ENTRY ---W2---W3--- W4 --- W5 --> EXIT
//                                         S3  S4
//   W2 sits between S1 and S3 (left pair), W3 between S2 and S4 (right pair).
//
// Spot sensors (real occupancy):
//   S1, S2 : HC-SR04 in single-pin mode (Trig and Echo joined on the module)
//   S3     : FC-51 IR obstacle sensor   (OUT LOW  = car)
//   S4     : KY-033 IR tracking sensor  (S   HIGH = car, check yours)
//
// Sequence:
//  1. Car at entry (ultrasonic)      -> buzzer 3 s   (if no spot is available: 3 short beeps, stays closed)
//  2. Entry barrier opens, one random AVAILABLE spot is assigned (free and not reserved):
//       - its RGB LED turns green for 10 s (all other RGB LEDs stay off)
//       - white LEDs: W1 on, only the direction LED of that spot on, W4 + W5 off
//  3. After the 10 s green phase + 3 s wait -> white LEDs back to the initial state
//  4. Entry barrier closes 2 s after the car has passed
//  5. Car at exit (ultrasonic)       -> exit barrier opens, closes 2 s after the car has passed
//  Spots become occupied / free from their own sensor.
// Library: Servo (built into the Arduino IDE)

#include <Servo.h>

// ---------- Pins (see wiring table) ----------
const int ENTRY_TRIG  = 2;
const int ENTRY_ECHO  = 3;
const int EXIT_TRIG   = A0;     // digital pin 14
const int EXIT_ECHO   = A1;     // digital pin 15
const int BUZZER      = 5;
const int SERVO_EXIT  = 6;
const int SERVO_ENTRY = 7;
const int SPOT_GREEN[4] = {13, 12, 11, 10};   // green leg of the RGB LED of S1, S2, S3, S4
const int W2_LEFT     = 8;                    // direction to S1 / S3
const int W3_RIGHT    = 4;                    // direction to S2 / S4
const int W45_EXIT    = A2;                   // W4 + W5 exit path (both on this pin)
// W1 (entrance) is wired to the 5V rail through its resistor: always ON, no pin needed.
const int S1_US       = 9;                    // HC-SR04 single-pin (Trig+Echo)
const int S2_US       = A3;                   // HC-SR04 single-pin (Trig+Echo)
const int S3_FC51     = A4;
const int S4_KY033    = A5;

// ---------- Settings ----------
const int CAR_CM  = 10;                       // gate sensors: closer than this = car
const int SPOT_CM = 8;                        // spot HC-SR04: closer than this = car parked
const int FC51_CAR_LEVEL  = LOW;              // FC-51 output when a car is there
const int KY033_CAR_LEVEL = HIGH;             // KY-033 output when a car is there (swap if yours is reversed)
const int GATE_CLOSED = 0;                    // servo angles (adjust to your barrier)
const int GATE_OPEN   = 90;
const unsigned long BUZZ_MS       = 3000;     // buzzer before the barrier opens
const unsigned long GREEN_MS      = 10000;    // assigned spot green
const unsigned long RESET_WAIT_MS = 3000;     // extra wait before the white LEDs reset
const unsigned long CLEAR_MS      = 2000;     // barrier closes 2 s after the car has passed
const unsigned long RESERVE_MS    = 30000;    // an assigned spot stays reserved until the car parks (max 30 s)
const int BUZZ_FREQ = 2000;

Servo entryGate, exitGate;

// ---------- State ----------
enum EntryState { IDLE, BUZZING, OPEN, FULL };
EntryState entryState = IDLE;
unsigned long entryTimer = 0, entryClearTime = 0;

bool exitOpen = false;
unsigned long exitClearTime = 0;

bool occupied[4] = {false, false, false, false};   // from the spot sensors
int  spotCount[4] = {0, 0, 0, 0};
bool reserved[4] = {false, false, false, false};   // assigned, car not parked yet
unsigned long reservedAt[4];

int greenSpot = -1;
bool guiding = false;
unsigned long guideStart = 0;
bool seeded = false;

int entryCount = 0, exitCount = 0;

// ---------- Sensors ----------
long readDistanceCm(int trig, int echo) {
  digitalWrite(trig, LOW);  delayMicroseconds(2);
  digitalWrite(trig, HIGH); delayMicroseconds(10);
  digitalWrite(trig, LOW);
  long us = pulseIn(echo, HIGH, 25000);
  if (us == 0) return 999;
  return us / 58;
}

long readSinglePinCm(int pin) {                       // HC-SR04 with Trig and Echo joined
  pinMode(pin, OUTPUT);
  digitalWrite(pin, LOW);  delayMicroseconds(2);
  digitalWrite(pin, HIGH); delayMicroseconds(10);
  digitalWrite(pin, LOW);
  pinMode(pin, INPUT);
  long us = pulseIn(pin, HIGH, 25000);
  if (us == 0) return 999;
  return us / 58;
}

bool carPresent(int trig, int echo, int &count) {
  bool near = readDistanceCm(trig, echo) < CAR_CM;
  if (near) { if (count < 3) count++; } else { if (count > 0) count--; }
  return count >= 2;
}

bool spotRaw(int i) {
  switch (i) {
    case 0:  return readSinglePinCm(S1_US) < SPOT_CM;
    case 1:  return readSinglePinCm(S2_US) < SPOT_CM;
    case 2:  return digitalRead(S3_FC51) == FC51_CAR_LEVEL;
    default: return digitalRead(S4_KY033) == KY033_CAR_LEVEL;
  }
}

void updateSpots(unsigned long now) {
  for (int i = 0; i < 4; i++) {
    bool raw = spotRaw(i);
    if (raw) { if (spotCount[i] < 3) spotCount[i]++; } else { if (spotCount[i] > 0) spotCount[i]--; }
    bool occ = spotCount[i] >= 2;
    if (occ != occupied[i]) {
      occupied[i] = occ;
      Serial.print("Spot S"); Serial.print(i + 1); Serial.println(occ ? " occupied" : " free");
      if (occ) reserved[i] = false;                 // the car has parked
    }
    if (reserved[i] && now - reservedAt[i] >= RESERVE_MS) reserved[i] = false;
    delay(5);
  }
}

// ---------- LEDs ----------
void whiteInitial() {
  digitalWrite(W2_LEFT, HIGH);
  digitalWrite(W3_RIGHT, HIGH);
  digitalWrite(W45_EXIT, HIGH);
}

void whiteGuide(int spot) {
  bool left = (spot == 0 || spot == 2);             // S1 / S3 -> W2, S2 / S4 -> W3
  digitalWrite(W2_LEFT, left ? HIGH : LOW);
  digitalWrite(W3_RIGHT, left ? LOW : HIGH);
  digitalWrite(W45_EXIT, LOW);
}

void allGreenOff() {
  for (int i = 0; i < 4; i++) digitalWrite(SPOT_GREEN[i], LOW);
}

// ---------- Spot assignment ----------
int pickAvailableSpot() {
  int list[4], n = 0;
  for (int i = 0; i < 4; i++) if (!occupied[i] && !reserved[i]) list[n++] = i;
  if (n == 0) return -1;
  return list[random(n)];
}

void assignSpot(unsigned long now) {
  int spot = pickAvailableSpot();
  reserved[spot] = true;
  reservedAt[spot] = now;
  allGreenOff();
  digitalWrite(SPOT_GREEN[spot], HIGH);
  greenSpot = spot;
  whiteGuide(spot);
  guiding = true;
  guideStart = now;
  Serial.print("Assigned spot: S"); Serial.println(spot + 1);
}

// ---------- Setup ----------
void setup() {
  Serial.begin(9600);
  pinMode(ENTRY_TRIG, OUTPUT); pinMode(ENTRY_ECHO, INPUT);
  pinMode(EXIT_TRIG, OUTPUT);  pinMode(EXIT_ECHO, INPUT);
  pinMode(BUZZER, OUTPUT);
  for (int i = 0; i < 4; i++) pinMode(SPOT_GREEN[i], OUTPUT);
  pinMode(W2_LEFT, OUTPUT); pinMode(W3_RIGHT, OUTPUT); pinMode(W45_EXIT, OUTPUT);
  pinMode(S3_FC51, INPUT);  pinMode(S4_KY033, INPUT);

  allGreenOff();                     // RGB LEDs OFF by default
  whiteInitial();                    // W1 (hard-wired) + W2..W5 ON

  entryGate.attach(SERVO_ENTRY);
  exitGate.attach(SERVO_EXIT);
  entryGate.write(GATE_CLOSED);
  delay(300);
  exitGate.write(GATE_CLOSED);
  Serial.println("Parking system ready");
}

// ---------- Main loop ----------
void loop() {
  unsigned long now = millis();

  // ===== ENTRY =====
  bool carIn = carPresent(ENTRY_TRIG, ENTRY_ECHO, entryCount);
  switch (entryState) {
    case IDLE:
      if (carIn) {
        if (!seeded) { randomSeed(micros()); seeded = true; }   // car arrival time = random seed
        if (pickAvailableSpot() < 0) {
          for (int i = 0; i < 3; i++) { tone(BUZZER, BUZZ_FREQ); delay(150); noTone(BUZZER); delay(150); }
          entryState = FULL;
          Serial.println("No spot available");
        } else {
          tone(BUZZER, BUZZ_FREQ);
          entryTimer = now;
          entryState = BUZZING;
          Serial.println("Car at entry: buzzer");
        }
      }
      break;

    case BUZZING:
      if (now - entryTimer >= BUZZ_MS) {
        noTone(BUZZER);
        if (pickAvailableSpot() < 0) { entryState = FULL; break; }   // a spot filled during the buzzer
        entryGate.write(GATE_OPEN);
        assignSpot(now);
        entryClearTime = now;
        entryState = OPEN;
        Serial.println("Entry barrier OPEN");
      }
      break;

    case OPEN:
      if (carIn) entryClearTime = now;
      else if (now - entryClearTime >= CLEAR_MS) {
        entryGate.write(GATE_CLOSED);
        entryState = IDLE;
        Serial.println("Entry barrier CLOSED");
      }
      break;

    case FULL:
      if (!carIn) entryState = IDLE;
      break;
  }

  delay(20);

  // ===== EXIT =====
  bool carOut = carPresent(EXIT_TRIG, EXIT_ECHO, exitCount);
  if (!exitOpen && carOut) {
    exitGate.write(GATE_OPEN);
    exitOpen = true;
    exitClearTime = now;
    Serial.println("Exit barrier OPEN");
  }
  if (exitOpen) {
    if (carOut) exitClearTime = now;
    else if (now - exitClearTime >= CLEAR_MS) {
      exitGate.write(GATE_CLOSED);
      exitOpen = false;
      Serial.println("Exit barrier CLOSED");
    }
  }

  delay(20);

  // ===== SPOT SENSORS =====
  updateSpots(now);

  // ===== GUIDANCE TIMING =====
  if (guiding) {
    if (greenSpot >= 0 && now - guideStart >= GREEN_MS) {
      digitalWrite(SPOT_GREEN[greenSpot], LOW);
      greenSpot = -1;
    }
    if (now - guideStart >= GREEN_MS + RESET_WAIT_MS) {
      whiteInitial();
      guiding = false;
      Serial.println("White LEDs reset");
    }
  }
}
