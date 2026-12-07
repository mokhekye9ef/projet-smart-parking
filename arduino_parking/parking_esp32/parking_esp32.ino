// Libraries: I2C bus for the LCD, LCD 1602 driver, servo and PWM driver for the ESP32.
#include <Wire.h>
#include <LiquidCrystal_I2C.h>
#include <ESP32Servo.h>

// Entry, exit and P1 sensors (HC-SR04): one shared TRIG pin starts a ping on all three; each ECHO comes back on its own pin through a 1k/2k divider (5 V -> 3.3 V).
const int TRIG_ALL   = 13;
const int ENTRY_ECHO = 34, EXIT_ECHO = 35, P1_ECHO = 39;
// P2 sensor (FC-51 infrared): digital output, LOW when a car is in front of it.
const int P2_FC51    = 32;
// P3 sensor (Sharp GP2Y0A21 infrared): analog voltage, higher when a car is closer.
const int P3_SHARP   = 33;
// Buzzer: PWM pin.
const int BUZZER     = 25;
// Entry gate and exit gate (SG90 servos): one PWM pin each.
const int SERVO_ENTRY = 18, SERVO_EXIT = 19;
// Spot lights P1, P2, P3 (RGB LEDs): only the blue and green legs are wired.
const int SPOT_BLUE[3]  = {4, 17, 14};
const int SPOT_GREEN[3] = {16, 5, 26};
// Path lights W2, W3, W4: white LEDs in front of P1, P2, P3. Entry light W1 sits on the 5 V rail, always on, no pin.
const int W_SPOT[3]     = {23, 15, 2};
// Exit light W5: white LED at the exit.
const int W5_EXIT       = 27;
// LCD screen: I2C header of the expansion board.
const int LCD_SDA = 21, LCD_SCL = 22;

// Entry gate sensor and exit gate sensor: a car is detected under these distances (cm).
const int ENTRY_CM = 15;
const int EXIT_CM  = 6;
// P1 sensor: a car is detected under 8 cm.
const int SPOT_CM = 8;
// P3 sensor: a car is detected above 1800 mV.
const int P3_CAR_MV = 1800;
// P2 sensor: output level that means a car.
const int FC51_CAR_LEVEL = LOW;
// Entry gate and exit gate: servo angle closed / open.
const int GATE_CLOSED = 0, GATE_OPEN = 90;
// Timings: buzzer 3 s, laptop answer within 8 s, unreadable plate read again after 6 s, gates close 6 s after the car, reservation 30 s, path lights reset 3 s after parking, spot light blink 400 ms, path light wave step 250 ms, wrong-spot message 4 s, alert beep 400 ms, digital twin line at least every 2 s, at most 2 plate reads per car.
const unsigned long BUZZ_MS        = 3000;
const unsigned long PLATE_WAIT_MS  = 8000;
const unsigned long REFUSED_SHOW_MS = 6000;
const unsigned long CLEAR_MS       = 6000;
const unsigned long RESERVE_MS     = 30000;
const unsigned long RESET_WAIT_MS  = 3000;
const unsigned long BLINK_MS       = 400;
const unsigned long WAVE_MS        = 250;
const unsigned long NOTICE_MS      = 4000;
const unsigned long ALERT_BEEP_MS  = 400;
const unsigned long TWIN_EVERY_MS  = 2000;
const int MAX_CHECKS = 2;

// LCD screen: 16 x 2 characters at I2C address 0x27.
LiquidCrystal_I2C lcd(0x27, 16, 2);
// Entry gate and exit gate: servo objects.
Servo entryGate, exitGate;
// Buzzer: on its own PWM timer, so it does not disturb the servos.
ESP32PWM buzzerPwm;
// Laptop link (USB serial): the line being received.
String serialLine = "";

// Entry gate logic: IDLE waits for a car, CHECKING reads the plate, OPEN lets the car in, REFUSED keeps the gate closed.
enum EntryState { IDLE, CHECKING, OPEN, REFUSED };
const char* STATE_NAME[] = {"IDLE", "CHECKING", "OPEN", "REFUSED"};
enum RefuseReason { R_UNKNOWN, R_FULL, R_UNREADABLE };
EntryState entryState = IDLE;
RefuseReason refuseReason = R_UNKNOWN;
unsigned long entryTimer = 0, entryClear = 0;
int  requestId = 0;
int  checks = 0;
bool sameCar = false;
bool answerReady = false, answerOk = false;
String answerPlate = "";

