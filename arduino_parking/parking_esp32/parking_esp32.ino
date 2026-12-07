// Automated parking - ESP32 DevKit (30 pins) on its expansion board
// + LCD 1602 I2C at the entry + licence-plate check (phone camera -> laptop EasyOCR -> ESP32 over the USB cable)
//
// USB SERIAL PROTOCOL (115200 baud, one line each):
//   ESP32 -> laptop : "PLATE_REQ 5"                 a car is at the entry, please read its plate (request #5)
//   laptop -> ESP32 : "RESULT 5 1 AB123"            plate AB123 registered (1) / "RESULT 5 0 XY999" refused (0)
//   ESP32 -> laptop : "TWIN <state> <entry angle> <exit angle> <buzzer> <car at entry> <car at exit>
//                           <occupied P1P2P3> <reserved P1P2P3> <white W2W3W4W5> <LCD line 1>|<LCD line 2>"
//                     full state for the digital twin, sent when something changes and every 2 s
//   ESP32 -> laptop : "WRONG_SPOT P1 expected P2"   a guided car parked in another free spot
//   All other lines are just debug messages. Close the Serial Monitor while plate_server.py runs.
//
// Layout (top view, U-shaped road):
//     ENTRY ↓  W1                     W5  ↑ EXIT
//           |                             |
//           |___ W2 _____ W3 _____ W4 ____|
//                [P1]   [P2]   [P3]
//
// ENTRY SEQUENCE
//   LCD idle : "Approchez-vous" / "Places libres: 2"   ("Parking complet" / "Revenez bientot" when no spot is free)
//   1. Car at the entry sensor  -> buzzer 3 s, LCD "Lecture plaque", the laptop is asked to read the plate
//   2. Laptop answers (RESULT line):
//        plate registered + spot available -> LCD "Bienvenue <plate>" / "Votre place: P2", barrier opens,
//                                             spot P2 blue flashing, white LEDs guide
//        plate unknown                     -> LCD "Plaque inconnue" / "Veuillez partir", barrier stays closed
//                                             until the car leaves
//        parking full                      -> LCD "Parking complet" / "Attente place..." : the car waits in a
//                                             queue and is checked again as soon as a spot frees up
//        no answer within 8 s              -> LCD "Plaque illisible" / "Veuillez partir", ONE automatic retry
//                                             after 6 s if the car stays
//   3. LCD goes back to the idle text when the barrier closes (or when the refused car leaves)
//   4. Wrong spot: if the guided car parks in another free spot, the reservation moves to it, the LCD shows
//      "Mauvaise place!" / "P1 au lieu de P2" for 4 s and the buzzer beeps once
//
// SPOTS: P1 HC-SR04 · P2 FC-51 · P3 Sharp IR · RGB: blue free, blue flashing assigned, green parked
// WHITE LEDs: W1 entry (5V, always on) · W2/W3/W4 in front of P1/P2/P3 · W5 exit
//
// Board: "ESP32 Dev Module" · Libraries: ESP32Servo, LiquidCrystal_I2C (Frank de Brabander)

#include <Wire.h>
#include <LiquidCrystal_I2C.h>
#include <ESP32Servo.h>

// ---------- Pins ----------
const int TRIG_ALL   = 13;                       // shared TRIG of the 3 HC-SR04 (entry, exit, P1)
const int ENTRY_ECHO = 34, EXIT_ECHO = 35, P1_ECHO = 39;   // each ECHO through its 1k/2k divider
const int P2_FC51    = 32;
const int P3_SHARP   = 33;                       // analog (ADC1, works with Wi-Fi)
const int BUZZER     = 25;
const int SERVO_ENTRY = 18, SERVO_EXIT = 19;
const int SPOT_BLUE[3]  = {4, 17, 14};           // P1, P2, P3 blue leg
const int SPOT_GREEN[3] = {16, 5, 26};           // P1, P2, P3 green leg
const int W_SPOT[3]     = {23, 15, 2};           // W2, W3, W4 (as wired on the board)
const int W5_EXIT       = 27;
const int LCD_SDA = 21, LCD_SCL = 22;            // expansion-board I2C header

