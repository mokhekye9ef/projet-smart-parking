import sys, os, json, html
D = sys.argv[1]                       # arduino_parking folder
SCR = sys.argv[2]                     # scratchpad (scene.py, proto3.js)
sys.path.insert(0, SCR)
from scene import scene, CAR

sheets = json.load(open(os.path.join(D, "esp32-sheets.json"), encoding="utf-8"))
js = open(os.path.join(SCR, "proto3.js"), encoding="utf-8").read().replace("CARSHAPE", CAR.replace("`", ""))

# ---------------- tests ----------------
TESTS = {
 "gates": ("test2_gate_sensors", [
   ("Nothing in front of the sensors", "ENTRY and EXIT show a distance (about 20–400 cm)"),
   ("Hand 5 cm in front of the entry sensor", "ENTRY under 10 cm with <b>CAR</b>"),
   ("Hand 5 cm in front of the exit sensor", "EXIT under 10 cm with <b>CAR</b>")],
   [("<b>no echo</b> on both", "no 5V on the V pins: USB-C 5V on the expansion board and JUMP on 5V"),
    ("<b>no echo</b> on one", "its divider (1 kΩ brown-black-red in series, 2 kΩ red-black-red to GND, GND jumper) or its wire to GPIO34/35"),
    ("Value never changes", "TRIG bus: D13 S → a22, entry Trig in b22, exit Trig in c22")]),
 "spots": ("test3_spot_sensors", [
   ("Spots empty", "P1, P2, P3 show <b>free</b>"),
   ("Toy car / hand at P1 (under 8 cm)", "P1 shows <b>CAR</b> with its distance"),
   ("Toy car at P2 (FC-51)", "P2 shows <b>CAR</b> (raw=0), the small LED on the FC-51 lights"),
   ("Toy car 10–20 cm in front of P3 (Sharp)", "P3 mV goes up (about 1400–2300 mV) and shows <b>CAR</b>")],
   [("P1 NO ECHO", "Trig in d22 (TRIG bus), divider on columns 18–21, wire a20 → VN (S pin), GND jumper a21; VCC on D26 V (5V)"),
    ("P2 always CAR or never CAR", "turn the blue potentiometer on the FC-51"),
    ("P3 about 0 mV", "Sharp red on D33 V (5V), black on G, yellow on S"),
    ("P3 CAR when empty", "raise P3_CAR_MV, keep the Sharp 10–80 cm from the car")]),
 "actuators": ("test4_servos_buzzer", [
   ("Start of the loop", "LCD shows <b>Approchez-vous / jusqu'a sonnerie</b>"),
   ("1 beep", "entry barrier opens (90°), LCD \"Barriere entree OUVERTE\", then closes"),
   ("2 beeps", "exit barrier opens, LCD \"Barriere sortie OUVERTE\", then closes")],
   [("Servos do not move", "JUMP not on 5V, or plug reversed (brown on G)"),
    ("ESP32 restarts when a servo moves", "5V 2A charger on the USB-C 5V port"),
    ("No sound", "buzzer + on the 3.3V rail, S on GPIO25"),
    ("LCD lit but no text", "turn the blue contrast potentiometer, or use 0x3F instead of 0x27"),
    ("LCD dark", "VCC / GND on the I2C header, JUMP on 5V")]),
 "leds": ("test5_leds", [
   ("Always", "W1 (entrance) ON"),
   ("For P1, then P2, then P3", "blue 1 s → green 1 s → blue flashing 2 s"),
   ("Then", "W2, W3, W4 (in front of the spots), then W5 (exit)"),
   ("End of the loop", "everything ON 2 s (RGB = cyan), then OFF 1 s")],
   [("Blue and green swapped", "swap the two GPIO wires of that RGB LED"),
    ("A colour shows red", "the resistor is on the R leg: move it one column"),
    ("LED very dim", "100 Ω (or two 220 Ω in parallel) instead of 220 Ω"),
    ("LED never lights", "LED reversed, or its cathode jumper to the bottom GND rail is missing")]),
}
def test_box(sid):
    folder, expect, fix = TESTS[sid]
    code = open(os.path.join(D, "tests", folder, folder + ".ino"), encoding="utf-8").read()
    ex = "".join(f"<tr><td>{a}</td><td>{b}</td></tr>" for a, b in expect)
    fx = "".join(f"<tr><td>{a}</td><td>{b}</td></tr>" for a, b in fix)
    return (f'<div class="testbox"><h3>✔ Test this step before going on — {folder}.ino</h3>'
            f'<p>Upload it (board <b>ESP32 Dev Module</b>, hold <b>BOOT</b> at "Connecting…"), then open the Serial Monitor at <b>115200</b>.</p>'
            f'<button class="copy" onclick="navigator.clipboard.writeText(this.nextElementSibling.innerText);this.textContent=\'Copied ✓\'">Copy code</button>'
            f'<pre class="code">{html.escape(code)}</pre>'
            f'<table><tr><th>Do this</th><th>You should see</th></tr>{ex}</table>'
            f'<table><tr><th>If it does not work</th><th>Check</th></tr>{fx}</table></div>')

