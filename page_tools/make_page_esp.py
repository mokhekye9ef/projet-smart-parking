import sys, re
base = open(sys.argv[1], encoding="utf-8").read()      # Arduino page (template)
svg = open(sys.argv[2], encoding="utf-8").read()       # ESP32 wiring svg
out = sys.argv[3]

def sub(old, new, count=1):
    global base
    if old not in base:
        raise SystemExit(f"not found: {old[:60]}")
    base = base.replace(old, new, count)

# wiring svg
a = base.index('<section><h2>Wiring diagram</h2>') + len('<section><h2>Wiring diagram</h2>')
b = base.index('</section>', a)
base = base[:a] + svg + base[b:]

# titles
base = re.sub(r"<title>.*?</title>", "<title>Automated parking — ESP32 wiring and prototype</title>", base, 1)
sub("<h1>Automated parking — Arduino UNO + Sensor Shield V5</h1>", "<h1>Automated parking — ESP32 DevKit + expansion board</h1>")

# wiring table
rows = [
 ("Expansion board", "USB-C 5V", "5V 2A USB-C charger · JUMP on 5V (V pins = 5V)", "power"),
 ("ESP32", "micro-USB", "PC (upload + Serial Monitor)", "power"),
 ("Breadboard rails", "top + / − · bottom + / −", "power block 3.3V / GND · 5V / GND", "power"),
 ("Entry HC-SR04", "VCC / Trig / Gnd / Echo", "D13 V / D13 S / D13 G / divider → GPIO34", "sensor"),
 ("Exit HC-SR04", "VCC / Trig / Gnd / Echo", "D14 V / D14 S / D14 G / divider → GPIO35", "sensor"),
 ("S1 HC-SR04 (spot)", "VCC / Trig / Gnd / Echo", "D27 V / D27 S / D27 G / divider → GPIO36 (VP)", "spot sensor"),
 ("S2 HC-SR04 (spot)", "VCC / Trig / Gnd / Echo", "D26 V / D26 S / D26 G / divider → GPIO39 (VN)", "spot sensor"),
 ("S3 FC-51 (spot)", "VCC / GND / OUT", "3.3V rail / GND rail / GPIO32", "spot sensor"),
 ("S4 Sharp GP2Y0A21 (spot)", "red / black / yellow", "D33 header V (5V) / G / S = GPIO33 (analog)", "spot sensor"),
 ("Buzzer HW-508", "S / + / −", "GPIO25 / 3.3V rail / GND rail", "buzzer"),
 ("Entry servo SG90", "plug (brown / red / orange)", "D18 header G / V / S", "servo"),
 ("Exit servo SG90", "plug (brown / red / orange)", "D19 header G / V / S", "servo"),
 ("RGB LED S1 / S2 / S3 / S4", "G leg via 100 Ω", "GPIO4 / GPIO16 / GPIO17 / GPIO5", "spot LED"),
 ("W1 (entrance)", "+ via 220 Ω", "5V rail — always ON", "path"),
 ("W2 / W3 / W4 + W5", "+ via 100 Ω", "GPIO21 / GPIO22 / GPIO23 (both)", "path"),
 ("All LEDs", "− (long leg on RGB, short leg on white)", "bottom GND rail", "path"),
]
tr = "".join(f"<tr><td><input type=checkbox></td><td>{x}</td><td>{y}</td><td><b>{z}</b></td><td>{w}</td></tr>" for x, y, z, w in rows)
a = base.index("<tr><th></th><th>Component</th>")
a = base.index("</tr>", a) + 5
b = base.index("</table>", a)
base = base[:a] + tr + base[b:]

# notes
a = base.index("<section><h2>Notes</h2><ul>") + len("<section><h2>Notes</h2><ul>")
b = base.index("</ul>", a)
notes = """
<li><b>Power:</b> the expansion board is powered by a <b>5V 2A USB-C charger</b> (USB5V port) and set <b>JUMP to 5V</b>: every <b>V</b> pin of the G-V-S headers is then 5V. The ESP32 micro-USB goes to the PC for uploads. The board's power block feeds the breadboard: <b>3.3V</b> on the top rails, <b>5V</b> on the bottom rails.</li>
<li><b>Servos</b> plug straight onto the D18 / D19 headers (brown G, red V, orange S). <b>HC-SR04</b> take VCC and GND from the V and G pins of their Trig header.</li>
<li><b>The ESP32 works at 3.3V:</b> every HC-SR04 ECHO goes through a <b>1 kΩ / 2 kΩ divider</b> (4 dividers). FC-51 and the buzzer are on the <b>3.3V rail</b>. The Sharp IR (S4) runs on 5V and its analog output (max ≈ 3.1V) is safe for GPIO33.</li>
<li><b>LED resistors:</b> a 3.3V GPIO with 220 Ω makes green, blue and white LEDs very dim. Use <b>100 Ω</b> (or two 220 Ω in parallel ≈ 110 Ω) on the 7 GPIO-driven LEDs; W1 on 5V keeps 220 Ω.</li>
<li><b>One breadboard (830 points):</b> ECHO dividers on columns 3–21 (4 columns each), LEDs on columns 24–53. Check that the rails are not split in the middle.</li>
<li><b>Availability:</b> each spot has its own sensor. A spot is assigned only if its sensor sees no car and it is not reserved for a car on its way (reservation ends when the car parks, or after 30 s). No spot available → 3 short beeps, barrier stays closed.</li>
<li>Pins avoided: GPIO0, 2, 12, 15 (boot) and TX0/RX0 (USB serial). GPIO34, 35, 36, 39 are input-only, used for the ECHO signals.</li>
<li>Arduino IDE: board <b>ESP32 Dev Module</b>, library <b>ESP32Servo</b>, Serial Monitor at 115200.</li>
"""
base = base[:a] + notes + base[b:]

# prototype pins
sub('const SPOT_PIN = ["D13", "D12", "D11", "D10"];', 'const SPOT_PIN = ["GPIO4", "GPIO16", "GPIO17", "GPIO5"];')
sub('const SENSOR = [{type:"HC-SR04", pin:"D9"}, {type:"HC-SR04", pin:"A3"}, {type:"FC-51", pin:"A4"}, {type:"KY-033", pin:"A5"}];',
    'const SENSOR = [{type:"HC-SR04", pin:"GPIO27/36"}, {type:"HC-SR04", pin:"GPIO26/39"}, {type:"FC-51", pin:"GPIO32"}, {type:"Sharp IR", pin:"GPIO33"}];')
sub('{n:"W2",x:370,pin:"D8",role:"to S1 / S3"}', '{n:"W2",x:370,pin:"GPIO21",role:"to S1 / S3"}')
sub('{n:"W3",x:550,pin:"D4",role:"to S2 / S4"},{n:"W4",x:670,pin:"A2",role:"exit path"}', '{n:"W3",x:550,pin:"GPIO22",role:"to S2 / S4"},{n:"W4",x:670,pin:"GPIO23",role:"exit path"}')
sub('{n:"W5",x:735,pin:"A2",role:"exit path"}', '{n:"W5",x:735,pin:"GPIO23",role:"exit path"}')
open(out, "w", encoding="utf-8").write(base)
print("ok")
