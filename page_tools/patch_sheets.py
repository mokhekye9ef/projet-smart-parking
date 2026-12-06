import sys
p = sys.argv[1]; t = open(p, encoding="utf-8").read()
def rep(a, b):
    global t
    if a not in t: raise SystemExit("missing: " + a[:70])
    t = t.replace(a, b)
a = t.index('def divider(s, c_in, c_out, color):'); b = t.index('gate(pe, 4, 8,')
new = '''def us_wiring(s, p, c, trig, echo, ct, ce):
    # c..c+6 : echo in a(c), 1k c(c)->c(c+3), GPIO from a(c+3), 2k e(c+3)->e(c+6), jumper a(c+6)->GND rail
    s.wire(p["VCC"], DOWN, ha(c - 1, "t+"), UP, V5, k=120)
    s.wire(p["Gnd"], DOWN, ha(c + 8, "t-"), UP, GND, k=120)
    s.wire(p["Trig"], DOWN, pin(trig), LEFT, ct, k=170)
    s.wire(p["Echo"], DOWN, ha(c, "a"), UP, ce, k=120)
    resistor(s, ha(c, "c"), ha(c + 3, "c"), "1k")
    resistor(s, ha(c + 3, "e"), ha(c + 6, "e"), "2k")
    s.wire(ha(c + 6, "a"), UP, ha(c + 6, "t-"), DOWN, GND, k=10, w=3)
    s.wire(ha(c + 3, "a"), UP, pin(echo), LEFT, ce, k=200)
'''
t = t[:a] + new + t[b:]
rep('gate(pe, 4, 8, "D13", "D34", "#2563eb", "#7c3aed", "entry")', 'us_wiring(s, pe, 3, "D13", "D34", "#2563eb", "#7c3aed")')
rep('gate(px, 13, 17, "D14", "D35", "#0891b2", "#9333ea", "exit")', 'us_wiring(s, px, 13, "D14", "D35", "#0891b2", "#9333ea")')
rep('px = hcsr04(s, 60, 330, "HC-SR04 EXIT")', 'px = hcsr04(s, 260, 120, "HC-SR04 EXIT")')
rep('pe = hcsr04(s, 60, 120, "HC-SR04 ENTRY")', 'pe = hcsr04(s, 40, 120, "HC-SR04 ENTRY")')
a = t.index('def spot_us('); b = t.index('spot_us(p1, 4, 8,')
t = t[:a] + t[b:]
rep('spot_us(p1, 4, 8, "D27", "VP", "#0ea5e9", "#6366f1")', 'us_wiring(s, p1, 3, "D27", "VP", "#0ea5e9", "#6366f1")')
rep('spot_us(p2, 13, 17, "D26", "VN", "#14b8a6", "#8b5cf6")', 'us_wiring(s, p2, 13, "D26", "VN", "#14b8a6", "#8b5cf6")')
rep('p1 = hcsr04(s, 40, 100, "S1 · HC-SR04")', 'p1 = hcsr04(s, 30, 110, "S1 · HC-SR04")')
rep('p2 = hcsr04(s, 230, 100, "S2 · HC-SR04")', 'p2 = hcsr04(s, 200, 110, "S2 · HC-SR04")')
rep('p3 = fc51(s, 60, 330, "S3 · FC-51")', 'p3 = fc51(s, 400, 300, "S3 · FC-51")')
rep('p4 = ky033(s, 260, 330, "S4 · KY-033")', 'p4 = ky033(s, 395, 420, "S4 · KY-033")')
rep('ha(3, "b+"), UP, V33, k=200)', 'ha(22, "b+"), UP, V33, k=200)')
rep('ha(5, "b-"), UP, GND, k=220)', 'ha(23, "b-"), UP, GND, k=220)')
rep('ha(21, "b+"), UP, V33, k=220)', 'ha(20, "b+"), UP, V33, k=220)')
rep('ha(23, "b-"), UP, GND, k=240)', 'ha(21, "b-"), UP, GND, k=240)')
rep('s.label(470, 250, "S1 TRIG', 's.label(400, 270, "S1 TRIG')
rep('s.label(470, 470, "S3 OUT', 's.label(420, 520, "S3 OUT')
rep('s.label(330, 610, "ECHO → 1k → GPIO34", "#7c3aed"); s.label(330, 640, "ECHO → 1k → GPIO35", "#9333ea")',
    's.label(420, 560, "ECHO → 1k → GPIO34", "#7c3aed"); s.label(420, 590, "ECHO → 1k → GPIO35", "#9333ea")')
rep('s.label(470, 440, "TRIG → GPIO14", "#0891b2")', 's.label(470, 330, "TRIG → GPIO14", "#0891b2")')
rep('Divider: ECHO into its column · 1 kΩ to the next column · 2 kΩ from there to GND · wire from there to the GPIO (5V → 3.3V)',
    'Divider (per ECHO): ECHO → column c · 1 kΩ c → c+3 · GPIO wire from c+3 · 2 kΩ c+3 → c+6 · jumper c+6 → GND rail (5V → 3.3V)')
rep('A col 4 → 1 kΩ → col 8 → GPIO34 (S) · 2 kΩ col 8 → GND rail', 'A col 3 → 1 kΩ → col 6 → GPIO34 (S) · 2 kΩ col 6 → col 9 → GND rail')
rep('A col 13 → 1 kΩ → col 17 → GPIO35 (S) · 2 kΩ col 17 → GND rail', 'A col 13 → 1 kΩ → col 16 → GPIO35 (S) · 2 kΩ col 16 → col 19 → GND rail')
rep('A col 4 → 1 kΩ → col 8 → GPIO36 VP · 2 kΩ col 8 → GND', 'A col 3 → 1 kΩ → col 6 → GPIO36 VP · 2 kΩ col 6 → col 9 → GND')
rep('A col 13 → 1 kΩ → col 17 → GPIO39 VN · 2 kΩ col 17 → GND', 'A col 13 → 1 kΩ → col 16 → GPIO39 VN · 2 kΩ col 16 → col 19 → GND')
open(p, "w", encoding="utf-8").write(t)
print("patched")