// ---------- Settings ----------
const int ENTRY_CM = 15;                         // entry: detects the car further away (more sensitive)
const int EXIT_CM  = 6;                          // exit: car must be closer (less sensitive)
const int SPOT_CM = 8;
const int P3_CAR_MV = 1800;                      // higher = less sensitive (Sharp: closer object = more mV)
const int FC51_CAR_LEVEL = LOW;
const int GATE_CLOSED = 0, GATE_OPEN = 90;
const unsigned long BUZZ_MS        = 3000;
const unsigned long PLATE_WAIT_MS  = 8000;       // max wait for the laptop answer after detection
const unsigned long REFUSED_SHOW_MS = 6000;      // unreadable plate: retry once after this time if the car stays
const unsigned long CLEAR_MS       = 6000;       // gates close 6 s after the car has passed
const unsigned long RESERVE_MS     = 30000;
const unsigned long RESET_WAIT_MS  = 3000;
const unsigned long BLINK_MS       = 400;
const unsigned long WAVE_MS        = 250;        // guide wave: one white LED step
const unsigned long NOTICE_MS      = 4000;       // "Mauvaise place!" message time
const unsigned long ALERT_BEEP_MS  = 400;
const unsigned long TWIN_EVERY_MS  = 2000;       // TWIN heartbeat when nothing changes
const int MAX_CHECKS = 2;                        // plate checks for one car whose plate is unreadable

LiquidCrystal_I2C lcd(0x27, 16, 2);              // 0x3F on some boards
Servo entryGate, exitGate;
ESP32PWM buzzerPwm;                              // buzzer on its own PWM timer (tone() would disturb a servo)
String serialLine = "";

// ---------- State ----------
enum EntryState { IDLE, CHECKING, OPEN, REFUSED };
const char* STATE_NAME[] = {"IDLE", "CHECKING", "OPEN", "REFUSED"};
enum RefuseReason { R_UNKNOWN, R_FULL, R_UNREADABLE };
EntryState entryState = IDLE;
RefuseReason refuseReason = R_UNKNOWN;
unsigned long entryTimer = 0, entryClear = 0;
int  requestId = 0;                              // increases at every check, the laptop answers with it
int  checks = 0;                                 // plate checks for the car at the entry
bool sameCar = false;                            // back to IDLE with the car still there (retry / queue)
bool answerReady = false, answerOk = false;
String answerPlate = "";

bool exitOpen = false; unsigned long exitClear = 0;
bool occupied[3] = {false, false, false};
int  spotCount[3] = {0, 0, 0};
bool reserved[3] = {false, false, false};
unsigned long reservedAt[3];
int  guideSpot = -1; bool resetPending = false; unsigned long resetAt = 0;
int  entryCount = 0, exitCount = 0;
String lcdL1 = "", lcdL2 = "";

bool noticeOn = false; unsigned long noticeAt = 0; String noticeL1 = "", noticeL2 = "";
bool alertBeep = false; unsigned long alertAt = 0;

// what the outputs are doing, for the TWIN line
int  entryAngle = GATE_CLOSED, exitAngle = GATE_CLOSED;
bool buzzerOn = false;
String whiteState = "1111";                      // W2 W3 W4 W5
String lastTwin = ""; unsigned long lastTwinAt = 0;

// ---------- Helpers ----------
void buzzer(bool on) { buzzerOn = on; buzzerPwm.writeScaled(on ? 0.5 : 0.0); }
void setEntryGate(int a) { entryAngle = a; entryGate.write(a); }
void setExitGate(int a)  { exitAngle = a;  exitGate.write(a); }

void lcdShow(const String& a, const String& b) {
  if (a == lcdL1 && b == lcdL2) return;
  lcdL1 = a; lcdL2 = b;
  lcd.clear();
  lcd.setCursor(0, 0); lcd.print(a.substring(0, 16));
  lcd.setCursor(0, 1); lcd.print(b.substring(0, 16));
}

int freeSpots() {
  int n = 0;
  for (int i = 0; i < 3; i++) if (!occupied[i] && !reserved[i]) n++;
  return n;
}

// idle text: a short notice first, then the number of free spots
void lcdIdle(unsigned long now) {
  if (noticeOn && now - noticeAt < NOTICE_MS) { lcdShow(noticeL1, noticeL2); return; }
  noticeOn = false;
  int n = freeSpots();
  if (n == 0) lcdShow("Parking complet", "Revenez bientot");
  else        lcdShow("Approchez-vous", "Places libres: " + String(n));
}

