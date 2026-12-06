import sys
src, dst = sys.argv[1], sys.argv[2]
t = open(src, encoding="utf-8").read()

a = t.index("# ======================= 3. SPOT SENSORS"); b = t.index("# ======================= 4. SERVOS")
t = t[:a] + '''# ======================= 3. SPOT SENSORS =======================
used = {("D26", "S"), ("D26", "V"), ("D26", "G"), ("VN", "S"), ("D32", "S"), ("D33", "S"), ("D33", "V"), ("D33", "G")}
s = base(used)
p1 = hcsr04(s, 60, 110, "P1 · HC-SR04")
us_wiring(s, p1, 13, "D26", "VN", "#14b8a6", "#8b5cf6")
p2 = fc51(s, 390, 330, "P2 · FC-51"); p3 = sharp(s, 360, 450, "P3 · Sharp GP2Y0A21")
s.wire(p2["VCC"], DOWN, ha(40, "t+"), UP, V33, k=200)
s.wire(p2["GND"], DOWN, ha(41, "t-"), UP, GND, k=220)
s.wire(p2["OUT"], DOWN, pin("D32"), LEFT, "#0d9488", k=120)
s.wire(p3["red"], UP, pin("D33", "V"), LEFT, V5, k=110)
s.wire(p3["black"], UP, pin("D33", "G"), LEFT, GND, k=130)
s.wire(p3["yellow"], UP, pin("D33", "S"), LEFT, "#ca8a04", k=90)
s.label(300, 300, "P1: VCC, Trig, Gnd → header D26 · Echo → divider (cols 13–16) → GPIO39 (VN)", "#14b8a6")
s.label(440, 600, "P2 FC-51 on 3.3V rail, OUT → GPIO32 · P3 Sharp on header D33: red V, black G, yellow S", "#0d9488")
rows3 = [("P1 HC-SR04 VCC / Trig / Gnd", "D26 header V / S / G"), ("P1 Echo", "a13 · 1 kΩ c13→c15 · 2 kΩ e15→e16 · jumper a16→GND · a15 → GPIO39 (VN) S"),
         ("P2 FC-51 VCC / GND / OUT", "top + rail (3.3V) / top − rail / GPIO32 header S"), ("P3 Sharp red / black / yellow", "D33 header V (5V) / G / S (analog)")]
sheets.append(("spots", "3 · Spot sensors (P1, P2, P3)", "P1: HC-SR04 on header D26 with an ECHO divider · P2 FC-51 on the 3.3V rail · P3 Sharp IR on header D33 (5V, analog)", s, rows3))

''' + t[b:]

