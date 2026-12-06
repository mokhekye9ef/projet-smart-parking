/*  Smart Parking IoT - ESP32 firmware
    Board:     "ESP32 Dev Module" (Espressif esp32 core 3.x)
    Libraries: ESP32Servo, LiquidCrystal_I2C, ArduinoJson (v7)          */
#include <WiFi.h>
#include <WebServer.h>
#include <ESP32Servo.h>
#include <LiquidCrystal_I2C.h>
#include <ArduinoJson.h>

// ---------- Wi-Fi (same network as the laptop) ----------
const char* WIFI_SSID = "YOUR_WIFI";
const char* WIFI_PASS = "YOUR_PASSWORD";

// ---------- Pins ----------
const int IR_PIN[6] = {36, 39, 32, 33, 25, 26};   // P1..P6
const int TRIG_IN = 13, ECHO_IN = 34;
const int TRIG_OUT = 14, ECHO_OUT = 35;
const int BUZZER = 27;
const int SR_DATA = 23, SR_CLK = 4, SR_LATCH = 16, SR_OE = 17;
const int SERVO_IN_PIN = 18, SERVO_OUT_PIN = 19;

// ---------- Tuning ----------
const int CAR_CM = 8;                          // closer than this = car present
const int GATE_CLOSED = 0, GATE_OPEN = 90;     // servo angles
const unsigned long GATE_CLEAR_MS = 2000;      // close 2 s after the car passed
const unsigned long GUIDE_TIMEOUT_MS = 60000;  // give up guiding after 60 s
const unsigned long EXIT_PATH_MS = 30000;
const int PATH_LEN[6] = {3, 5, 7, 3, 5, 7};    // white LEDs to reach P1..P6

LiquidCrystal_I2C lcd(0x27, 16, 2);            // try 0x3F if the screen stays blank
Servo gateIn, gateOut;
WebServer server(80);

// ---------- State ----------
enum SpotState { EMPTY, RESERVED, CORRECT, WRONG };
const char* SPOT_NAME[] = {"empty", "reserved", "correct", "wrong"};
SpotState spotState[6];
bool spotOcc[6];
int spotCnt[6];
String spotPlate[6];

enum EntryState { E_IDLE, E_WAIT_PLATE, E_OPEN, E_DENIED };
const char* ENTRY_NAME[] = {"idle", "wait_plate", "open", "denied"};
EntryState entryState = E_IDLE;
int entryCnt = 0, exitCnt = 0;
bool carAtEntry = false, carAtExit = false;
unsigned long entryClearT = 0;

int guideSpot = -1;      unsigned long guideT = 0;     // spot the current car must reach
bool exitPath = false;   unsigned long exitPathT = 0;
bool exitOpen = false;   unsigned long exitClearT = 0;

uint8_t sr[4];           // sr[0] = U1 ... sr[3] = U4 (white LEDs)

// ---------- Helpers ----------
void lcdShow(String a, String b) {
  lcd.clear();
  lcd.setCursor(0, 0); lcd.print(a.substring(0, 16));
  lcd.setCursor(0, 1); lcd.print(b.substring(0, 16));
}
void lcdIdle() { lcdShow("Smart Parking", "Welcome!"); }

void beep(int times, int ms) {
  for (int i = 0; i < times; i++) {
    digitalWrite(BUZZER, HIGH); delay(ms);
    digitalWrite(BUZZER, LOW);  delay(ms);
  }
}

long distanceCm(int trig, int echo) {
  digitalWrite(trig, LOW);  delayMicroseconds(2);
  digitalWrite(trig, HIGH); delayMicroseconds(10);
  digitalWrite(trig, LOW);
  long us = pulseIn(echo, HIGH, 25000);        // 25 ms timeout = nothing in range
  return us == 0 ? 999 : us / 58;
}

// Debounce: a reading must repeat before the state changes
bool debounce(bool raw, int &cnt) {
  cnt = raw ? min(cnt + 1, 3) : max(cnt - 1, 0);
  return cnt >= 2;
}

// ---------- LEDs through the 4 x 74HCT595 ----------
void setRGB(int i, bool r, bool g, bool b) {
  int chip = i / 2, base = (i % 2) * 3;        // P1,P2 -> U1 ; P3,P4 -> U2 ; P5,P6 -> U3
  sr[chip] &= ~(0b111 << base);
  sr[chip] |= (r << base) | (g << (base + 1)) | (b << (base + 2));
}

