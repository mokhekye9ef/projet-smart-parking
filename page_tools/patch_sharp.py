import sys
root, scratch = sys.argv[1], sys.argv[2]
def patch(path, pairs):
    t = open(path, encoding="utf-8").read()
    for a, b in pairs:
        if a not in t: raise SystemExit(f"missing in {path}: {a[:70]}")
        t = t.replace(a, b)
    open(path, "w", encoding="utf-8").write(t)

# ---------- main ESP32 code ----------
patch(root + r"\parking_esp32\parking_esp32.ino", [
 ("//   S4     : KY-033 IR tracking sensor (powered 3.3V, S   HIGH = car, check yours)",
  "//   S4     : Sharp GP2Y0A21 IR distance sensor (5V, analog output 0.4-3.1V, read in mV)"),
 ("const int S4_KY033   = 33;", "const int S4_SHARP   = 33;                      // analog (ADC1), yellow wire"),
 ("const int KY033_CAR_LEVEL = HIGH;                // swap to LOW if your KY-033 is reversed",
  "const int S4_CAR_MV = 1400;                      // Sharp: above this voltage = car closer than ~20 cm (tune with test 3)"),
 ("    default: return digitalRead(S4_KY033) == KY033_CAR_LEVEL;",
  "    default: return analogReadMilliVolts(S4_SHARP) > S4_CAR_MV;"),
 ("  pinMode(S3_FC51, INPUT);     pinMode(S4_KY033, INPUT);",
  "  pinMode(S3_FC51, INPUT);\n  analogSetPinAttenuation(S4_SHARP, ADC_11db);   // full 0-3.3V range for the Sharp output"),
])

# ---------- test 3 ----------
patch(root + r"\tests\test3_spot_sensors\test3_spot_sensors.ino", [
 ("// S1, S2: HC-SR04 (distance) · S3: FC-51 · S4: KY-033. No library needed.",
  "// S1, S2: HC-SR04 (distance) · S3: FC-51 · S4: Sharp GP2Y0A21 (analog). No library needed."),
 ("// (or your hand) at the sensor. Adjust the blue potentiometer of the FC-51 / KY-033 if needed.",
  "// (or your hand) at the sensor. Adjust the blue potentiometer of the FC-51 if needed.\n// S4: note the mV value with the car parked and with the spot empty, then set S4_CAR_MV between them."),
 ("const int S4_KY033 = 33;                       // S   HIGH = car (some boards: LOW, see the raw value)",
  "const int S4_SHARP = 33;                       // analog output (yellow wire)\nconst int S4_CAR_MV = 1400;                    // above this = car (about 20 cm)"),
 ("  pinMode(S3_FC51, INPUT);  pinMode(S4_KY033, INPUT);",
  "  pinMode(S3_FC51, INPUT);\n  analogSetPinAttenuation(S4_SHARP, ADC_11db);"),
 ("  int  r4 = digitalRead(S4_KY033);", "  int  mv = analogReadMilliVolts(S4_SHARP);\n  float cm4 = mv > 300 ? 27.86 * pow(mv / 1000.0, -1.15) : 99;   // approx. distance"),
 ('  Serial.printf("S4 (KY-033): %s raw=%d\\n", r4 == HIGH ? "CAR " : "free", r4);',
  '  Serial.printf("S4 (Sharp): %s %4d mV ~%2.0f cm\\n", mv > S4_CAR_MV ? "CAR " : "free", mv, cm4);'),
])