# ---------------- wire list ----------------
W = [
 ("1 · Power", "Power block 3.3V pin", "Breadboard top + rail", "MF"),
 ("1 · Power", "Power block GND pin", "Breadboard top − rail", "MF"),
 ("1 · Power", "Power block 5V pin", "Breadboard bottom + rail", "MF"),
 ("1 · Power", "Power block GND pin", "Breadboard bottom − rail", "MF"),
 ("2 · TRIG bus", "D13 header S (GPIO13)", "Breadboard a22", "MF"),
 ("2 · Entry HC-SR04", "VCC / Gnd", "D13 header V / G (2 wires)", "FF", 2),
 ("2 · Entry HC-SR04", "Trig", "Breadboard b22", "MF"),
 ("2 · Entry HC-SR04", "Echo", "Breadboard a3", "MF"),
 ("2 · Entry divider", "Breadboard a5", "GPIO34 header S", "MF"),
 ("2 · Entry divider", "Breadboard a6", "Top − rail (GND)", "MM"),
 ("2 · Exit HC-SR04", "VCC / Gnd", "D14 header V / G (2 wires)", "FF", 2),
 ("2 · Exit HC-SR04", "Trig", "Breadboard c22", "MF"),
 ("2 · Exit HC-SR04", "Echo", "Breadboard a8", "MF"),
 ("2 · Exit divider", "Breadboard a10", "GPIO35 header S", "MF"),
 ("2 · Exit divider", "Breadboard a11", "Top − rail (GND)", "MM"),
 ("3 · P1 HC-SR04", "VCC / Gnd", "D26 header V / G (2 wires)", "FF", 2),
 ("3 · P1 HC-SR04", "Trig", "Breadboard d22", "MF"),
 ("3 · P1 HC-SR04", "Echo", "Breadboard a18", "MF"),
 ("3 · P1 divider", "Breadboard a20", "GPIO39 (VN) header S", "MF"),
 ("3 · P1 divider", "Breadboard a21", "Top − rail (GND)", "MM"),
 ("3 · P2 FC-51", "VCC", "Top + rail (3.3V)", "MF"),
 ("3 · P2 FC-51", "GND", "Top − rail", "MF"),
 ("3 · P2 FC-51", "OUT", "GPIO32 header S", "FF"),
 ("3 · P3 Sharp IR", "red / black / yellow", "D33 header V / G / S (3 wires)", "FF", 3),
 ("4 · Servos", "entry / exit servo plug", "D18 / D19 header (no jumper wire)", "—", 0),
 ("4 · Buzzer HW-508", "S", "GPIO25 header S", "FF"),
 ("4 · Buzzer HW-508", "+", "Top + rail (3.3V)", "MF"),
 ("4 · Buzzer HW-508", "−", "Top − rail", "MF"),
 ("4 · LCD 1602 I2C", "GND / VCC / SDA / SCL", "I2C header GND / VCC / D21 / D22 (4 wires)", "FF", 4),
 ("5 · P1 RGB", "GPIO4 (blue) / GPIO16 (green)", "a27 / a26 (2 wires)", "MF", 2),
 ("5 · P2 RGB", "GPIO17 (blue) / GPIO5 (green)", "a32 / a31 (2 wires)", "MF", 2),
 ("5 · P3 RGB", "GPIO14 (blue) / GPIO26 (green)", "a37 / a36 (2 wires)", "MF", 2),
 ("5 · White LEDs", "GPIO23 / GPIO27 / GPIO15 / GPIO2", "a42 (W2) / a44 (W3) / a46 (W4) / a48 (W5) (4 wires)", "MF", 4),
 ("5 · White LEDs", "Bottom + rail 5V (col 57)", "a40 (W1, always ON)", "MM"),
 ("5 · LED cathodes", "j25, j30, j35 (RGB −) · j41, j43, j45, j47, j49 (white −)", "Bottom − rail (8 wires)", "MM", 8),
]
NAME = {"MF": "Male–Female", "FF": "Female–Female", "MM": "Male–Male", "—": "none"}
cnt = {"MF": 0, "FF": 0, "MM": 0}
for w in W:
    if w[3] in cnt: cnt[w[3]] += (w[4] if len(w) > 4 else 1)