long readCm(int echo) {                          // fires all 3 sensors, listens to one
  digitalWrite(TRIG_ALL, LOW);  delayMicroseconds(2);
  digitalWrite(TRIG_ALL, HIGH); delayMicroseconds(10);
  digitalWrite(TRIG_ALL, LOW);
  long us = pulseIn(echo, HIGH, 25000);
  delay(30);                                     // let all echoes die before the next ping
  return us == 0 ? 999 : us / 58;
}

bool debounce(bool raw, int &count) {
  if (raw) { if (count < 3) count++; } else { if (count > 0) count--; }
  return count >= 2;
}

bool spotRaw(int i) {
  switch (i) {
    case 0:  return readCm(P1_ECHO) < SPOT_CM;
    case 1:  return digitalRead(P2_FC51) == FC51_CAR_LEVEL;
    default: {                                   // hysteresis: occupied above P3_CAR_MV, free only below 75% of it
      int mv = analogReadMilliVolts(P3_SHARP);
      return occupied[2] ? mv > P3_CAR_MV * 3 / 4 : mv > P3_CAR_MV;
    }
  }
}

// ---------- White LEDs + spot RGB ----------
void whiteInitial() {
  for (int i = 0; i < 3; i++) digitalWrite(W_SPOT[i], HIGH);
  digitalWrite(W5_EXIT, HIGH);
  guideSpot = -1; whiteState = "1111";
}
void whiteGuide(int s) {
  for (int i = 0; i < 3; i++) digitalWrite(W_SPOT[i], i == s ? HIGH : LOW);
  digitalWrite(W5_EXIT, LOW);
  guideSpot = s; whiteState = "0000"; whiteState.setCharAt(s, '1');
}
// guide wave: the white LEDs light one after another from W2 toward the chosen spot, whose LED stays on
void whiteWave(unsigned long now) {
  if (guideSpot < 0) return;
  int step = (now / WAVE_MS) % (guideSpot + 1);
  for (int i = 0; i < 3; i++) {
    bool on = i == guideSpot || i == step;
    digitalWrite(W_SPOT[i], on ? HIGH : LOW);
    whiteState.setCharAt(i, on ? '1' : '0');
  }
}

void renderSpots(unsigned long now) {
  bool blinkOn = (now / BLINK_MS) % 2;
  for (int i = 0; i < 3; i++) {
    digitalWrite(SPOT_GREEN[i], occupied[i] ? HIGH : LOW);
    digitalWrite(SPOT_BLUE[i], (!occupied[i] && (!reserved[i] || blinkOn)) ? HIGH : LOW);
  }
}

void updateSpots(unsigned long now) {
  for (int i = 0; i < 3; i++) {
    bool occ = debounce(spotRaw(i), spotCount[i]);
    if (occ != occupied[i]) {
      occupied[i] = occ;
      Serial.printf("Spot P%d %s\n", i + 1, occ ? "occupied" : "free");
      if (occ && reserved[i]) {
        reserved[i] = false;
        if (guideSpot == i) { resetPending = true; resetAt = now + RESET_WAIT_MS; }
      } else if (occ && guideSpot >= 0 && guideSpot != i && reserved[guideSpot]) {
        // the guided car took another free spot: free its reservation at once and tell the driver
        int expected = guideSpot;
        reserved[expected] = false;
        resetPending = true; resetAt = now + RESET_WAIT_MS;
        Serial.printf("WRONG_SPOT P%d expected P%d\n", i + 1, expected + 1);
        noticeOn = true; noticeAt = now;
        noticeL1 = "Mauvaise place!";
        noticeL2 = "P" + String(i + 1) + " au lieu de P" + String(expected + 1);
        if (entryState == IDLE || entryState == OPEN) lcdShow(noticeL1, noticeL2);
        if (entryState != CHECKING) { buzzer(true); alertBeep = true; alertAt = now; }
      }
    }
    if (reserved[i] && now - reservedAt[i] >= RESERVE_MS) { reserved[i] = false; if (guideSpot == i) whiteInitial(); }
  }
}