void pushLEDs() {
  digitalWrite(SR_LATCH, LOW);
  for (int c = 3; c >= 0; c--) shiftOut(SR_DATA, SR_CLK, MSBFIRST, sr[c]);  // U4 first
  digitalWrite(SR_LATCH, HIGH);
}

uint8_t chase(int len, int periodMs) {         // lights LEDs 1..len one by one, holds, repeats
  int step = (millis() / periodMs) % (len + 3);
  int lit = min(step + 1, len);
  return (uint8_t)((1 << lit) - 1);
}

void renderLEDs() {
  bool blink = (millis() / 300) % 2;
  for (int i = 0; i < 6; i++) {
    switch (spotState[i]) {
      case EMPTY:    setRGB(i, 0, 0, 1); break;      // blue
      case RESERVED: setRGB(i, 0, 1, 1); break;      // cyan = waiting for its car
      case CORRECT:  setRGB(i, 0, 1, 0); break;      // green
      case WRONG:    setRGB(i, blink, 0, 0); break;  // blinking red
    }
  }
  if (guideSpot >= 0)  sr[3] = chase(PATH_LEN[guideSpot], 150);
  else if (exitPath)   sr[3] = chase(8, 120);
  else                 sr[3] = 0;
  pushLEDs();
}

// ---------- Parking logic ----------
void updateSpot(int i, bool occ) {
  if (occ == spotOcc[i]) return;
  spotOcc[i] = occ;
  if (occ) {                                           // a car just parked
    if (spotState[i] == RESERVED) {
      spotState[i] = CORRECT;
      if (i == guideSpot) guideSpot = -1;
      lcdShow("Parked at P" + String(i + 1), "Thank you!");
    } else {
      spotState[i] = WRONG;
      String hint = "Move your car";
      if (guideSpot >= 0) hint = "Go to P" + String(guideSpot + 1);
      lcdShow("Wrong spot P" + String(i + 1), hint);
      beep(3, 120);
    }
  } else {                                             // a car just left
    bool wasParked = spotState[i] == CORRECT;
    bool wasWrong  = spotState[i] == WRONG;
    spotState[i] = EMPTY;
    spotPlate[i] = "";
    if (wasParked || (wasWrong && guideSpot < 0)) { exitPath = true; exitPathT = millis(); }
  }
}

void updateEntry(unsigned long now) {
  switch (entryState) {
    case E_IDLE:
      if (carAtEntry) { entryState = E_WAIT_PLATE; lcdShow("Welcome!", "Scanning plate.."); }
      break;
    case E_WAIT_PLATE:                                 // the laptop answers with /assign or /deny
      if (!carAtEntry) { entryState = E_IDLE; lcdIdle(); }
      break;
    case E_OPEN:                                       // close once the car has passed
      if (carAtEntry) entryClearT = now;
      else if (now - entryClearT > GATE_CLEAR_MS) { gateIn.write(GATE_CLOSED); entryState = E_IDLE; }
      break;
    case E_DENIED:
      if (!carAtEntry) { entryState = E_IDLE; lcdIdle(); }
      break;
  }
}

void updateExit(unsigned long now) {
  if (!exitOpen && carAtExit) { gateOut.write(GATE_OPEN); exitOpen = true; exitClearT = now; }
  if (exitOpen) {
    if (carAtExit) exitClearT = now;
    else if (now - exitClearT > GATE_CLEAR_MS) { gateOut.write(GATE_CLOSED); exitOpen = false; exitPath = false; }
  }
}

// ---------- HTTP handlers ----------
void handleStatus() {
  JsonDocument doc;
  doc["entry"] = ENTRY_NAME[entryState];
  doc["carAtEntry"] = carAtEntry;
  doc["carAtExit"] = carAtExit;
  doc["guideSpot"] = guideSpot + 1;                    // 0 = none
  JsonArray spots = doc["spots"].to<JsonArray>();
  for (int i = 0; i < 6; i++) {
    JsonObject s = spots.add<JsonObject>();
    s["id"] = i + 1;
    s["state"] = SPOT_NAME[spotState[i]];
    s["occupied"] = spotOcc[i];
    s["plate"] = spotPlate[i];
  }
  String out;
  serializeJson(doc, out);
  server.send(200, "application/json", out);
}