total = sum(cnt.values())
buy = {k: v + max(3, round(v * .3)) for k, v in cnt.items()}
wrows = "".join(f"<tr><td><input type=checkbox></td><td>{i}</td><td>{w[0]}</td><td>{w[1]}</td><td><b>{w[2]}</b></td>"
                f"<td><span class='jt {w[3] if w[3] != '—' else 'NO'}'>{NAME[w[3]]}</span> × {w[4] if len(w) > 4 else 1}</td></tr>" for i, w in enumerate(W, 1))
wirelist = f"""<section id="wirelist"><h2>Final wiring list and jumper wires needed</h2>
<p>Ends: <b>breadboard holes</b> take a <b>male</b> wire end · the <b>expansion-board header pins</b> and the pins of the <b>HC-SR04, FC-51, HW-508 and LCD</b> take a <b>female</b> end ·
the <b>Sharp IR</b> has bare wire ends (crimp a female Dupont, or twist each one into a female jumper) · the <b>servo plugs</b> go straight onto their headers.</p>
<table class="tot"><tr><th>Jumper type</th><th>Used</th><th>Buy (with spares)</th></tr>
<tr><td><span class="jt MF">Male–Female</span></td><td><b>{cnt['MF']}</b></td><td><b>{buy['MF']}</b></td></tr>
<tr><td><span class="jt FF">Female–Female</span></td><td><b>{cnt['FF']}</b></td><td><b>{buy['FF']}</b></td></tr>
<tr><td><span class="jt MM">Male–Male</span></td><td><b>{cnt['MM']}</b></td><td><b>{buy['MM']}</b></td></tr>
<tr><td><b>Total</b></td><td><b>{total}</b></td><td><b>{sum(buy.values())}</b></td></tr></table>
<p>Resistors: <b>3 × 1 kΩ + 3 × 2 kΩ</b> (dividers) · <b>10 × 100 Ω</b> (6 RGB legs + W2–W5; or two 220 Ω in parallel each) · <b>1 × 220 Ω</b> (W1). Lengths: 20 cm on the bench, 30 cm on the model.</p>
<table><tr><th></th><th>#</th><th>Group</th><th>From</th><th>To</th><th>Jumper</th></tr>{wrows}</table></section>"""

# ---------------- sections ----------------
nav = "".join(f'<a href="#sheet-{sid}">{title}</a>' for sid, title, _, _ in sheets)
sheet_html = []
for sid, title, sub, rows in sheets:
    svg = open(os.path.join(D, f"esp32-{sid}.svg"), encoding="utf-8").read()
    tr = "".join(f"<tr><td><input type=checkbox></td><td>{a}</td><td><b>{b}</b></td></tr>" for a, b in rows)
    sheet_html.append(f'<section id="sheet-{sid}"><h2>{title}</h2><p>{sub}</p>{svg}<table><tr><th></th><th>From</th><th>To</th></tr>{tr}</table>'
                      + (test_box(sid) if sid in TESTS else "") + "</section>")

