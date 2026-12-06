import sys
p = sys.argv[1]; t = open(p, encoding="utf-8").read()
def rep(a, b, cnt=1):
    global t
    if a not in t: raise SystemExit("missing: " + a[:80])
    t = t.replace(a, b, cnt)

# one long breadboard
rep("AX0, NA = 30, 26      # breadboard A: x = AX0 + 18*c", "AX0, NA = 40, 63      # the breadboard (830 points): x = AX0 + 18*c")
rep("def hb(c, r): return (BX0 + 18 * c, RY[r])", "def hb(c, r): return ha(c, r)")
rep('''    if bb_a:
        breadboard(s, AX0, NA, ("+5V", "+3.3V")); mb102(s)
        s.text(AX0, 952, "Breadboard A — top rails 5V / GND, bottom rails 3.3V / GND (MB102 jumpers: 5V top, 3.3V bottom)", 11, "start", "#475569")
    if bb_b:
        breadboard(s, BX0, NB, ("+5V", "+5V"))
        s.text(BX0, 952, "Breadboard B — rails fed from breadboard A (5V + GND)", 11, "start", "#475569")''',
'''    breadboard(s, AX0, NA, ("+5V", "+3.3V")); mb102(s)
    s.text(AX0, 952, "Breadboard (830 points, 63 columns) — top rails 5V / GND · bottom rails 3.3V / GND · MB102 at the right end (jumpers: 5V top, 3.3V bottom) · columns 3–21: ECHO dividers · columns 24–53: LEDs", 11, "start", "#475569")''')

# power sheet: no A->B links, adapter on the right
rep('''s.wire(ha(24, "t+"), UP, hb(2, "t+"), UP, V5, k=120)
s.wire(ha(24, "t-"), UP, hb(3, "t-"), UP, GND, k=150)
s.wire(hb(1, "t-"), DOWN, hb(1, "b-"), UP, GND, k=40)
s.wire(hb(32, "t+"), DOWN, hb(32, "b+"), UP, V5, k=40)
s.label(930, 600, "5V + GND jumpers A → B", V5)
s.label(BX0 + 40, 812, "rail link", GND)''',
'''s.wire(ha(58, "t-"), DOWN, ha(58, "b-"), UP, GND, k=40)
s.label(1080, 812, "GND top ↔ GND bottom", GND)''')
rep('s.rect(80, 520, 190, 60, "#f1f5f9", "#334155", rx=8)\ns.text(175, 546, "5V 2A USB adapter"', 's.rect(1300, 520, 190, 60, "#f1f5f9", "#334155", rx=8)\ns.text(1395, 546, "5V 2A USB adapter"')
rep('s.text(175, 564, "→ MB102 USB socket"', 's.text(1395, 564, "→ MB102 USB socket"')
rep('s.add(f\'<path d="M270,550 C 400,560 520,640 {AX0+18*NA+42},666" fill="none" stroke="#111" stroke-width="6"/>\')',
    's.add(f\'<path d="M1395,580 C 1395,630 {AX0+18*NA+42},620 {AX0+18*NA+42},666" fill="none" stroke="#111" stroke-width="6"/>\')')
rep('s.wire((gx, gy), DOWN, ha(22, "t-"), UP, GND, k=90)', 's.wire((gx, gy), DOWN, ha(30, "t-"), UP, GND, k=90)')
rep('''("ESP32 GND (G pin, GND row)", "Breadboard A top GND rail"), ("Breadboard A top + / − rails", "Breadboard B top + / − rails"),
         ("Breadboard B top − / + rails", "Breadboard B bottom − / + rails")]''',
'''("ESP32 GND (G pin, GND row)", "Breadboard top GND rail"), ("Breadboard top GND rail (col 58)", "Breadboard bottom GND rail (jumper)")]''')
rep("One MB102 feeds everything: 5V and 3.3V rails; the ESP32 is powered by USB and shares GND",
    "One breadboard + one MB102: 5V rail on top, 3.3V rail at the bottom · the ESP32 is powered by USB and shares GND")

# sheet 2/3 wording
t = t.replace("A top + rail (5V) / A top − rail", "top + rail (5V) / top − rail").replace("A top + (5V) / A top −", "top + (5V) / top −")
t = t.replace("A bottom + (3.3V) / A bottom −", "bottom + (3.3V) / bottom −")
t = t.replace('"A col ', '"col ')

# servos + buzzer
for old, new in (('hb(6, "t+")', 'ha(56, "t+")'), ('hb(8, "t-")', 'ha(57, "t-")'), ('hb(18, "t+")', 'ha(59, "t+")'), ('hb(20, "t-")', 'ha(60, "t-")')):
    rep(old, new)
rep('"orange → GPIO18 / GPIO19 · red → 5V · brown → GND (breadboard B)"', '"orange → GPIO18 / GPIO19 · red → 5V rail · brown → GND rail"')
rep('("Entry servo orange / red / brown", "GPIO18 (S) / B top + (5V) / B top −"), ("Exit servo orange / red / brown", "GPIO19 (S) / B top + (5V) / B top −")',
    '("Entry servo orange / red / brown", "GPIO18 (S) / top + rail (5V) / top − rail"), ("Exit servo orange / red / brown", "GPIO19 (S) / top + rail (5V) / top − rail")')
t = t.replace('"GPIO25 (S) / bottom + (3.3V) / bottom −"', '"GPIO25 (S) / bottom + rail (3.3V) / bottom − rail"')

# LEDs on the same breadboard
rep("RGBC = [2, 7, 12, 17]", "RGBC = [24, 29, 34, 39]")
rep("WC = [22, 24, 26, 28, 30]", "WC = [44, 46, 48, 50, 52]")
rep("x = BX0 + 18 * (c + 1.5); y = RY[\"h\"]", "x = AX0 + 18 * (c + 1.5); y = RY[\"h\"]")
rep("s.circle(BX0 + 18 * (c + i), y, 3.5, col)", "s.circle(AX0 + 18 * (c + i), y, 3.5, col)")
rep("x = BX0 + 18 * (a + 0.5); y = RY[\"h\"]", "x = AX0 + 18 * (a + 0.5); y = RY[\"h\"]")
rep("s.circle(BX0 + 18 * a, y, 3, \"#a16207\"); s.circle(BX0 + 18 * (a + 1), y, 3, GND)", "s.circle(AX0 + 18 * a, y, 3, \"#a16207\"); s.circle(AX0 + 18 * (a + 1), y, 3, GND)")
rep('s.label(1180, 640, "GPIO4', 's.label(1110, 640, "GPIO4')
rep('s.text(BX0, 985, "Every LED', 's.text(AX0, 985, "Every LED')
rep('("W1 entrance", "B top + rail (5V) → 220 Ω — always ON")', '("W1 entrance", "top + rail (5V) → 220 Ω — always ON")')
rep('("All LED − legs", "B bottom GND rail")', '("All LED − legs", "bottom GND rail")')
rep('"LEDs on breadboard B · every channel has its own 220 Ω resistor"', '"LEDs on columns 24–53 of the breadboard · every channel has its own 220 Ω resistor"')
open(p, "w", encoding="utf-8").write(t)
print("patched")
