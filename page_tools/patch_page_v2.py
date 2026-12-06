import sys
wl, mp = sys.argv[1], sys.argv[2]

# ---- new wire list ----
t = open(wl, encoding="utf-8").read()
a = t.index("W = ["); b = t.index("NAME = {")
t = t[:a] + '''W = [
 ("1 · Power", "Power block 3.3V pin", "Breadboard top + rail", "MF"),
 ("1 · Power", "Power block GND pin", "Breadboard top − rail", "MF"),
 ("1 · Power", "Power block 5V pin", "Breadboard bottom + rail", "MF"),
 ("1 · Power", "Power block GND pin", "Breadboard bottom − rail", "MF"),
 ("2 · Entry HC-SR04", "VCC", "D13 header V", "FF"),
 ("2 · Entry HC-SR04", "Trig", "D13 header S", "FF"),
 ("2 · Entry HC-SR04", "Gnd", "D13 header G", "FF"),
 ("2 · Entry HC-SR04", "Echo", "Breadboard a3", "MF"),
 ("2 · Entry divider", "Breadboard a5", "GPIO34 header S", "MF"),
 ("2 · Entry divider", "Breadboard a6", "Top − rail (GND)", "MM"),
 ("2 · Exit HC-SR04", "VCC", "D14 header V", "FF"),
 ("2 · Exit HC-SR04", "Trig", "D14 header S", "FF"),
 ("2 · Exit HC-SR04", "Gnd", "D14 header G", "FF"),
 ("2 · Exit HC-SR04", "Echo", "Breadboard a8", "MF"),
 ("2 · Exit divider", "Breadboard a10", "GPIO35 header S", "MF"),
 ("2 · Exit divider", "Breadboard a11", "Top − rail (GND)", "MM"),
 ("3 · S1 HC-SR04", "VCC", "D27 header V", "FF"),
 ("3 · S1 HC-SR04", "Trig", "D27 header S", "FF"),
 ("3 · S1 HC-SR04", "Gnd", "D27 header G", "FF"),
 ("3 · S1 HC-SR04", "Echo", "Breadboard a13", "MF"),
 ("3 · S1 divider", "Breadboard a15", "GPIO36 (VP) header S", "MF"),
 ("3 · S1 divider", "Breadboard a16", "Top − rail (GND)", "MM"),
 ("3 · S2 HC-SR04", "VCC", "D26 header V", "FF"),
 ("3 · S2 HC-SR04", "Trig", "D26 header S", "FF"),
 ("3 · S2 HC-SR04", "Gnd", "D26 header G", "FF"),
 ("3 · S2 HC-SR04", "Echo", "Breadboard a18", "MF"),
 ("3 · S2 divider", "Breadboard a20", "GPIO39 (VN) header S", "MF"),
 ("3 · S2 divider", "Breadboard a21", "Top − rail (GND)", "MM"),
 ("3 · S3 FC-51", "VCC", "Top + rail (3.3V)", "MF"),
 ("3 · S3 FC-51", "GND", "Top − rail", "MF"),
 ("3 · S3 FC-51", "OUT", "GPIO32 header S", "FF"),
 ("3 · S4 KY-033", "V+", "Top + rail (3.3V)", "MF"),
 ("3 · S4 KY-033", "G", "Top − rail", "MF"),
 ("3 · S4 KY-033", "S", "GPIO33 header S", "FF"),
 ("4 · Buzzer HW-508", "S", "GPIO25 header S", "FF"),
 ("4 · Buzzer HW-508", "+", "Top + rail (3.3V)", "MF"),
 ("4 · Buzzer HW-508", "−", "Top − rail", "MF"),
 ("5 · LEDs", "GPIO4 header S", "Breadboard a26 (S1 G)", "MF"),
 ("5 · LEDs", "GPIO16 header S", "Breadboard a31 (S2 G)", "MF"),
 ("5 · LEDs", "GPIO17 header S", "Breadboard a36 (S3 G)", "MF"),
 ("5 · LEDs", "GPIO5 header S", "Breadboard a41 (S4 G)", "MF"),
 ("5 · LEDs", "GPIO21 header S", "Breadboard a46 (W2)", "MF"),
 ("5 · LEDs", "GPIO22 header S", "Breadboard a48 (W3)", "MF"),
 ("5 · LEDs", "GPIO23 header S", "Breadboard a50 (W4)", "MF"),
 ("5 · LEDs", "Breadboard b50 (W4)", "Breadboard b52 (W5)", "MM"),
 ("5 · LEDs", "Bottom + rail 5V (col 57)", "Breadboard a44 (W1)", "MM"),
] + [("5 · LEDs", f"Breadboard j{c} ({n} −)", "Bottom − rail (GND)", "MM") for c, n in
     ((25, "S1"), (30, "S2"), (35, "S3"), (40, "S4"), (45, "W1"), (47, "W2"), (49, "W3"), (51, "W4"), (53, "W5"))]

''' + t[b:]
t = t.replace('<b>breadboard hole</b> and <b>servo plug</b> are female (they take a <b>male</b> wire end)',
              '<b>breadboard holes</b> are female (they take a <b>male</b> wire end)')
