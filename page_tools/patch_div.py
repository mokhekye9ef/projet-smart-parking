import sys
p = sys.argv[1]; t = open(p, encoding="utf-8").read()
def rep(a, b):
    global t
    if a not in t: raise SystemExit("missing: " + a[:80])
    t = t.replace(a, b)
a = t.index("def us_wiring("); b = t.index('us_wiring(s, pe, 3,')
t = t[:a] + '''def us_wiring(s, p, c, trig, echo, ct, ce):
    # 4 columns per divider: ECHO -> a(c) · 1k c(c)->c(c+2) · GPIO from a(c+2) · 2k e(c+2)->e(c+3) · jumper a(c+3)->GND rail
    s.wire(p["VCC"], DOWN, ha(c - 1, "t+"), UP, V5, k=120)
    s.wire(p["Gnd"], DOWN, ha(c + 1, "t-"), UP, GND, k=120)
    s.wire(p["Trig"], DOWN, pin(trig), LEFT, ct, k=170)
    s.wire(p["Echo"], DOWN, ha(c, "a"), UP, ce, k=120)
    resistor(s, ha(c, "c"), ha(c + 2, "c"), "1k")
    resistor(s, ha(c + 2, "e"), ha(c + 3, "e"), "2k")
    s.wire(ha(c + 3, "a"), UP, ha(c + 3, "t-"), DOWN, GND, k=10, w=3)
    s.wire(ha(c + 2, "a"), UP, pin(echo), LEFT, ce, k=200)
''' + t[b:]
rep('us_wiring(s, px, 13, "D14"', 'us_wiring(s, px, 8, "D14"')
rep('us_wiring(s, p1, 3, "D27"', 'us_wiring(s, p1, 13, "D27"')
rep('us_wiring(s, p2, 13, "D26"', 'us_wiring(s, p2, 18, "D26"')
rep('Divider (per ECHO): ECHO → column c · 1 kΩ c → c+3 · GPIO wire from c+3 · 2 kΩ c+3 → c+6 · jumper c+6 → GND rail (5V → 3.3V)',
    'Divider (per ECHO, 4 columns): ECHO → a(c) · 1 kΩ c → c+2 · GPIO wire from a(c+2) · 2 kΩ c+2 → c+3 · jumper a(c+3) → GND rail (5V → 3.3V)')
rep('col 3 → 1 kΩ → col 6 → GPIO34 (S) · 2 kΩ col 6 → col 9 → GND rail', 'col 3 → 1 kΩ → col 5 → GPIO34 (S) · 2 kΩ col 5 → col 6 → GND rail')
rep('col 13 → 1 kΩ → col 16 → GPIO35 (S) · 2 kΩ col 16 → col 19 → GND rail', 'col 8 → 1 kΩ → col 10 → GPIO35 (S) · 2 kΩ col 10 → col 11 → GND rail')
rep('col 3 → 1 kΩ → col 6 → GPIO36 VP · 2 kΩ col 6 → col 9 → GND', 'col 13 → 1 kΩ → col 15 → GPIO36 VP · 2 kΩ col 15 → col 16 → GND')
rep('col 13 → 1 kΩ → col 16 → GPIO39 VN · 2 kΩ col 16 → col 19 → GND', 'col 18 → 1 kΩ → col 20 → GPIO39 VN · 2 kΩ col 20 → col 21 → GND')
open(p, "w", encoding="utf-8").write(t)
print("patched")