pins = [("TRIG bus (3 HC-SR04)", "GPIO13 (D13 S) → breadboard column 22: entry b22 · exit c22 · P1 d22"),
        ("Entry HC-SR04", "VCC / Gnd = D13 V / G · Echo → divider → GPIO34"),
        ("Exit HC-SR04", "VCC / Gnd = D14 V / G · Echo → divider → GPIO35"),
        ("P1 HC-SR04", "VCC / Gnd = D26 V / G · Echo → divider → GPIO39 (VN)"),
        ("P2 FC-51", "VCC 3.3V rail · GND · OUT → GPIO32"),
        ("P3 Sharp GP2Y0A21", "red D33 V (5V) · black D33 G · yellow D33 S (GPIO33, analog)"),
        ("Buzzer HW-508", "S → GPIO25 · + 3.3V rail · − GND"),
        ("Servos", "entry plug on D18 · exit plug on D19 (brown G, red V, orange S)"),
        ("LCD 1602 I2C (entry)", "I2C header: GND · VCC · SDA = D21 · SCL = D22"),
        ("P1 / P2 / P3 RGB", "blue GPIO4 / 17 / 14 · green GPIO16 / 5 / 26 (100 Ω each)"),
        ("W1 entrance", "5V rail via 220 Ω (always ON)"),
        ("W2 / W3 / W4", "GPIO23 / 27 / 15 (in front of P1 / P2 / P3, 100 Ω)"),
        ("W5 exit", "GPIO2 (100 Ω)"),
        ("iPhone camera", "no wire: DroidCam over Wi-Fi → laptop (YOLO) → ESP32 through its USB cable")]
ptable = "".join(f"<tr><td>{a}</td><td><b>{b}</b></td></tr>" for a, b in pins)