// Exit gate: open or closed, and when the car was last seen.
bool exitOpen = false; unsigned long exitClear = 0;
// Spot sensors P1, P2, P3: occupied, debounce counters, reservations.
bool occupied[3] = {false, false, false};
int  spotCount[3] = {0, 0, 0};
bool reserved[3] = {false, false, false};
unsigned long reservedAt[3];
// Path lights: spot being guided to, and the reset after the car has parked.
int  guideSpot = -1; bool resetPending = false; unsigned long resetAt = 0;
// Entry gate sensor and exit gate sensor: debounce counters.
int  entryCount = 0, exitCount = 0;
// LCD screen: the two lines shown now.
String lcdL1 = "", lcdL2 = "";

// LCD screen: wrong-spot message and its short beep.
bool noticeOn = false; unsigned long noticeAt = 0; String noticeL1 = "", noticeL2 = "";
bool alertBeep = false; unsigned long alertAt = 0;

// Digital twin: what the gates, buzzer and path lights are doing.
int  entryAngle = GATE_CLOSED, exitAngle = GATE_CLOSED;
bool buzzerOn = false;
String whiteState = "1111";
String lastTwin = ""; unsigned long lastTwinAt = 0;

// Buzzer: on = half-duty PWM, off = 0.
void buzzer(bool on) { buzzerOn = on; buzzerPwm.writeScaled(on ? 0.5 : 0.0); }
// Entry gate and exit gate: move the servo and remember the angle.
void setEntryGate(int a) { entryAngle = a; entryGate.write(a); }
void setExitGate(int a)  { exitAngle = a;  exitGate.write(a); }

// LCD screen: rewrites both lines only when the text changes.
void lcdShow(const String& a, const String& b) {
  if (a == lcdL1 && b == lcdL2) return;
  lcdL1 = a; lcdL2 = b;
  lcd.clear();
  lcd.setCursor(0, 0); lcd.print(a.substring(0, 16));
  lcd.setCursor(0, 1); lcd.print(b.substring(0, 16));
}

// Free spots: spots neither occupied nor reserved.
int freeSpots() {
  int n = 0;
  for (int i = 0; i < 3; i++) if (!occupied[i] && !reserved[i]) n++;
  return n;
}

// LCD screen at rest: wrong-spot message for 4 s, then the number of free spots, or "Parking complet".
void lcdIdle(unsigned long now) {
  if (noticeOn && now - noticeAt < NOTICE_MS) { lcdShow(noticeL1, noticeL2); return; }
  noticeOn = false;
  int n = freeSpots();
  if (n == 0) lcdShow("Parking complet", "Revenez bientot");
  else        lcdShow("Approchez-vous", "Places libres: " + String(n));
}

// Ultrasonic sensors: one ping on the shared TRIG, echo time read on one ECHO pin, converted to cm (999 if no echo), then 30 ms so the echoes die out.
long readCm(int echo) {
  digitalWrite(TRIG_ALL, LOW);  delayMicroseconds(2);
  digitalWrite(TRIG_ALL, HIGH); delayMicroseconds(10);
  digitalWrite(TRIG_ALL, LOW);
  long us = pulseIn(echo, HIGH, 25000);
  delay(30);
  return us == 0 ? 999 : us / 58;
}

// Anti-bounce for every sensor: active after 2 of the last 3 readings.
bool debounce(bool raw, int &count) {
  if (raw) { if (count < 3) count++; } else { if (count > 0) count--; }
  return count >= 2;
}

// Spot sensors: P1 ultrasonic under 8 cm, P2 FC-51 output LOW, P3 Sharp above 1800 mV (free again only below 75 % of it).
bool spotRaw(int i) {
  switch (i) {
    case 0:  return readCm(P1_ECHO) < SPOT_CM;
    case 1:  return digitalRead(P2_FC51) == FC51_CAR_LEVEL;
    default: {
      int mv = analogReadMilliVolts(P3_SHARP);
      return occupied[2] ? mv > P3_CAR_MV * 3 / 4 : mv > P3_CAR_MV;
    }
  }
}