# ---------- sheet 3 drawing ----------
patch(scratch + r"\gen_sheets2.py", [
 ('used = {("D27", "S"), ("D27", "V"), ("D27", "G"), ("VP", "S"), ("D26", "S"), ("D26", "V"), ("D26", "G"), ("VN", "S"), ("D32", "S"), ("D33", "S")}',
  'used = {("D27", "S"), ("D27", "V"), ("D27", "G"), ("VP", "S"), ("D26", "S"), ("D26", "V"), ("D26", "G"), ("VN", "S"), ("D32", "S"), ("D33", "S"), ("D33", "V"), ("D33", "G")}'),
 ('p3 = fc51(s, 390, 330, "S3 · FC-51"); p4 = ky033(s, 390, 450, "S4 · KY-033")',
  'p3 = fc51(s, 390, 330, "S3 · FC-51"); p4 = sharp(s, 360, 450, "S4 · Sharp GP2Y0A21")'),
 ('''s.wire(p4["S"], DOWN, pin("D33"), LEFT, "#ca8a04", k=120)
s.wire(p4["V+"], DOWN, ha(43, "t+"), UP, V33, k=200)
s.wire(p4["G"], DOWN, ha(44, "t-"), UP, GND, k=220)''',
  '''s.wire(p4["red"], DOWN, pin("D33", "V"), LEFT, V5, k=110)
s.wire(p4["black"], DOWN, pin("D33", "G"), LEFT, GND, k=130)
s.wire(p4["yellow"], DOWN, pin("D33", "S"), LEFT, "#ca8a04", k=90)'''),
 ('s.label(450, 560, "S3, S4 on 3.3V (top rail) · OUT → GPIO32 · S → GPIO33", "#0d9488")',
  's.label(440, 600, "S3 FC-51 on 3.3V rail, OUT → GPIO32 · S4 Sharp on header D33: red V, black G, yellow S", "#0d9488")'),
 ('("S3 FC-51 VCC / GND / OUT", "top + rail (3.3V) / top − rail / GPIO32 header S"), ("S4 KY-033 V+ / G / S", "top + rail (3.3V) / top − rail / GPIO33 header S")]',
  '("S3 FC-51 VCC / GND / OUT", "top + rail (3.3V) / top − rail / GPIO32 header S"), ("S4 Sharp red / black / yellow", "D33 header V (5V) / G / S (analog)")]'),
 ('"S1, S2: HC-SR04 on their header V / G (5V) with ECHO dividers · S3 FC-51 and S4 KY-033 on the 3.3V rail"',
  '"S1, S2: HC-SR04 on their header V / G (5V) with ECHO dividers · S3 FC-51 on the 3.3V rail · S4 Sharp IR on header D33 (5V, analog)"'),
 ("def buzzer(s, x, y, title):",
  '''def sharp(s, x, y, title):
    s.rect(x, y, 170, 40, "#27272a", "#09090b", rx=6)
    s.circle(x + 10, y + 20, 7, "#52525b"); s.circle(x + 160, y + 20, 7, "#52525b")
    s.rect(x + 28, y + 6, 46, 28, "#111827", rx=4); s.circle(x + 51, y + 20, 10, "#0f172a", "#334155", 2)
    s.rect(x + 104, y + 8, 36, 24, "#111827", rx=4); s.circle(x + 122, y + 20, 8, "#0f172a", "#334155", 2)
    s.rect(x + 76, y - 14, 24, 14, "#f5f5f4", "#a8a29e", rx=2, sw=1)
    pins = {}
    for i, (nm, c) in enumerate((("yellow", "#eab308"), ("black", "#111827"), ("red", "#dc2626"))):
        px = x + 80 + 8 * i
        s.add(f'<path d="M{px},{y-14} V{y-30}" stroke="{c}" stroke-width="3"/>')
        pins[nm] = (px, y - 30)
    s.text(x + 85, y + 58, title, 12, "middle", "#18181b", "800")
    s.text(x + 85, y + 72, "Vo (yellow) · GND (black) · VCC (red)", 9, "middle", "#64748b", "700")
    return pins

def buzzer(s, x, y, title):'''),
])
# the sharp wires leave upwards
patch(scratch + r"\gen_sheets2.py", [
 ('s.wire(p4["red"], DOWN, pin("D33", "V"), LEFT, V5, k=110)', 's.wire(p4["red"], UP, pin("D33", "V"), LEFT, V5, k=110)'),
 ('s.wire(p4["black"], DOWN, pin("D33", "G"), LEFT, GND, k=130)', 's.wire(p4["black"], UP, pin("D33", "G"), LEFT, GND, k=130)'),
 ('s.wire(p4["yellow"], DOWN, pin("D33", "S"), LEFT, "#ca8a04", k=90)', 's.wire(p4["yellow"], UP, pin("D33", "S"), LEFT, "#ca8a04", k=90)'),
])

# ---------- wire list ----------
patch(scratch + r"\wirelist.py", [
 ('''("3 · S4 KY-033", "V+", "Top + rail (3.3V)", "MF"),
 ("3 · S4 KY-033", "G", "Top − rail", "MF"),
 ("3 · S4 KY-033", "S", "GPIO33 header S", "FF"),''',
  '''("3 · S4 Sharp IR", "red (VCC)", "D33 header V (5V)", "FF"),
 ("3 · S4 Sharp IR", "black (GND)", "D33 header G", "FF"),
 ("3 · S4 Sharp IR", "yellow (Vo)", "D33 header S (GPIO33, analog)", "FF"),'''),
 ("module pins → ESP32 header (HC-SR04 VCC/Trig/Gnd, FC-51 OUT, KY-033 S, buzzer S)",
  "module pins → ESP32 header (HC-SR04 VCC/Trig/Gnd, FC-51 OUT, buzzer S, Sharp wires)"),
])

# ---------- page table + prototype ----------
patch(scratch + r"\make_page_esp.py", [
 ('("S4 KY-033 (spot)", "V+ / G / S", "3.3V rail / GND rail / GPIO33", "spot sensor"),',
  '("S4 Sharp GP2Y0A21 (spot)", "red / black / yellow", "D33 header V (5V) / G / S = GPIO33 (analog)", "spot sensor"),'),
 ('{type:"KY-033", pin:"GPIO33"}', '{type:"Sharp IR", pin:"GPIO33"}'),
 ("FC-51, KY-033 and the buzzer are on the <b>3.3V rail</b>.",
  "FC-51 and the buzzer are on the <b>3.3V rail</b>. The Sharp IR (S4) runs on 5V and its analog output (max ≈ 3.1V) is safe for GPIO33."),
])
print("ok")
