// TEST STEP 4 - Servos, buzzer and entry LCD (ESP32)
// Libraries: ESP32Servo, LiquidCrystal_I2C
// Expected, in a loop: LCD "Approchez-vous / jusqu'a sonnerie" · 1 beep -> entry barrier opens + LCD "Barriere entree"
//                      -> closes · 2 beeps -> exit barrier opens + LCD "Barriere sortie" -> closes.
// The buzzer uses ESP32PWM on its own timer (tone() can stop a servo on the ESP32).

#include <ESP32Servo.h>
#include <Wire.h>
#include <LiquidCrystal_I2C.h>

const int SERVO_ENTRY = 18, SERVO_EXIT = 19, BUZZER = 25;
const int LCD_SDA = 21, LCD_SCL = 22;
const int GATE_CLOSED = 0, GATE_OPEN = 90;

Servo entryGate, exitGate;
ESP32PWM buzzerPwm;
LiquidCrystal_I2C lcd(0x27, 16, 2);            // try 0x3F if the screen stays blank

void beep(int n) { for (int i = 0; i < n; i++) { buzzerPwm.writeScaled(0.5); delay(150); buzzerPwm.writeScaled(0); delay(150); } }
void show(const char* a, const char* b) { lcd.clear(); lcd.setCursor(0, 0); lcd.print(a); lcd.setCursor(0, 1); lcd.print(b); }

void setup() {
  Serial.begin(115200);
  ESP32PWM::allocateTimer(0); ESP32PWM::allocateTimer(1); ESP32PWM::allocateTimer(2); ESP32PWM::allocateTimer(3);
  entryGate.setPeriodHertz(50); entryGate.attach(SERVO_ENTRY, 500, 2400);
  exitGate.setPeriodHertz(50);  exitGate.attach(SERVO_EXIT, 500, 2400);
  buzzerPwm.attachPin(BUZZER, 2000, 10); buzzerPwm.writeScaled(0);
  entryGate.write(GATE_CLOSED); delay(300); exitGate.write(GATE_CLOSED);
  Wire.begin(LCD_SDA, LCD_SCL); lcd.init(); lcd.backlight();
  Serial.println("\nTEST 4 - servos, buzzer, LCD");
}

void loop() {
  show("Approchez-vous", "jusqu'a sonnerie"); delay(1500);
  Serial.println("1 beep - ENTRY barrier");
  beep(1); show("Barriere entree", "OUVERTE");
  entryGate.write(GATE_OPEN);   delay(1500);
  entryGate.write(GATE_CLOSED); show("Barriere entree", "fermee"); delay(1500);
  Serial.println("2 beeps - EXIT barrier");
  beep(2); show("Barriere sortie", "OUVERTE");
  exitGate.write(GATE_OPEN);    delay(1500);
  exitGate.write(GATE_CLOSED);  show("Barriere sortie", "fermee"); delay(2000);
}