// Path lights W2-W4 and exit light W5: all on when no car is being guided.
void whiteInitial() {
  for (int i = 0; i < 3; i++) digitalWrite(W_SPOT[i], HIGH);
  digitalWrite(W5_EXIT, HIGH);
  guideSpot = -1; whiteState = "1111";
}
// Path lights while guiding: only the chosen spot's light on, exit light off.
void whiteGuide(int s) {
  for (int i = 0; i < 3; i++) digitalWrite(W_SPOT[i], i == s ? HIGH : LOW);
  digitalWrite(W5_EXIT, LOW);
  guideSpot = s; whiteState = "0000"; whiteState.setCharAt(s, '1');
}
// Path light wave: the lights come on one after another from W2 toward the chosen spot, one step every 250 ms; the chosen spot's light stays on.
void whiteWave(unsigned long now) {
  if (guideSpot < 0) return;
  int step = (now / WAVE_MS) % (guideSpot + 1);
  for (int i = 0; i < 3; i++) {
    bool on = i == guideSpot || i == step;
    digitalWrite(W_SPOT[i], on ? HIGH : LOW);
    whiteState.setCharAt(i, on ? '1' : '0');
  }
}

// Spot lights P1, P2, P3 (RGB): green when occupied, blue when free, blue flashing when reserved.
void renderSpots(unsigned long now) {
  bool blinkOn = (now / BLINK_MS) % 2;
  for (int i = 0; i < 3; i++) {
    digitalWrite(SPOT_GREEN[i], occupied[i] ? HIGH : LOW);
    digitalWrite(SPOT_BLUE[i], (!occupied[i] && (!reserved[i] || blinkOn)) ? HIGH : LOW);
  }
}

// Spot sensors P1, P2, P3: a car in its reserved spot ends the reservation; a guided car in another free spot shows "Mauvaise place!" and beeps once; a reservation that is not used ends after 30 s.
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

// Spot choice: a random spot among the free, non-reserved ones (-1 if none).
int pickAvailableSpot() {
  int list[3], n = 0;
  for (int i = 0; i < 3; i++) if (!occupied[i] && !reserved[i]) list[n++] = i;
  return n == 0 ? -1 : list[random(n)];
}

// Digital twin: one TWIN line with the whole state, sent when something changes and at least every 2 s.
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