page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Smart Parking — ESP32 (3 spots)</title>
<style>body{{font-family:Segoe UI,Arial,sans-serif;margin:0;background:#f4f5f7;color:#111827}}
main{{max-width:1300px;margin:0 auto;padding:28px 20px 60px}} section{{background:#fff;border:1px solid #e4e4e7;border-radius:14px;padding:20px;margin-bottom:22px}}
h1{{margin:0 0 6px}} h2{{margin:0 0 12px}} h3{{margin:14px 0 6px;font-size:14px;color:#334155}} svg{{width:100%;height:auto;display:block}}
table{{border-collapse:collapse;width:100%;font-size:13px}} th,td{{text-align:left;padding:6px 9px;border-bottom:1px solid #eceef1}} th{{background:#f8fafc}}
ul{{margin:0;padding-left:20px}} li{{margin:4px 0}}
.controls{{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-bottom:12px}}
button{{font:inherit;font-weight:700;padding:9px 14px;border-radius:9px;border:1px solid #1d4ed8;background:#2563eb;color:#fff;cursor:pointer}}
button:disabled{{background:#cbd5e1;border-color:#cbd5e1;cursor:not-allowed}} #stateLine,.hint{{color:#475569;font-weight:600;font-size:13px}}
.protowrap{{display:grid;grid-template-columns:minmax(0,760px) minmax(300px,1fr);gap:18px}} @media (max-width:980px){{.protowrap{{grid-template-columns:1fr}}}}
#lot{{border-radius:12px}} .panel{{font-size:13px}} .g{{color:#16a34a}} .b{{color:#2563eb}} .w{{color:#a16207}}
.chip{{display:inline-block;padding:4px 8px;margin:2px;border-radius:999px;font-weight:700;font-size:12px;background:#dbeafe;color:#1e40af}}
.chip.occupied{{background:#dcfce7;color:#166534}} .chip.reserved{{background:#fef9c3;color:#854d0e}}
#log{{padding-left:18px;margin:0;max-height:220px;overflow:auto}} #timers{{font-weight:600}}
.sheetnav{{display:flex;flex-wrap:wrap;gap:8px}}.sheetnav a{{background:#eef2ff;border:1px solid #c7d2fe;border-radius:999px;padding:5px 12px;color:#3730a3;font-weight:700;text-decoration:none;font-size:13px}}
.jt{{display:inline-block;padding:2px 8px;border-radius:999px;font-size:12px;font-weight:800}}.jt.MF{{background:#dbeafe;color:#1e40af}}.jt.FF{{background:#fce7f3;color:#9d174d}}.jt.MM{{background:#dcfce7;color:#166534}}.jt.NO{{background:#f1f5f9;color:#475569}}
.testbox{{margin-top:16px;border:2px solid #86efac;background:#f0fdf4;border-radius:12px;padding:14px 16px}}.testbox h3{{margin:0 0 6px;color:#166534;font-size:16px}}.testbox table{{margin-top:10px;background:#fff}}
.code{{background:#0f172a;color:#e2e8f0;padding:12px 14px;border-radius:8px;overflow:auto;max-height:340px;font-size:12.5px;line-height:1.45}}.copy{{float:right;padding:5px 10px;font-size:12px}}
.animimg{{max-width:760px;width:100%;border-radius:12px;border:1px solid #e4e4e7}}</style></head><body><main>
<h1>Smart Parking — ESP32 + LCD + iPhone plate recognition (3 spots)</h1>
<p>U-shaped road: entry ↓ → aisle → exit ↑, with the 3 spots side by side at the bottom, just below the aisle. Each spot has its own sensor and RGB LED (blue = free, flashing blue = assigned, green = parked). 5 white path LEDs: W1 entry, W2–W4 in front of the spots, W5 exit.</p>
<section id="proto"><h2>Parking prototype (live simulation of the ESP32 logic)</h2>
<div class="controls"><button id="btnIn">🚗 Registered car arrives</button><button id="btnUnknown" style="background:#b91c1c;border-color:#991b1b">🚫 Unknown car arrives</button><button id="btnOut">↗ A parked car leaves</button>
<span class="hint">or click a parked car</span><span id="stateLine"></span></div>
<div class="protowrap">{scene()}</svg>
<div class="panel"><h3>LED states</h3><table id="ledTable"></table><h3>Spots</h3><div id="spotGrid"></div>
<h3>Entry LCD</h3><div id="lcdMirror" style="font-family:Consolas,monospace;font-weight:700">—</div><h3>Status</h3><div id="timers">—</div><h3>Event log</h3><ol id="log"></ol></div></div></section>
<section><h2>Wiring — 5 sheets</h2><p>Wire one sheet at a time and run its test before going on. The ESP32 header pins used on each sheet are outlined in yellow.</p>
<nav class="sheetnav"><a href="#wirelist">★ Final wire list + jumper count</a>{nav}</nav></section>
{"".join(sheet_html)}
{wirelist}
<section id="camera"><h2>Licence-plate camera (iPhone + YOLOv8)</h2>
<p><b>App to install on the iPhone: DroidCam</b> (App Store) — it streams the camera over Wi-Fi; the laptop reads it at
<code>http://&lt;iPhone IP&gt;:4747/video</code>. Alternative: <b>iVCam</b> (iPhone app + Windows client, appears as a webcam).</p>
<table><tr><th>Step</th><th>What happens</th></tr>
<tr><td>1</td><td>Car at the entry sensor → buzzer 3 s, LCD <b>"Lecture plaque / Patientez..."</b>, the ESP32 sends <code>PLATE_REQ</code> to the laptop over the <b>USB cable</b></td></tr>
<tr><td>2</td><td><b>plate_server.py</b> (laptop) grabs ~2.5 s of iPhone frames: <b>YOLOv8</b> (trained on your toy plates) finds the plate → crop → <b>EasyOCR</b> reads the two numbers (the Arabic word تونس in the middle is skipped)</td></tr>
<tr><td>3</td><td>Vote over all frames (at least 3 identical reads) → format check <code>199TU199</code> (plate <b>199 تونس 199</b>) → match against the <b>registered plates</b> (SQLite)</td></tr>
<tr><td>4</td><td>Answer sent back on the USB cable (<code>RESULT id ok plate</code>): registered → LCD <b>"Bienvenue 199TU199 / Votre place: P2"</b> and the barrier opens · otherwise LCD <b>"Plaque inconnue / Veuillez partir"</b>, barrier stays closed</td></tr>
<tr><td>5</td><td>LCD back to <b>"Approchez-vous / jusqu'a sonnerie"</b> when the barrier closes (or when the refused car leaves)</td></tr></table>
<p>Files in <b>plate_recognition/</b>: <code>capture_dataset.py</code> (take photos) → label them (Roboflow / Label Studio, class <code>plate</code>) →
<code>train_yolo.py</code> (YOLOv8n, ~100 epochs) → <code>plate_server.py --add "199 TU 199" "Sami"</code> → <code>python plate_server.py</code>. See README.md.</p>
<p>Laptop install: <code>pip install ultralytics easyocr opencv-python pyserial</code>.</p>
<p><b>Reliability:</b> YOLO trained on your own plates + clean OCR + multi-frame vote + matching against the registered list + "not sure → refused".
With a fixed iPhone, steady light and printed black-on-white plates this is close to 100 %, and an error can only refuse a car, never open for a wrong one.</p></section>
<section><h2>Pin summary</h2><table><tr><th>Part</th><th>Connection</th></tr>{ptable}</table></section>
<section><h2>LED behaviour (ESP32 and prototype)</h2><table>
<tr><th>Phase</th><th>Spot RGB LEDs</th><th>W1 entry</th><th>W2 / W3 / W4 (spots)</th><th>W5 exit</th></tr>
<tr><td>Idle</td><td>free spots blue · occupied spots green</td><td>ON</td><td>ON</td><td>ON</td></tr>
<tr><td>Car entered, spot assigned</td><td>assigned spot <b>blue flashing</b></td><td>ON</td><td>only the LED in front of the assigned spot ON</td><td>off</td></tr>
<tr><td>Car parked</td><td>that spot <b>green</b></td><td>ON</td><td colspan="2">guidance kept 3 s, then everything back ON</td></tr>
<tr><td>Car leaves its spot</td><td>that spot back to <b>blue</b></td><td>ON</td><td>ON</td><td>ON</td></tr></table></section>
<section><h2>Notes</h2><ul>
<li><b>Power:</b> 5V 2A USB-C charger on the expansion board (USB5V), <b>JUMP on 5V</b> (all V pins = 5V). The ESP32 micro-USB goes to the PC for uploads. The power block feeds the breadboard: 3.3V on top, 5V at the bottom.</li>
<li><b>Shared TRIG:</b> the 3 HC-SR04 Trig pins are joined on breadboard column 22, driven by GPIO13; the ESP32 reads one ECHO at a time. This frees GPIO14 / 26 for the P3 RGB LED and GPIO21 / 22 for the LCD.</li>
<li><b>LCD:</b> LCD 1602 on the I2C header (D21 SDA, D22 SCL).</li>
<li><b>ESP32 ↔ laptop:</b> the ESP32 stays plugged into the PC; plate requests and answers travel on that <b>USB cable</b> (no Wi-Fi setup on the ESP32). Set <code>SERIAL_PORT</code> in plate_server.py and <b>close the Serial Monitor</b> while it runs.</li>
<li><b>3.3V logic:</b> every HC-SR04 ECHO goes through a 1 kΩ / 2 kΩ divider (3 dividers: columns 3–6, 8–11, 18–21). FC-51 and buzzer on the 3.3V rail. The Sharp output (max ≈ 3.1V) goes straight to GPIO33.</li>
<li><b>Spot availability:</b> a spot is assigned only if its sensor sees no car and it is not reserved. The reservation ends when the car parks, or after 30 s. No spot available → 3 short beeps, the barrier stays closed.</li>
<li><b>GPIO15 and GPIO2</b> drive W3 and W4. They are boot pins: if an upload ever fails to connect, unplug those two LED wires during the upload.</li>
<li>Arduino IDE: board <b>ESP32 Dev Module</b>, libraries <b>ESP32Servo</b> and <b>LiquidCrystal_I2C</b>, Serial Monitor 115200.</li></ul></section>
</main><script>{js}</script></body></html>"""
for name in ("wiring-esp32.html", "wiring-arduino.html"):
    open(os.path.join(D, name), "w", encoding="utf-8").write(page)
print("ok", cnt, total, buy)
