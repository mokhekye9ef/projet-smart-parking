import sys
page = sys.argv[1]
# (group, from, to, type)  type: MF = male-female, FF = female-female, MM = male-male
# Ends: expansion-board header pin = male pin -> wire end F · module pin (HC-SR04, FC-51, KY-033, HW-508) = male -> F
#       breadboard hole = female -> wire end M · servo plug = female socket -> M
W = [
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
 ("3 · S4 Sharp IR", "red (VCC)", "D33 header V (5V)", "FF"),
 ("3 · S4 Sharp IR", "black (GND)", "D33 header G", "FF"),
 ("3 · S4 Sharp IR", "yellow (Vo)", "D33 header S (GPIO33, analog)", "FF"),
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

NAME = {"MF": "Male–Female", "FF": "Female–Female", "MM": "Male–Male"}
cnt = {k: sum(1 for w in W if w[3] == k) for k in NAME}
rows = "".join(f"<tr><td><input type=checkbox></td><td>{i}</td><td>{g}</td><td>{a}</td><td><b>{b}</b></td><td><span class='jt {t}'>{NAME[t]}</span></td></tr>"
               for i, (g, a, b, t) in enumerate(W, 1))
buy = {"MF": cnt["MF"] + 8, "FF": cnt["FF"] + 3, "MM": cnt["MM"] + 4 + 6}
section = f"""<section id="wirelist"><h2>Final wiring list and jumper wires needed</h2>
<p>All {len(W)} wires of the project, in assembly order. The wire type follows the connectors at both ends:
<b>breadboard holes</b> are female (they take a <b>male</b> wire end) · <b>expansion-board header pins</b> and the pins of the
<b>HC-SR04, FC-51 and HW-508</b> modules are male (the Sharp IR has bare wire ends: crimp a female Dupont or twist them into a female jumper) (they take a <b>female</b> wire end).</p>
<table class="tot"><tr><th>Jumper type</th><th>Used in the project</th><th>Recommended to have (spares)</th><th>Used for</th></tr>
<tr><td><span class="jt MF">Male–Female</span></td><td><b>{cnt['MF']}</b></td><td><b>{buy['MF']}</b></td><td>module pins → breadboard, header / power pins → breadboard</td></tr>
<tr><td><span class="jt FF">Female–Female</span></td><td><b>{cnt['FF']}</b></td><td><b>{buy['FF']}</b></td><td>module pins → ESP32 header (HC-SR04 VCC/Trig/Gnd, FC-51 OUT, buzzer S, Sharp wires)</td></tr>
<tr><td><span class="jt MM">Male–Male</span></td><td><b>{cnt['MM']}</b></td><td><b>{buy['MM']}</b></td><td>inside the breadboard (divider GND, LED cathodes, W1, W4 → W5)</td></tr>
<tr><td><b>Total</b></td><td><b>{len(W)}</b></td><td><b>{sum(buy.values())}</b></td><td>+4 Male–Male extra only if your breadboard rails are split in the middle</td></tr></table>
<p>Lengths: <b>20 cm</b> is fine on the bench; use <b>30 cm</b> for the sensors, servos and buzzer when they are mounted on the parking model.
The two servos plug straight onto their G-V-S headers (D18, D19) and need no jumper. Resistors and LEDs go straight into the breadboard.</p>
<table><tr><th></th><th>#</th><th>Group</th><th>From</th><th>To</th><th>Jumper</th></tr>{rows}</table></section>"""
t = open(page, encoding="utf-8").read()
if '<section id="wirelist">' in t:
    a = t.index('<section id="wirelist">'); b = t.index("</section>", a) + 10
    t = t[:a] + t[b:]
a = t.index("<section><h2>Complete pin-by-pin table")
t = t[:a] + section + t[a:]
css = ".jt{display:inline-block;padding:2px 8px;border-radius:999px;font-size:12px;font-weight:800}.jt.MF{background:#dbeafe;color:#1e40af}.jt.FF{background:#fce7f3;color:#9d174d}.jt.MM{background:#dcfce7;color:#166534}.tot td,.tot th{font-size:14px}"
if ".jt{" not in t:
    t = t.replace("</style>", css + "</style>", 1)
t = t.replace('<nav class="sheetnav">', '<nav class="sheetnav"><a href="#wirelist">★ Final wire list + jumper count</a>', 1) if "#wirelist" not in t else t
open(page, "w", encoding="utf-8").write(t)
print(cnt, buy, len(W))