// Laptop link (USB serial): "RESULT <id> <ok> <plate>" is taken only for the current request; OPEN_IN, CLOSE_IN, OPEN_OUT, CLOSE_OUT move the gates by hand for tests.
void readSerial() {
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch == '\n' || ch == '\r') {
      serialLine.trim();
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

// Startup: pins, lights, gates, buzzer and LCD.
void setup() {
  Serial.begin(115200);
  // Sensors: TRIG as output, the three ECHO pins and the FC-51 as inputs.
  pinMode(TRIG_ALL, OUTPUT);
  pinMode(ENTRY_ECHO, INPUT); pinMode(EXIT_ECHO, INPUT); pinMode(P1_ECHO, INPUT);
  pinMode(P2_FC51, INPUT);
  // P3 sensor: full 0-3.3 V range on the analog input.
  analogSetPinAttenuation(P3_SHARP, ADC_11db);
  // Spot lights and path lights: outputs, path lights all on, spot lights blue.
  for (int i = 0; i < 3; i++) { pinMode(SPOT_BLUE[i], OUTPUT); pinMode(SPOT_GREEN[i], OUTPUT); pinMode(W_SPOT[i], OUTPUT); }
  pinMode(W5_EXIT, OUTPUT);
  whiteInitial(); renderSpots(0);

  // Entry gate and exit gate: servos at 50 Hz.
  ESP32PWM::allocateTimer(0); ESP32PWM::allocateTimer(1); ESP32PWM::allocateTimer(2); ESP32PWM::allocateTimer(3);
  entryGate.setPeriodHertz(50); entryGate.attach(SERVO_ENTRY, 500, 2400);
  exitGate.setPeriodHertz(50);  exitGate.attach(SERVO_EXIT, 500, 2400);
  // Buzzer: 2 kHz tone, off.
  buzzerPwm.attachPin(BUZZER, 2000, 10); buzzer(false);
  // Entry gate and exit gate: closed at startup.
  setEntryGate(GATE_CLOSED); delay(300); setExitGate(GATE_CLOSED);

  // LCD screen: "Smart Parking / Demarrage...", then the idle text.
  Wire.begin(LCD_SDA, LCD_SCL);
  lcd.init(); lcd.backlight();
  lcdShow("Smart Parking", "Demarrage...");
  delay(1500);
  randomSeed(esp_random());
  lcdIdle(millis());
  // Laptop link: tells plate_server.py that the board has (re)started.
  Serial.println("Parking ready");
}

// Main loop: laptop link, entry gate, exit gate, spots and lights, digital twin.
void loop() {
  readSerial();
  unsigned long now = millis();

  // Entry gate sensor: a car under 15 cm (debounced).
  bool carIn = debounce(readCm(ENTRY_ECHO) < ENTRY_CM, entryCount);
  switch (entryState) {
    // Entry gate, waiting: a car arrives -> buzzer on, LCD "Lecture plaque", PLATE_REQ sent to the laptop. No car -> LCD shows the free spots.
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
        Serial.printf("PLATE_REQ %d\n", requestId);
      } else {
        sameCar = false;
        lcdIdle(now);
      }
      break;

    // Entry gate, reading the plate: the buzzer stops after 3 s; if the car leaves, back to waiting. After the beep: registered plate and free spot -> gate opens, path light wave to the spot, LCD "Bienvenue / Votre place"; unknown plate -> the car is asked to leave ("Plaque inconnue / Veuillez partir"); registered plate but parking full -> the car waits; no answer in 8 s -> "Plaque illisible".
    case CHECKING:
      if (now - entryTimer >= BUZZ_MS) buzzer(false);
      if (!carIn && now - entryTimer > 1000) { buzzer(false); entryState = IDLE; lcdIdle(now); break; }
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
      } else if (!answerReady && now - entryTimer >= PLATE_WAIT_MS) {
        buzzer(false);
        entryState = REFUSED; entryClear = now; refuseReason = R_UNREADABLE;
        lcdShow("Plaque illisible", "Veuillez partir");
      }
      break;

    // Entry gate, open: closes 6 s after the car has passed.
    case OPEN:
      if (carIn) entryClear = now;
      else if (now - entryClear >= CLEAR_MS) {
        setEntryGate(GATE_CLOSED);
        Serial.println("Entry gate -> CLOSED (car passed)");
        entryState = IDLE;
        lcdIdle(now);
      }
      break;

    // Entry gate, refused: back to waiting when the car leaves. A car waiting for a spot is checked again as soon as one frees up; an unreadable plate is read once more after 6 s; an unknown plate stays refused until the car leaves.
    case REFUSED:
      if (!carIn) { entryState = IDLE; lcdIdle(now); break; }
      if (refuseReason == R_FULL && pickAvailableSpot() >= 0) {
        sameCar = true; entryState = IDLE;
      } else if (refuseReason == R_UNREADABLE && checks < MAX_CHECKS && now - entryClear >= REFUSED_SHOW_MS) {
        sameCar = true; entryState = IDLE;
      }
      break;
  }

  // Exit gate sensor and exit gate: opens when a car is under 6 cm, closes 6 s after it has passed.
  bool carOut = debounce(readCm(EXIT_ECHO) < EXIT_CM, exitCount);
  if (!exitOpen && carOut) { setExitGate(GATE_OPEN); exitOpen = true; exitClear = now; }
  if (exitOpen) {
    if (carOut) exitClear = now;
    else if (now - exitClear >= CLEAR_MS) { setExitGate(GATE_CLOSED); exitOpen = false; }
  }

  // Spot sensors, spot lights and path lights: occupancy, colours, wave, reset 3 s after the guided car parked.
  updateSpots(now);
  renderSpots(now);
  whiteWave(now);
  if (resetPending && (long)(now - resetAt) >= 0) { whiteInitial(); resetPending = false; }
  // Buzzer: ends the wrong-spot beep after 400 ms.
  if (alertBeep && now - alertAt >= ALERT_BEEP_MS) { alertBeep = false; if (entryState != CHECKING) buzzer(false); }

  // Digital twin: send the state.
  sendTwin(now, carIn, carOut);
}