void handleAssign() {
  int s = server.arg("spot").toInt() - 1;
  String plate = server.arg("plate"), name = server.arg("name");
  if (entryState != E_WAIT_PLATE) { server.send(409, "text/plain", "no car waiting"); return; }
  if (s < 0 || s > 5 || spotState[s] != EMPTY || spotOcc[s]) { server.send(400, "text/plain", "bad spot"); return; }
  spotState[s] = RESERVED;
  spotPlate[s] = plate;
  guideSpot = s; guideT = millis(); exitPath = false;
  lcdShow("Hello " + (name.length() ? name : plate), "Go to spot P" + String(s + 1));
  beep(1, 80);
  gateIn.write(GATE_OPEN);
  entryState = E_OPEN; entryClearT = millis();
  server.send(200, "text/plain", "ok");
}

void handleDeny() {
  String plate = server.arg("plate"), reason = server.arg("reason");
  if (entryState != E_WAIT_PLATE) { server.send(409, "text/plain", "no car waiting"); return; }
  lcdShow("Plate " + plate, reason == "full" ? "Parking full" : "Access denied");
  beep(2, 250);
  entryState = E_DENIED;
  server.send(200, "text/plain", "ok");
}

void handleReset() {
  for (int i = 0; i < 6; i++) { spotState[i] = EMPTY; spotOcc[i] = false; spotCnt[i] = 0; spotPlate[i] = ""; }
  guideSpot = -1; exitPath = false; exitOpen = false;
  entryState = E_IDLE;
  gateIn.write(GATE_CLOSED); gateOut.write(GATE_CLOSED);
  lcdIdle();
  server.send(200, "text/plain", "reset");
}

// ---------- Setup & loop ----------
void setup() {
  Serial.begin(115200);
  for (int i = 0; i < 6; i++) { pinMode(IR_PIN[i], INPUT); spotState[i] = EMPTY; spotOcc[i] = false; spotCnt[i] = 0; }
  pinMode(TRIG_IN, OUTPUT);  pinMode(ECHO_IN, INPUT);
  pinMode(TRIG_OUT, OUTPUT); pinMode(ECHO_OUT, INPUT);
  pinMode(BUZZER, OUTPUT);
  pinMode(SR_DATA, OUTPUT); pinMode(SR_CLK, OUTPUT); pinMode(SR_LATCH, OUTPUT);
  pinMode(SR_OE, OUTPUT); digitalWrite(SR_OE, LOW);   // LOW = 595 outputs enabled
  memset(sr, 0, sizeof sr); pushLEDs();

  gateIn.setPeriodHertz(50);  gateIn.attach(SERVO_IN_PIN, 500, 2400);
  gateOut.setPeriodHertz(50); gateOut.attach(SERVO_OUT_PIN, 500, 2400);
  gateIn.write(GATE_CLOSED); delay(400); gateOut.write(GATE_CLOSED);  // one servo at a time

  lcd.init(); lcd.backlight();
  lcdShow("Connecting WiFi", WIFI_SSID);
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_PASS);
  while (WiFi.status() != WL_CONNECTED) { delay(300); Serial.print("."); }
  Serial.printf("\nESP32 IP: %s\n", WiFi.localIP().toString().c_str());
  lcdShow("IP address:", WiFi.localIP().toString());
  delay(4000);
  lcdIdle();

  server.on("/status", handleStatus);
  server.on("/assign", handleAssign);
  server.on("/deny", handleDeny);
  server.on("/reset", handleReset);
  server.begin();
}

unsigned long lastSense = 0;
bool senseEntry = true;

void loop() {
  server.handleClient();
  unsigned long now = millis();

  if (now - lastSense >= 60) {                         // ~16 readings per second
    lastSense = now;
    // the two ultrasonic sensors take turns so their pings don't interfere
    if (senseEntry) carAtEntry = debounce(distanceCm(TRIG_IN, ECHO_IN) < CAR_CM, entryCnt);
    else            carAtExit  = debounce(distanceCm(TRIG_OUT, ECHO_OUT) < CAR_CM, exitCnt);
    senseEntry = !senseEntry;

    for (int i = 0; i < 6; i++) updateSpot(i, debounce(digitalRead(IR_PIN[i]) == LOW, spotCnt[i]));
    updateEntry(now);
    updateExit(now);

    if (guideSpot >= 0 && now - guideT > GUIDE_TIMEOUT_MS) {   // car never reached its spot
      if (spotState[guideSpot] == RESERVED) { spotState[guideSpot] = EMPTY; spotPlate[guideSpot] = ""; }
      guideSpot = -1;
    }
    if (exitPath && now - exitPathT > EXIT_PATH_MS) exitPath = false;
  }
  renderLEDs();
}
