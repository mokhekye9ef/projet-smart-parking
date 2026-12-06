import sys, os
OUTDIR = sys.argv[1]
FONT = "Segoe UI, Arial, sans-serif"
V5, V33, GND = "#e11d48", "#f97316", "#111827"
W, H = 1560, 920

class Sheet:
    def __init__(self):
        self.o = []; self.wires = []; self.top = []
    def add(self, s): self.o.append(s)
    def text(self, x, y, s, size=12, anchor="start", color="#111827", weight="700", rot=None, layer=None):
        tr = f' transform="rotate({rot} {x} {y})"' if rot is not None else ""
        (layer if layer is not None else self.o).append(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" fill="{color}" font-weight="{weight}"{tr}>{s}</text>')
    def rect(self, x, y, w, h, fill, stroke="none", rx=6, sw=2, extra=""):
        self.add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" {extra}/>')
    def circle(self, x, y, r, fill, stroke="none", sw=1):
        self.add(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')
    def wire(self, p0, d0, p1, d1, color, label=None, k=70, w=4):
        """smooth jumper wire: p0 leaves in direction d0, p1 is entered from direction d1"""
        c1 = (p0[0] + d0[0] * k, p0[1] + d0[1] * k)
        c2 = (p1[0] + d1[0] * k, p1[1] + d1[1] * k)
        d = f"M{p0[0]},{p0[1]} C{c1[0]},{c1[1]} {c2[0]},{c2[1]} {p1[0]},{p1[1]}"
        self.wires.append(f'<path d="{d}" fill="none" stroke="#ffffff" stroke-width="{w+4}" stroke-linecap="round"/>'
                          f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{w}" stroke-linecap="round"/>'
                          f'<circle cx="{p0[0]}" cy="{p0[1]}" r="4.5" fill="{color}" stroke="#fff" stroke-width="1.5"/>'
                          f'<circle cx="{p1[0]}" cy="{p1[1]}" r="4.5" fill="{color}" stroke="#fff" stroke-width="1.5"/>')
        if label:
            lx, ly = label
            self.text(lx, ly, label_text(color, label), 11, "middle", color, "800", layer=self.top) if False else None
    def label(self, x, y, s, color, anchor="middle"):
        self.top.append(f'<rect x="{x - (len(s)*3.4 + 6) if anchor=="middle" else x - 3}" y="{y-12}" width="{len(s)*6.8 + 12}" height="17" rx="8" fill="#ffffff" stroke="{color}" stroke-width="1.5"/>')
        self.text(x if anchor == "middle" else x + 3, y + 1, s, 11, anchor, color, "800", layer=self.top)
    def svg(self, title, subtitle):
        head = (f'<rect width="{W}" height="{H}" fill="#ffffff"/>'
                f'<text x="30" y="34" font-size="20" font-weight="800" fill="#111827">{title}</text>'
                f'<text x="30" y="56" font-size="13" font-weight="600" fill="#64748b">{subtitle}</text>')
        return (f'<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" font-family="{FONT}">' + head +
                "".join(self.o) + "".join(self.wires) + "".join(self.top) + "</svg>")

# ======================= common drawings =======================
BX, BY = 590, 80                      # expansion board origin
ROWS_L = ["EN", "VP", "VN", "D34", "D35", "D32", "D33", "D25", "D26", "D27", "D14", "D12", "D13", "GND", "VIN"]
ROWS_R = ["D23", "D22", "TX0", "RX0", "D21", "D19", "D18", "D5", "D17", "D16", "D4", "D2", "D15", "GND", "3V3"]
def rowy(i): return BY + 70 + 30 * i
L_S, L_V, L_G = BX + 22, BX + 42, BX + 62
R_G, R_V, R_S = BX + 238, BX + 258, BX + 278
def pin(name, kind="S"):
    if name in ROWS_L:
        return ({"S": L_S, "V": L_V, "G": L_G}[kind], rowy(ROWS_L.index(name)))
    return ({"S": R_S, "V": R_V, "G": R_G}[kind], rowy(ROWS_R.index(name)))

def board(s, used):
    s.rect(BX, BY, 300, 560, "#111111", "#000", rx=10)
    for x in (BX + 14, BX + 286):
        s.circle(x, BY + 14, 7, "#d4d4d8"); s.circle(x, BY + 546, 7, "#d4d4d8")
    # ESP32 devkit
    s.rect(BX + 92, BY + 18, 116, 520, "#1f2937", "#0b0f19", rx=6)
    s.rect(BX + 104, BY + 26, 92, 28, "#27272a", rx=3)                       # antenna
    s.add(f'<path d="M{BX+110},{BY+44} h10 v-10 h10 v10 h10 v-10 h10 v10 h10 v-10 h10 v10" fill="none" stroke="#d4af37" stroke-width="2"/>')
    s.rect(BX + 104, BY + 60, 92, 92, "#cbd5e1", "#94a3b8", rx=4)
    s.text(BX + 150, BY + 104, "ESP-32", 14, "middle", "#475569", "800")
    s.text(BX + 150, BY + 122, "WROOM", 9, "middle", "#64748b", "700")
    s.rect(BX + 130, BY + 500, 40, 26, "#9ca3af", "#6b7280", rx=3)            # micro USB
    s.text(BX + 150, BY + 494, "USB → PC", 9, "middle", "#93c5fd", "800")
    s.rect(BX + 100, BY + 470, 18, 14, "#e5e7eb", rx=2); s.text(BX + 109, BY + 466, "EN", 8, "middle", "#e5e7eb")
    s.rect(BX + 182, BY + 470, 18, 14, "#e5e7eb", rx=2); s.text(BX + 191, BY + 466, "BOOT", 8, "middle", "#e5e7eb")
    # expansion board power
    s.rect(BX + 230, BY + 520, 50, 34, "#0a0a0a", "#52525b", rx=4); s.text(BX + 255, BY + 516, "DC 6.5–16V", 8, "middle", "#a1a1aa")
    s.rect(BX + 22, BY + 524, 36, 22, "#9ca3af", rx=4); s.text(BX + 40, BY + 518, "USB-C 5V", 8, "middle", "#a1a1aa")
    for x, t in ((L_S, "S"), (L_V, "V"), (L_G, "G"), (R_G, "G"), (R_V, "V"), (R_S, "S")):
        s.text(x, BY + 50, t, 10, "middle", "#e5e7eb", "800")
    col = {"S": "#facc15", "V": "#dc2626", "G": "#52525b"}
    for i, n in enumerate(ROWS_L):
        y = rowy(i)
        for x, k in ((L_S, "S"), (L_V, "V"), (L_G, "G")):
            hot = (n, k) in used
            s.rect(x - 6, y - 6, 12, 12, col[k] if hot else "#3f3f46", "#fde047" if hot else "#18181b", rx=2, sw=2 if hot else 1)
        s.text(BX + 98, y + 4, n, 10, "start", "#ffffff" if any(u[0] == n for u in used) else "#a1a1aa", "800")
    for i, n in enumerate(ROWS_R):
        y = rowy(i)
        for x, k in ((R_G, "G"), (R_V, "V"), (R_S, "S")):
            hot = (n, k) in used
            s.rect(x - 6, y - 6, 12, 12, col[k] if hot else "#3f3f46", "#fde047" if hot else "#18181b", rx=2, sw=2 if hot else 1)
        s.text(BX + 202, y + 4, n, 10, "end", "#ffffff" if any(u[0] == n for u in used) else "#a1a1aa", "800")

# breadboards: A (left, sensors + power + dividers), B (right, LEDs + servos power)
RY = {"t+": 676, "t-": 694, "a": 724, "b": 740, "c": 756, "d": 772, "e": 788, "f": 818, "g": 834, "h": 850, "i": 866, "j": 882, "b+": 906, "b-": 922}
AX0, NA = 40, 63      # the breadboard (830 points): x = AX0 + 18*c
BX0, NB = 930, 32     # breadboard B
def ha(c, r): return (AX0 + 18 * c, RY[r])
def hb(c, r): return ha(c, r)

def breadboard(s, x0, ncol, labels):
    w = 18 * (ncol + 1) + 10
    s.rect(x0 - 4, 660, w, 280, "#f5f5f4", "#d6d3d1", rx=10)
    s.rect(x0 - 4, 799, w, 8, "#e7e5e4", rx=0, sw=0)
    for r, c in (("t+", V5 if labels[0] == "+5V" else V33), ("t-", "#2563eb"), ("b+", V5 if labels[1] == "+5V" else V33), ("b-", "#2563eb")):
        y = RY[r] + (-9 if "+" in r else 9)
        s.add(f'<line x1="{x0+10}" y1="{y}" x2="{x0 + 18*ncol + 4}" y2="{y}" stroke="{c}" stroke-width="2"/>')
    for c in range(1, ncol + 1):
        for r, y in RY.items():
            s.rect(x0 + 18 * c - 3, y - 3, 6, 6, "#a8a29e", rx=1, sw=0)
        if c == 1 or c % 5 == 0:
            s.text(x0 + 18 * c, 715, str(c), 8, "middle", "#78716c")
    s.text(x0 + 2, RY["t+"] + 4, labels[0], 10, "end", V5 if labels[0] == "+5V" else V33, "800")
    s.text(x0 + 2, RY["t-"] + 4, "GND", 10, "end", "#2563eb", "800")
    s.text(x0 + 2, RY["b+"] + 4, labels[1], 10, "end", V5 if labels[1] == "+5V" else V33, "800")
    s.text(x0 + 2, RY["b-"] + 4, "GND", 10, "end", "#2563eb", "800")

def mb102(s):
    x = AX0 + 18 * NA - 10
    s.rect(x, 664, 56, 268, "#1f2937", "#0f172a", rx=6)
    s.text(x + 30, 800, "MB102", 12, "middle", "#f9fafb", "800", rot=90)
    s.text(x + 14, 735, "5V", 10, "middle", "#fca5a5", "800"); s.text(x + 14, 870, "3.3V", 9, "middle", "#fdba74", "800")
    s.rect(x + 34, 920, 18, 14, "#9ca3af", rx=2)

def resistor(s, p0, p1, label=None, color="#a16207"):
    (x0, y0), (x1, y1) = p0, p1
    s.add(f'<line x1="{x0}" y1="{y0}" x2="{x1}" y2="{y1}" stroke="#9ca3af" stroke-width="2.2"/>')
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    horiz = abs(x1 - x0) >= abs(y1 - y0)
    if horiz:
        s.rect(mx - 15, my - 6, 30, 12, "#e9d5a7", color, rx=5, sw=1.2)
        for i, bc in enumerate(["#7c2d12", "#111827", "#dc2626"]):
            s.rect(mx - 10 + 7 * i, my - 6, 3, 12, bc, rx=0, sw=0)
        if label: s.text(mx, my - 10, label, 10, "middle", "#713f12", "800")
    else:
        s.rect(mx - 6, my - 13, 12, 26, "#e9d5a7", color, rx=5, sw=1.2)
        if label: s.text(mx + 10, my + 4, label, 10, "start", "#713f12", "800")
    s.circle(x0, y0, 3, "#6b7280"); s.circle(x1, y1, 3, "#6b7280")

def hcsr04(s, x, y, title):
    s.rect(x, y, 150, 68, "#1d4ed8", "#1e3a8a", rx=5)
    for cx in (x + 36, x + 114):
        s.circle(cx, y + 32, 24, "#d1d5db", "#6b7280", 2); s.circle(cx, y + 32, 15, "#374151")
    pins = {}
    for i, nm in enumerate(["VCC", "Trig", "Echo", "Gnd"]):
        px = x + 45 + 20 * i
        s.rect(px - 3, y + 68, 6, 12, "#d4af37", rx=1, sw=0)
        s.text(px, y + 62, nm, 7, "middle", "#e0f2fe", "800")
        pins[nm] = (px, y + 80)
    s.text(x + 75, y - 8, title, 12, "middle", "#1e3a8a", "800")
    return pins

def fc51(s, x, y, title):
    s.rect(x, y, 120, 44, "#1d4ed8", "#1e3a8a", rx=5)
    s.circle(x + 102, y + 14, 8, "#e5e7eb", "#9ca3af"); s.circle(x + 102, y + 32, 8, "#111827")
    s.rect(x + 50, y + 10, 22, 22, "#2563eb", "#93c5fd", rx=2)
    pins = {}
    for i, nm in enumerate(["VCC", "GND", "OUT"]):
        px = x + 16 + 14 * i
        s.rect(px - 3, y + 44, 6, 12, "#d4af37", rx=1, sw=0)
        s.text(px, y + 40, nm, 6.5, "middle", "#e0f2fe", "800")
        pins[nm] = (px, y + 56)
    s.text(x + 60, y - 8, title, 12, "middle", "#1e3a8a", "800")
    return pins

def ky033(s, x, y, title):
    s.rect(x, y, 130, 36, "#18181b", "#09090b", rx=4)
    s.circle(x + 110, y + 12, 6, "#2563eb"); s.circle(x + 110, y + 25, 6, "#111827", "#52525b")
    s.circle(x + 70, y + 18, 9, "#f8fafc", "#2563eb", 2)
    pins = {}
    for i, nm in enumerate(["S", "V+", "G"]):
        px = x + 16 + 14 * i
        s.rect(px - 3, y + 36, 6, 12, "#d4af37", rx=1, sw=0)
        s.text(px, y + 31, nm, 7, "middle", "#fafafa", "800")
        pins[nm] = (px, y + 48)
    s.text(x + 65, y - 8, title, 12, "middle", "#18181b", "800")
    return pins

def buzzer(s, x, y, title):
    s.rect(x, y, 80, 46, "#18181b", "#09090b", rx=4)
    s.circle(x + 50, y + 22, 16, "#0a0a0a", "#52525b"); s.circle(x + 50, y + 22, 4, "#52525b")
    pins = {}
    for i, nm in enumerate(["S", "+", "−"]):
        px = x + 14 + 0 * i
        py = y + 10 + 13 * i
        s.rect(x - 12, py - 3, 12, 6, "#d4af37", rx=1, sw=0)
        s.text(x + 8, py + 4, nm, 8, "start", "#fafafa", "800")
        pins[nm] = (x - 12, py)
    s.text(x + 40, y - 8, title, 12, "middle", "#18181b", "800")
    return pins

def servo(s, x, y, title):
    s.rect(x, y, 96, 46, "#2563eb", "#1e3a8a", rx=5)
    s.rect(x - 12, y + 14, 120, 18, "#1d4ed8", rx=4)
    s.circle(x + 70, y + 23, 13, "#f8fafc"); s.rect(x + 64, y - 6, 12, 58, "#f8fafc", rx=5, sw=0)
    s.text(x + 30, y + 27, "SG90", 10, "middle", "#e0f2fe", "800")
    pins = {}
    for i, (nm, c) in enumerate((("brown", "#7c2d12"), ("red", "#dc2626"), ("orange", "#f59e0b"))):
        pins[nm] = (x + 14 + 12 * i, y + 80)
        s.add(f'<path d="M{x + 14 + 12*i},{y+46} V{y+80}" stroke="{c}" stroke-width="3.5"/>')
    s.rect(x + 6, y + 74, 40, 12, "#111827", rx=2)
    s.text(x + 48, y - 10, title, 12, "middle", "#1e3a8a", "800")
    return pins

def base_sheet(used, bb_a=True, bb_b=True):
    s = Sheet()
    breadboard(s, AX0, NA, ("+5V", "+3.3V")); mb102(s)
    s.text(AX0, 952, "Breadboard (830 points, 63 columns) — top rails 5V / GND · bottom rails 3.3V / GND · MB102 at the right end (jumpers: 5V top, 3.3V bottom) · columns 3–21: ECHO dividers · columns 24–53: LEDs", 11, "start", "#475569")
    board(s, used)
    return s

DOWN, UP, LEFT, RIGHT = (0, 1), (0, -1), (-1, 0), (1, 0)
sheets = []

# ======================= 1. POWER =======================
s = base_sheet({("GND", "G"), ("3V3", "S")} if False else {("GND", "G")})
s.rect(1300, 520, 190, 60, "#f1f5f9", "#334155", rx=8)
s.text(1395, 546, "5V 2A USB adapter", 13, "middle", "#111827", "800"); s.text(1395, 564, "→ MB102 USB socket", 11, "middle", "#475569")
s.add(f'<path d="M1395,580 C 1395,630 {AX0+18*NA+42},620 {AX0+18*NA+42},666" fill="none" stroke="#111" stroke-width="6"/>')
s.rect(80, 410, 190, 60, "#f1f5f9", "#334155", rx=8)
s.text(175, 436, "PC / laptop", 13, "middle", "#111827", "800"); s.text(175, 454, "USB → ESP32 micro-USB", 11, "middle", "#475569")
s.add(f'<path d="M270,440 C 450,440 560,700 {BX+150},{BY+526}" fill="none" stroke="#94a3b8" stroke-width="6"/>')
# ESP32 GND -> breadboard A top GND rail
gx, gy = pin("GND", "G")
s.wire((gx, gy), DOWN, ha(30, "t-"), UP, GND, k=90)
s.label(560, 640, "ESP32 GND → GND rail", GND)
# A -> B rails (5V and GND)
s.wire(ha(58, "t-"), DOWN, ha(58, "b-"), UP, GND, k=40)
s.label(1080, 812, "GND top ↔ GND bottom", GND)
rows1 = [("5V 2A adapter", "MB102 USB socket (jumpers: top 5V, bottom 3.3V)"), ("PC USB", "ESP32 micro-USB (power + upload)"),
         ("ESP32 GND (G pin, GND row)", "Breadboard top GND rail"), ("Breadboard top GND rail (col 58)", "Breadboard bottom GND rail (jumper)")]
sheets.append(("power", "1 · Power", "One breadboard + one MB102: 5V rail on top, 3.3V rail at the bottom · the ESP32 is powered by USB and shares GND", s, rows1))

# ======================= 2. GATE SENSORS =======================
used = {("D13", "S"), ("D34", "S"), ("D14", "S"), ("D35", "S")}
s = base_sheet(used, bb_b=False)
pe = hcsr04(s, 40, 120, "HC-SR04 ENTRY")
px = hcsr04(s, 260, 120, "HC-SR04 EXIT")
def us_wiring(s, p, c, trig, echo, ct, ce):
    # 4 columns per divider: ECHO -> a(c) · 1k c(c)->c(c+2) · GPIO from a(c+2) · 2k e(c+2)->e(c+3) · jumper a(c+3)->GND rail
    s.wire(p["VCC"], DOWN, ha(c - 1, "t+"), UP, V5, k=120)
    s.wire(p["Gnd"], DOWN, ha(c + 1, "t-"), UP, GND, k=120)
    s.wire(p["Trig"], DOWN, pin(trig), LEFT, ct, k=170)
    s.wire(p["Echo"], DOWN, ha(c, "a"), UP, ce, k=120)
    resistor(s, ha(c, "c"), ha(c + 2, "c"), "1k")
    resistor(s, ha(c + 2, "e"), ha(c + 3, "e"), "2k")
    s.wire(ha(c + 3, "a"), UP, ha(c + 3, "t-"), DOWN, GND, k=10, w=3)
    s.wire(ha(c + 2, "a"), UP, pin(echo), LEFT, ce, k=200)
us_wiring(s, pe, 3, "D13", "D34", "#2563eb", "#7c3aed")
us_wiring(s, px, 8, "D14", "D35", "#0891b2", "#9333ea")
s.label(470, 300, "TRIG → GPIO13", "#2563eb"); s.label(470, 330, "TRIG → GPIO14", "#0891b2")
s.label(420, 560, "ECHO → 1k → GPIO34", "#7c3aed"); s.label(420, 590, "ECHO → 1k → GPIO35", "#9333ea")
s.text(30, 985, "Divider (per ECHO, 4 columns): ECHO → a(c) · 1 kΩ c → c+2 · GPIO wire from a(c+2) · 2 kΩ c+2 → c+3 · jumper a(c+3) → GND rail (5V → 3.3V)", 11, "start", "#713f12")
rows2 = [("Entry HC-SR04 VCC / GND", "top + rail (5V) / top − rail"), ("Entry HC-SR04 Trig", "GPIO13 (S)"),
         ("Entry HC-SR04 Echo", "col 3 → 1 kΩ → col 5 → GPIO34 (S) · 2 kΩ col 5 → col 6 → GND rail"),
         ("Exit HC-SR04 VCC / GND", "top + rail (5V) / top − rail"), ("Exit HC-SR04 Trig", "GPIO14 (S)"),
         ("Exit HC-SR04 Echo", "col 8 → 1 kΩ → col 10 → GPIO35 (S) · 2 kΩ col 10 → col 11 → GND rail")]
sheets.append(("gates", "2 · Entry and exit sensors", "HC-SR04 on 5V · every ECHO through a 1 kΩ / 2 kΩ divider before the ESP32 (3.3V)", s, rows2))

# ======================= 3. SPOT SENSORS =======================
used = {("D27", "S"), ("VP", "S"), ("D26", "S"), ("VN", "S"), ("D32", "S"), ("D33", "S")}
s = base_sheet(used, bb_b=False)
p1 = hcsr04(s, 30, 110, "S1 · HC-SR04")
p2 = hcsr04(s, 200, 110, "S2 · HC-SR04")
p3 = fc51(s, 400, 300, "S3 · FC-51")
p4 = ky033(s, 395, 420, "S4 · KY-033")
us_wiring(s, p1, 13, "D27", "VP", "#0ea5e9", "#6366f1")
us_wiring(s, p2, 18, "D26", "VN", "#14b8a6", "#8b5cf6")
s.wire(p3["VCC"], DOWN, ha(22, "b+"), UP, V33, k=200)
s.wire(p3["GND"], DOWN, ha(23, "b-"), UP, GND, k=220)
s.wire(p3["OUT"], DOWN, pin("D32"), LEFT, "#0d9488", k=200)
s.wire(p4["S"], DOWN, pin("D33"), LEFT, "#ca8a04", k=200)
s.wire(p4["V+"], DOWN, ha(20, "b+"), UP, V33, k=220)
s.wire(p4["G"], DOWN, ha(21, "b-"), UP, GND, k=240)
s.label(400, 270, "S1 TRIG → GPIO27 · ECHO → 1k → GPIO36 (VP)", "#0ea5e9")
s.label(420, 520, "S3 OUT → GPIO32 · S4 S → GPIO33", "#0d9488")
rows3 = [("S1 HC-SR04 VCC / GND", "top + (5V) / top −"), ("S1 Trig", "GPIO27 (S)"), ("S1 Echo", "col 13 → 1 kΩ → col 15 → GPIO36 VP · 2 kΩ col 15 → col 16 → GND"),
         ("S2 HC-SR04 VCC / GND", "top + (5V) / top −"), ("S2 Trig", "GPIO26 (S)"), ("S2 Echo", "col 18 → 1 kΩ → col 20 → GPIO39 VN · 2 kΩ col 20 → col 21 → GND"),
         ("S3 FC-51 VCC / GND / OUT", "bottom + (3.3V) / bottom − / GPIO32 (S)"), ("S4 KY-033 V+ / G / S", "bottom + (3.3V) / bottom − / GPIO33 (S)")]
sheets.append(("spots", "3 · Spot sensors", "S1, S2: HC-SR04 on 5V with ECHO dividers · S3 FC-51 and S4 KY-033 on 3.3V (outputs safe for the ESP32)", s, rows3))

# ======================= 4. SERVOS + BUZZER =======================
used = {("D18", "S"), ("D19", "S"), ("D25", "S")}
s = base_sheet(used)
se = servo(s, 1010, 150, "SG90 ENTRY")
sx = servo(s, 1240, 150, "SG90 EXIT")
s.wire(se["orange"], DOWN, pin("D18"), RIGHT, "#f59e0b", k=150)
s.wire(sx["orange"], DOWN, pin("D19"), RIGHT, "#f59e0b", k=220)
s.wire(se["red"], DOWN, ha(56, "t+"), UP, V5, k=220)
s.wire(se["brown"], DOWN, ha(57, "t-"), UP, "#7c2d12", k=220)
s.wire(sx["red"], DOWN, ha(59, "t+"), UP, V5, k=220)
s.wire(sx["brown"], DOWN, ha(60, "t-"), UP, "#7c2d12", k=220)
bz = buzzer(s, 300, 230, "Buzzer HW-508")
s.wire(bz["S"], LEFT, pin("D25"), LEFT, "#db2777", k=60) if False else s.wire(bz["S"], LEFT, pin("D25"), LEFT, "#db2777", k=140)
s.wire(bz["+"], LEFT, ha(10, "b+"), UP, V33, k=260)
s.wire(bz["−"], LEFT, ha(12, "b-"), UP, GND, k=280)
s.label(1080, 120, "orange → GPIO18 / GPIO19 · red → 5V rail · brown → GND rail", "#b45309")
s.label(330, 190, "S → GPIO25 · + → 3.3V · − → GND", "#db2777")
rows4 = [("Entry servo orange / red / brown", "GPIO18 (S) / top + rail (5V) / top − rail"), ("Exit servo orange / red / brown", "GPIO19 (S) / top + rail (5V) / top − rail"),
         ("Buzzer HW-508 S / + / −", "GPIO25 (S) / bottom + rail (3.3V) / bottom − rail")]
sheets.append(("actuators", "4 · Servos and buzzer", "Servos take their power from the 5V rail (not from the ESP32) · only the orange signal goes to the board", s, rows4))

# ======================= 5. LEDs =======================
used = {(p, "S") for p in ("D4", "D16", "D17", "D5", "D21", "D22", "D23")}
s = base_sheet(used, bb_a=False)
RGBC = [24, 29, 34, 39]                # legs R,-,G,B in row h at c..c+3
WC = [44, 46, 48, 50, 52]            # anode a, cathode a+1, row h
def led_rgb(c, name):
    resistor(s, hb(c + 2, "e"), hb(c + 2, "f"))
    x = AX0 + 18 * (c + 1.5); y = RY["h"]
    s.add(f'<ellipse cx="{x}" cy="{y}" rx="36" ry="12" fill="#f8fafc" fill-opacity=".9" stroke="#64748b" stroke-width="2"/>')
    for i, col in enumerate(["#dc2626", GND, "#16a34a", "#2563eb"]):
        s.circle(AX0 + 18 * (c + i), y, 3.5, col)
    s.text(x, y + 30, name, 11, "middle", "#14532d", "800")
    s.wire(hb(c + 1, "j"), DOWN, hb(c + 1, "b-"), UP, GND, k=14, w=3)
def led_white(a, name):
    resistor(s, hb(a, "e"), hb(a, "f"))
    x = AX0 + 18 * (a + 0.5); y = RY["h"]
    s.add(f'<ellipse cx="{x}" cy="{y}" rx="15" ry="10" fill="#fefce8" stroke="#a16207" stroke-width="2"/>')
    s.circle(AX0 + 18 * a, y, 3, "#a16207"); s.circle(AX0 + 18 * (a + 1), y, 3, GND)
    s.text(x, y + 30, name, 11, "middle", "#713f12", "800")
    s.wire(hb(a + 1, "j"), DOWN, hb(a + 1, "b-"), UP, GND, k=14, w=3)
for k, c in enumerate(RGBC): led_rgb(c, f"S{k+1}")
for k, a in enumerate(WC): led_white(a, ["W1", "W2", "W3", "W4", "W5"][k])
links = [("D4", RGBC[0] + 2, "#16a34a"), ("D16", RGBC[1] + 2, "#15803d"), ("D17", RGBC[2] + 2, "#22c55e"), ("D5", RGBC[3] + 2, "#4d7c0f"),
         ("D21", WC[1], "#64748b"), ("D22", WC[2], "#475569"), ("D23", WC[3], "#78716c")]
for p, c, col in links:
    s.wire(pin(p), RIGHT, hb(c, "a"), UP, col, k=120)
s.wire(hb(WC[3], "b"), UP, hb(WC[4], "b"), UP, "#78716c", k=18, w=3)            # W4 -> W5 jumper
s.wire(hb(WC[0], "t+"), DOWN, hb(WC[0], "a"), UP, V5, k=14, w=3)                # W1 from 5V
s.label(1110, 640, "GPIO4 / 16 / 17 / 5 → S1–S4 green · GPIO21 → W2 · GPIO22 → W3 · GPIO23 → W4 + W5", "#15803d")
s.text(AX0, 985, "Every LED: GPIO wire → 220 Ω (across the centre gap) → LED + · LED − → bottom GND rail · RGB: only the G leg is wired (R, B free)", 11, "start", "#713f12")
rows5 = [("S1 / S2 / S3 / S4 RGB (G leg)", "GPIO4 / GPIO16 / GPIO17 / GPIO5 → 220 Ω"), ("W1 entrance", "top + rail (5V) → 220 Ω — always ON"),
         ("W2 / W3", "GPIO21 / GPIO22 → 220 Ω"), ("W4 + W5", "GPIO23 → 220 Ω each (jumper W4 → W5)"), ("All LED − legs", "bottom GND rail")]
sheets.append(("leds", "5 · Spot RGB LEDs and white path LEDs", "LEDs on columns 24–53 of the breadboard · every channel has its own 220 Ω resistor", s, rows5))

H = 1000
for sid, title, sub, sh, rows in sheets:
    open(os.path.join(OUTDIR, f"esp32-{sid}.svg"), "w", encoding="utf-8").write(sh.svg(title, sub))
import json
json.dump([(sid, title, sub, rows) for sid, title, sub, _, rows in sheets], open(os.path.join(OUTDIR, "esp32-sheets.json"), "w", encoding="utf-8"), ensure_ascii=False)
print("ok", len(sheets))
