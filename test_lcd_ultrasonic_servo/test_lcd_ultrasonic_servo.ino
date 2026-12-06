// Smart Parking - test: LCD + HC-SR04 + servo  (with LCD sync fix)
// Libraries: LiquidCrystal_I2C, ESP32Servo
#include <Wire.h>
#include <LiquidCrystal_I2C.h>
#include <ESP32Servo.h>

// ---------- Pins ----------
const int TRIG = 13;
const int ECHO = 34;          // through the 1k / 2k divider
const int SERVO_PIN = 18;

// ---------- Settings ----------
const int CAR_CM = 10;        // closer than this = car
const int GATE_CLOSED = 0;
const int GATE_OPEN = 90;

LiquidCrystal_I2C lcd(0x27, 16, 2);   // use 0x3F if your scan showed 0x3F
Servo gate;

bool isOpen = false;
unsigned long lastSeen = 0;
String shown[2] = {"", ""};           // what is on the LCD now

long readDistanceCm() {
  digitalWrite(TRIG, LOW);  delayMicroseconds(2);
  digitalWrite(TRIG, HIGH); delayMicroseconds(10);
  digitalWrite(TRIG, LOW);
  long us = pulseIn(ECHO, HIGH, 25000);
  if (us == 0) return 999;
  return us / 58;
}

// Start (or restart) the LCD cleanly
void lcdStart() {
  lcd.init();
  delay(50);
  lcd.init();                         // second init re-syncs a garbled LCD
  lcd.backlight();
  lcd.clear();
  shown[0] = ""; shown[1] = "";
}

// Print a full 16-character line, only when it changed (less I2C traffic)
void lcdLine(int row, String text) {
  while (text.length() < 16) text += " ";
  text = text.substring(0, 16);
  if (text == shown[row]) return;
  lcd.setCursor(0, row);
  lcd.print(text);
  shown[row] = text;
}

// Move the gate, then re-sync the LCD in case the servo disturbed the power
void moveGate(int angle) {
  gate.write(angle);
  delay(400);                         // let the servo finish moving
  String a = shown[0], b = shown[1];
  lcdStart();
  lcdLine(0, a);
  lcdLine(1, b);
}

void setup() {
  Serial.begin(115200);
  pinMode(TRIG, OUTPUT);
  pinMode(ECHO, INPUT);

  Wire.begin(21, 22);
  Wire.setClock(50000);               // slower I2C = more tolerant of noise
  delay(500);                         // give the LCD time to power up
  lcdStart();
  lcdLine(0, "Smart Parking");
  lcdLine(1, "Starting...");

  gate.setPeriodHertz(50);
  gate.attach(SERVO_PIN, 500, 2400);
  moveGate(GATE_CLOSED);
  delay(1000);
  lcdLine(0, "WELCOME!");
}

void loop() {
  long d = readDistanceCm();
  Serial.printf("Distance: %ld cm\n", d);

  if (d < CAR_CM) {
    lastSeen = millis();
    if (!isOpen) {
      isOpen = true;
      lcdLine(0, "CAR DETECTED");
      lcdLine(1, "GATE OPEN");
      moveGate(GATE_OPEN);
      Serial.println(">>> Gate OPEN");
    }
  } else if (isOpen && millis() - lastSeen > 2000) {
    isOpen = false;
    lcdLine(0, "WELCOME!");
    moveGate(GATE_CLOSED);
    Serial.println(">>> Gate CLOSED");
  }

  if (!isOpen) {
    if (d == 999) lcdLine(1, "Dist: --- cm");
    else          lcdLine(1, "Dist: " + String(d) + " cm");
  }
  delay(150);
}