int pickAvailableSpot() {
  int list[3], n = 0;
  for (int i = 0; i < 3; i++) if (!occupied[i] && !reserved[i]) list[n++] = i;
  return n == 0 ? -1 : list[random(n)];
}

// ---------- Digital twin ----------
void sendTwin(unsigned long now, bool carIn, bool carOut) {
  char occ[4], res[4];
  for (int i = 0; i < 3; i++) { occ[i] = occupied[i] ? '1' : '0'; res[i] = reserved[i] ? '1' : '0'; }
  occ[3] = res[3] = 0;
  String t = String("TWIN ") + STATE_NAME[entryState] + " " + entryAngle + " " + exitAngle + " " +
             (buzzerOn ? 1 : 0) + " " + (carIn ? 1 : 0) + " " + (carOut ? 1 : 0) + " " +
             occ + " " + res + " " + whiteState + " " + lcdL1 + "|" + lcdL2;
  if (t != lastTwin || now - lastTwinAt >= TWIN_EVERY_MS) {
    Serial.println(t);
    lastTwin = t; lastTwinAt = now;
  }
}

// ---------- USB serial link with plate_server.py ----------
// reads "RESULT <id> <ok> <plate>" lines sent by the laptop
void readSerial() {
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch == '\n' || ch == '\r') {
      serialLine.trim();
      // manual test from the Serial Monitor: OPEN_IN / CLOSE_IN / OPEN_OUT / CLOSE_OUT
      if (serialLine == "OPEN_IN")   { setEntryGate(GATE_OPEN);   Serial.println("Entry gate -> OPEN (manual)"); }
      if (serialLine == "CLOSE_IN")  { setEntryGate(GATE_CLOSED); Serial.println("Entry gate -> CLOSED (manual)"); }
      if (serialLine == "OPEN_OUT")  { setExitGate(GATE_OPEN);    Serial.println("Exit gate -> OPEN (manual)"); }
      if (serialLine == "CLOSE_OUT") { setExitGate(GATE_CLOSED);  Serial.println("Exit gate -> CLOSED (manual)"); }
      if (serialLine.startsWith("RESULT ")) {
        int a = serialLine.indexOf(' ', 7), b = serialLine.indexOf(' ', a + 1);
        int id = serialLine.substring(7, a).toInt();
        if (a > 0 && entryState == CHECKING && id == requestId) {
          answerOk = serialLine.substring(a + 1, b > 0 ? b : serialLine.length()).toInt() == 1;
          answerPlate = b > 0 ? serialLine.substring(b + 1) : "";
          answerReady = true;
        }
      }
      serialLine = "";
    } else if (serialLine.length() < 60) {
      serialLine += ch;
    }
  }
}

// ---------- Setup ----------
void setup() {
  Serial.begin(115200);
  pinMode(TRIG_ALL, OUTPUT);
  pinMode(ENTRY_ECHO, INPUT); pinMode(EXIT_ECHO, INPUT); pinMode(P1_ECHO, INPUT);
  pinMode(P2_FC51, INPUT);
  analogSetPinAttenuation(P3_SHARP, ADC_11db);
  for (int i = 0; i < 3; i++) { pinMode(SPOT_BLUE[i], OUTPUT); pinMode(SPOT_GREEN[i], OUTPUT); pinMode(W_SPOT[i], OUTPUT); }
  pinMode(W5_EXIT, OUTPUT);
  whiteInitial(); renderSpots(0);

  ESP32PWM::allocateTimer(0); ESP32PWM::allocateTimer(1); ESP32PWM::allocateTimer(2); ESP32PWM::allocateTimer(3);
  entryGate.setPeriodHertz(50); entryGate.attach(SERVO_ENTRY, 500, 2400);
  exitGate.setPeriodHertz(50);  exitGate.attach(SERVO_EXIT, 500, 2400);
  buzzerPwm.attachPin(BUZZER, 2000, 10); buzzer(false);
  setEntryGate(GATE_CLOSED); delay(300); setExitGate(GATE_CLOSED);

  Wire.begin(LCD_SDA, LCD_SCL);
  lcd.init(); lcd.backlight();
  lcdShow("Smart Parking", "Demarrage...");
  delay(1500);
  randomSeed(esp_random());
  lcdIdle(millis());
  Serial.println("Parking ready");
}