t = t.replace("module pins → breadboard, header pins → breadboard, servo signals → header", "module pins → breadboard, header / power pins → breadboard")
t = t.replace("module signal pins → ESP32 header (Trig, OUT, S)", "module pins → ESP32 header (HC-SR04 VCC/Trig/Gnd, FC-51 OUT, KY-033 S, buzzer S)")
t = t.replace("inside the breadboard (GND jumpers, LED cathodes), servo red/brown → rails", "inside the breadboard (divider GND, LED cathodes, W1, W4 → W5)")
t = t.replace("Resistors, LEDs and the MB102 plug straight into the breadboard and need no wire.",
              "The two servos plug straight onto their G-V-S headers (D18, D19) and need no jumper. Resistors and LEDs go straight into the breadboard.")
open(wl, "w", encoding="utf-8").write(t)

# ---- page table + notes ----
m = open(mp, encoding="utf-8").read()
a = m.index("rows = ["); b = m.index("]\ntr = ", a) + 1
m = m[:a] + '''rows = [
 ("Expansion board", "USB-C 5V", "5V 2A USB-C charger · JUMP on 5V (V pins = 5V)", "power"),
 ("ESP32", "micro-USB", "PC (upload + Serial Monitor)", "power"),
 ("Breadboard rails", "top + / − · bottom + / −", "power block 3.3V / GND · 5V / GND", "power"),
 ("Entry HC-SR04", "VCC / Trig / Gnd / Echo", "D13 V / D13 S / D13 G / divider → GPIO34", "sensor"),
 ("Exit HC-SR04", "VCC / Trig / Gnd / Echo", "D14 V / D14 S / D14 G / divider → GPIO35", "sensor"),
 ("S1 HC-SR04 (spot)", "VCC / Trig / Gnd / Echo", "D27 V / D27 S / D27 G / divider → GPIO36 (VP)", "spot sensor"),
 ("S2 HC-SR04 (spot)", "VCC / Trig / Gnd / Echo", "D26 V / D26 S / D26 G / divider → GPIO39 (VN)", "spot sensor"),
 ("S3 FC-51 (spot)", "VCC / GND / OUT", "3.3V rail / GND rail / GPIO32", "spot sensor"),
 ("S4 KY-033 (spot)", "V+ / G / S", "3.3V rail / GND rail / GPIO33", "spot sensor"),
 ("Buzzer HW-508", "S / + / −", "GPIO25 / 3.3V rail / GND rail", "buzzer"),
 ("Entry servo SG90", "plug (brown / red / orange)", "D18 header G / V / S", "servo"),
 ("Exit servo SG90", "plug (brown / red / orange)", "D19 header G / V / S", "servo"),
 ("RGB LED S1 / S2 / S3 / S4", "G leg via 100 Ω", "GPIO4 / GPIO16 / GPIO17 / GPIO5", "spot LED"),
 ("W1 (entrance)", "+ via 220 Ω", "5V rail — always ON", "path"),
 ("W2 / W3 / W4 + W5", "+ via 100 Ω", "GPIO21 / GPIO22 / GPIO23 (both)", "path"),
 ("All LEDs", "− (long leg on RGB, short leg on white)", "bottom GND rail", "path"),
]''' + m[b:]
a = m.index('notes = """'); b = m.index('"""', a + 11) + 3
m = m[:a] + '''notes = """
<li><b>Power:</b> the expansion board is powered by a <b>5V 2A USB-C charger</b> (USB5V port) and set <b>JUMP to 5V</b>: every <b>V</b> pin of the G-V-S headers is then 5V. The ESP32 micro-USB goes to the PC for uploads. The board's power block feeds the breadboard: <b>3.3V</b> on the top rails, <b>5V</b> on the bottom rails.</li>
<li><b>Servos</b> plug straight onto the D18 / D19 headers (brown G, red V, orange S). <b>HC-SR04</b> take VCC and GND from the V and G pins of their Trig header.</li>
<li><b>The ESP32 works at 3.3V:</b> every HC-SR04 ECHO goes through a <b>1 kΩ / 2 kΩ divider</b> (4 dividers). FC-51, KY-033 and the buzzer are on the <b>3.3V rail</b>.</li>
<li><b>LED resistors:</b> a 3.3V GPIO with 220 Ω makes green, blue and white LEDs very dim. Use <b>100 Ω</b> (or two 220 Ω in parallel ≈ 110 Ω) on the 7 GPIO-driven LEDs; W1 on 5V keeps 220 Ω.</li>
<li><b>One breadboard (830 points):</b> ECHO dividers on columns 3–21 (4 columns each), LEDs on columns 24–53. Check that the rails are not split in the middle.</li>
<li><b>Availability:</b> each spot has its own sensor. A spot is assigned only if its sensor sees no car and it is not reserved for a car on its way (reservation ends when the car parks, or after 30 s). No spot available → 3 short beeps, barrier stays closed.</li>
<li>Pins avoided: GPIO0, 2, 12, 15 (boot) and TX0/RX0 (USB serial). GPIO34, 35, 36, 39 are input-only, used for the ECHO signals.</li>
<li>Arduino IDE: board <b>ESP32 Dev Module</b>, library <b>ESP32Servo</b>, Serial Monitor at 115200.</li>
"""''' + m[b:]
open(mp, "w", encoding="utf-8").write(m)
print("ok")