a = t.index("# ======================= 5. LEDs"); b = t.index("for sid, title, sub, sh, rows in sheets:")
t = t[:a] + '''# ======================= 5. LEDs =======================
used = {(p, "S") for p in ("D4", "D16", "D17", "D5", "D21", "D22", "D23", "D2", "D15")} | {("D27", "S")}
s = base(used)
RGBC = [24, 29, 34]                  # legs R, -, G, B at c..c+3 (row h)
WC = [40, 42, 44, 46, 48]            # W1..W5 anode a, cathode a+1 (row h)
def led_rgb(c, name):
    resistor(s, ha(c + 2, "e"), ha(c + 2, "f"))
    resistor(s, ha(c + 3, "d"), ha(c + 3, "g"))
    x = AX0 + 18 * (c + 1.5); y = RY["h"]
    s.add(f'<ellipse cx="{x}" cy="{y}" rx="36" ry="12" fill="#f8fafc" fill-opacity=".9" stroke="#64748b" stroke-width="2"/>')
    for i, col in enumerate(["#dc2626", GND, "#16a34a", "#2563eb"]):
        s.circle(AX0 + 18 * (c + i), y, 3.5, col)
    s.text(x, y + 30, name, 11, "middle", "#1e3a8a", "800")
    s.wire(ha(c + 1, "j"), DOWN, ha(c + 1, "b-"), UP, GND, k=14, w=3)
def led_white(a, name):
    resistor(s, ha(a, "e"), ha(a, "f"))
    x = AX0 + 18 * (a + 0.5); y = RY["h"]
    s.add(f'<ellipse cx="{x}" cy="{y}" rx="15" ry="10" fill="#fefce8" stroke="#a16207" stroke-width="2"/>')
    s.circle(AX0 + 18 * a, y, 3, "#a16207"); s.circle(AX0 + 18 * (a + 1), y, 3, GND)
    s.text(x, y + 30, name, 11, "middle", "#713f12", "800")
    s.wire(ha(a + 1, "j"), DOWN, ha(a + 1, "b-"), UP, GND, k=14, w=3)
for k, c in enumerate(RGBC): led_rgb(c, f"P{k+1} RGB")
for k, a in enumerate(WC): led_white(a, ["W1", "W2", "W3", "W4", "W5"][k])
links = [("D4", (RGBC[0] + 3, "a"), "#2563eb"), ("D16", (RGBC[0] + 2, "a"), "#16a34a"),
         ("D17", (RGBC[1] + 3, "a"), "#1d4ed8"), ("D5", (RGBC[1] + 2, "a"), "#15803d"),
         ("D21", (RGBC[2] + 3, "a"), "#3b82f6"), ("D22", (RGBC[2] + 2, "a"), "#22c55e"),
         ("D23", (WC[1], "a"), "#64748b"), ("D2", (WC[4], "a"), "#78716c"), ("D15", (WC[3], "a"), "#57534e")]
for p, (c, r), col in links:
    s.wire(pin(p), RIGHT, ha(c, r), UP, col, k=140)
s.wire(pin("D27"), LEFT, ha(WC[2], "a"), UP, "#475569", k=260)
s.wire(ha(57, "b+"), UP, ha(WC[0], "a"), UP, V5, k=150, w=3)          # W1: 5V into its top strip, then 220 ohm
s.label(1150, 680, "RGB: GPIO4/16 → P1 blue/green · GPIO17/5 → P2 · GPIO21/22 → P3", "#1d4ed8")
s.label(1150, 708, "White: GPIO23 → W2 · GPIO27 → W3 · GPIO15 → W4 · GPIO2 → W5 · W1 → 5V rail", "#475569")
s.label(1150, 736, "Resistors: 100 Ω (or 2 × 220 Ω in parallel) on GPIO LEDs · 220 Ω on W1 (5V)", "#a16207")
rows5 = [("P1 RGB blue / green", "GPIO4 → a27 (B) / GPIO16 → a26 (G) → 100 Ω each"),
         ("P2 RGB blue / green", "GPIO17 → a32 (B) / GPIO5 → a31 (G) → 100 Ω each"),
         ("P3 RGB blue / green", "GPIO21 → a37 (B) / GPIO22 → a36 (G) → 100 Ω each"),
         ("W1 entrance", "bottom + rail (5V, col 57) → a40 → 220 Ω — always ON"),
         ("W2 / W3 / W4 (in front of P1 / P2 / P3)", "GPIO23 → a42 / GPIO27 → a44 / GPIO15 → a46 → 100 Ω"),
         ("W5 exit", "GPIO2 → a48 → 100 Ω"),
         ("All LED − legs", "j-row jumper → bottom GND rail (RGB: longest leg)")]
sheets.append(("leds", "5 · Spot RGB LEDs and white path LEDs", "3 RGB LEDs use their blue AND green legs (blue = free, flashing blue = assigned, green = parked) · 5 white path LEDs", s, rows5))

''' + t[b:]
t = t.replace("columns 3–21: ECHO dividers · columns 24–53: LEDs", "columns 3–16: ECHO dividers · columns 24–49: LEDs")
open(dst, "w", encoding="utf-8").write(t)
print("ok")