// ---------- Main loop ----------
void loop() {
  readSerial();
  unsigned long now = millis();

  // ===== ENTRY =====
  bool carIn = debounce(readCm(ENTRY_ECHO) < ENTRY_CM, entryCount);
  switch (entryState) {
    case IDLE:
      if (carIn) {
        if (!sameCar) checks = 0;
        sameCar = false;
        checks++;
        requestId++; answerReady = false;
        buzzer(true); alertBeep = false;
        entryTimer = now;
        entryState = CHECKING;
        lcdShow("Lecture plaque", "Patientez...");
        Serial.printf("PLATE_REQ %d\n", requestId);          // plate_server.py reacts to this line
      } else {
        sameCar = false;
        lcdIdle(now);                            // free-spot count follows the spot sensors
      }
      break;

    case CHECKING:
      if (now - entryTimer >= BUZZ_MS) buzzer(false);
      if (!carIn && now - entryTimer > 1000) { buzzer(false); entryState = IDLE; lcdIdle(now); break; }   // car left
      if (answerReady && now - entryTimer >= BUZZ_MS) {
        int spot = pickAvailableSpot();
        if (answerOk && spot >= 0) {
          reserved[spot] = true; reservedAt[spot] = now; resetPending = false;
          whiteGuide(spot);
          setEntryGate(GATE_OPEN);
          Serial.println("Entry gate -> OPEN");
          entryClear = now;
          entryState = OPEN;
          lcdShow("Bienvenue " + answerPlate, "Votre place: P" + String(spot + 1));
          Serial.printf("Plate %s accepted -> P%d\n", answerPlate.c_str(), spot + 1);
        } else {
          entryState = REFUSED; entryClear = now;
          if (answerOk) { refuseReason = R_FULL;    lcdShow("Parking complet", "Attente place..."); }
          else          { refuseReason = R_UNKNOWN; lcdShow("Plaque inconnue", "Veuillez partir"); }
          Serial.printf("Plate %s refused\n", answerPlate.c_str());
        }
      } else if (!answerReady && now - entryTimer >= PLATE_WAIT_MS) {     // laptop did not answer
        buzzer(false);
        entryState = REFUSED; entryClear = now; refuseReason = R_UNREADABLE;
        lcdShow("Plaque illisible", "Veuillez partir");
      }
      break;

    case OPEN:                                    // close 6 s after the car has passed, then LCD reset
      if (carIn) entryClear = now;
      else if (now - entryClear >= CLEAR_MS) {
        setEntryGate(GATE_CLOSED);
        Serial.println("Entry gate -> CLOSED (car passed)");
        entryState = IDLE;
        lcdIdle(now);
      }
      break;

    case REFUSED:
      if (!carIn) { entryState = IDLE; lcdIdle(now); break; }                 // the car left
      if (refuseReason == R_FULL && pickAvailableSpot() >= 0) {               // queue: a spot just freed up
        sameCar = true; entryState = IDLE;
      } else if (refuseReason == R_UNREADABLE && checks < MAX_CHECKS && now - entryClear >= REFUSED_SHOW_MS) {
        sameCar = true; entryState = IDLE;                                    // one more try
      }
      break;                                      // unknown plate: stays refused until the car leaves
  }

  // ===== EXIT =====
  bool carOut = debounce(readCm(EXIT_ECHO) < EXIT_CM, exitCount);
  if (!exitOpen && carOut) { setExitGate(GATE_OPEN); exitOpen = true; exitClear = now; }
  if (exitOpen) {
    if (carOut) exitClear = now;
    else if (now - exitClear >= CLEAR_MS) { setExitGate(GATE_CLOSED); exitOpen = false; }
  }

  // ===== SPOTS + LEDs =====
  updateSpots(now);
  renderSpots(now);
  whiteWave(now);
  if (resetPending && (long)(now - resetAt) >= 0) { whiteInitial(); resetPending = false; }
  if (alertBeep && now - alertAt >= ALERT_BEEP_MS) { alertBeep = false; if (entryState != CHECKING) buzzer(false); }

  sendTwin(now, carIn, carOut);
}
