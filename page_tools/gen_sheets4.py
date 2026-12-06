import sys, os, json
OUTDIR = sys.argv[1]
FONT = "Segoe UI, Arial, sans-serif"
V5, V33, GND = "#e11d48", "#f97316", "#111827"
W, H = 1560, 1090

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
    def wire(self, p0, d0, p1, d1, color, k=70, w=4, kind=None):
        c1 = (p0[0] + d0[0] * k, p0[1] + d0[1] * k)
        c2 = (p1[0] + d1[0] * k, p1[1] + d1[1] * k)
        d = f"M{p0[0]},{p0[1]} C{c1[0]},{c1[1]} {c2[0]},{c2[1]} {p1[0]},{p1[1]}"
        self.wires.append(f'<path d="{d}" fill="none" stroke="#ffffff" stroke-width="{w+4}" stroke-linecap="round"/>'
                          f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{w}" stroke-linecap="round"/>'
                          f'<circle cx="{p0[0]}" cy="{p0[1]}" r="4.5" fill="{color}" stroke="#fff" stroke-width="1.5"/>'
                          f'<circle cx="{p1[0]}" cy="{p1[1]}" r="4.5" fill="{color}" stroke="#fff" stroke-width="1.5"/>')
    def label(self, x, y, s, color):
        w = len(s) * 6.6 + 14
        self.top.append(f'<rect x="{x - w/2}" y="{y-12}" width="{w}" height="18" rx="9" fill="#ffffff" stroke="{color}" stroke-width="1.5"/>')
        self.text(x, y + 1, s, 11, "middle", color, "800", layer=self.top)
    def svg(self, title, subtitle):
        head = (f'<rect width="{W}" height="{H}" fill="#ffffff"/>'
                f'<text x="30" y="34" font-size="20" font-weight="800" fill="#111827">{title}</text>'
                f'<text x="30" y="56" font-size="13" font-weight="600" fill="#64748b">{subtitle}</text>')
        return (f'<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" font-family="{FONT}">' + head +
                "".join(self.o) + "".join(self.wires) + "".join(self.top) + "</svg>")

# ======================= expansion board (as in the photos) =======================
BX, BY = 590, 80
ROWS_L = ["EN", "VP", "VN", "D34", "D35", "D32", "D33", "D25", "D26", "D27", "D14", "D12", "D13"]
ROWS_R = ["D23", "D22", "TX0", "RX0", "D21", "D19", "D18", "D5", "D17", "D16", "D4", "D2", "D15"]
def rowy(i): return BY + 70 + 32 * i
L_S, L_V, L_G = BX + 22, BX + 42, BX + 62
R_G, R_V, R_S = BX + 238, BX + 258, BX + 278
PWR = [("5V", 0), ("5V", 1), ("3.3V", 2), ("3.3V", 3)]          # power block, left bottom: GND column + power column
def pwy(i): return BY + 512 + 22 * i
def pin(name, kind="S"):
    if name in ROWS_L:
        return ({"S": L_S, "V": L_V, "G": L_G}[kind], rowy(ROWS_L.index(name)))
    return ({"S": R_S, "V": R_V, "G": R_G}[kind], rowy(ROWS_R.index(name)))
def ppin(i, kind):          # power block pin: kind "GND" or "PWR"
    return (BX + 26 if kind == "GND" else BX + 52, pwy(i))

def board(s, used, pused=()):
    s.rect(BX, BY, 300, 660, "#111111", "#000", rx=10)
    for x in (BX + 14, BX + 286):
        s.circle(x, BY + 14, 7, "#d4d4d8"); s.circle(x, BY + 646, 7, "#d4d4d8")
    # ESP32 DevKit
    s.rect(BX + 92, BY + 18, 116, 520, "#1f2937", "#0b0f19", rx=6)
    s.rect(BX + 104, BY + 26, 92, 28, "#27272a", rx=3)
    s.add(f'<path d="M{BX+110},{BY+44} h10 v-10 h10 v10 h10 v-10 h10 v10 h10 v-10 h10 v10" fill="none" stroke="#d4af37" stroke-width="2"/>')
    s.rect(BX + 104, BY + 60, 92, 92, "#cbd5e1", "#94a3b8", rx=4)
    s.text(BX + 150, BY + 104, "ESP-32", 14, "middle", "#475569", "800")
    s.rect(BX + 130, BY + 506, 40, 26, "#9ca3af", "#6b7280", rx=3)
    s.text(BX + 150, BY + 500, "micro-USB → PC", 8, "middle", "#93c5fd", "800")
    s.rect(BX + 100, BY + 470, 18, 14, "#e5e7eb", rx=2); s.text(BX + 109, BY + 466, "EN", 8, "middle", "#e5e7eb")
    s.rect(BX + 182, BY + 470, 18, 14, "#e5e7eb", rx=2); s.text(BX + 191, BY + 466, "BOOT", 8, "middle", "#e5e7eb")
    # header labels
    for x, t in ((L_S, "S"), (L_V, "V"), (L_G, "G"), (R_G, "G"), (R_V, "V"), (R_S, "S")):
        s.text(x, BY + 52, t, 10, "middle", "#e5e7eb", "800")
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
    # power block (left bottom): GND column + 5V/5V/3.3V/3.3V
    s.rect(BX + 12, pwy(0) - 14, 56, 94, "none", "#71717a", rx=10, sw=1.5)
    s.text(BX + 26, pwy(0) - 18, "GND", 8, "middle", "#a1a1aa", "800")
    for i, (nm, _) in enumerate(PWR):
        for kind, x in (("GND", BX + 26), ("PWR", BX + 52)):
            hot = (i, kind) in pused
            c = "#52525b" if kind == "GND" else (V5 if nm == "5V" else V33)
            s.rect(x - 6, pwy(i) - 6, 12, 12, c if hot else "#3f3f46", "#fde047" if hot else "#18181b", rx=2, sw=2 if hot else 1)
        s.text(BX + 64, pwy(i) + 4, nm, 9, "start", "#e5e7eb", "800")
    # I2C block (right bottom)
    for i, nm in enumerate(["D22", "D21", "VCC", "GND"]):
        s.rect(R_V - 6, pwy(i) - 6, 12, 12, "#3f3f46", "#18181b", rx=2, sw=1); s.rect(R_S - 6, pwy(i) - 6, 12, 12, "#3f3f46", "#18181b", rx=2, sw=1)
        s.text(R_V - 12, pwy(i) + 4, nm, 8, "end", "#71717a", "800")
    # JUMP (V-pin voltage) + power inputs
    jx, jy = BX + 100, BY + 612
    s.text(jx + 30, jy - 14, "JUMP: V pins = 5V", 9, "middle", "#fde047", "800")
    for i, t in enumerate(["5V", "V", "3V"]):
        s.rect(jx + 18 * i - 5, jy - 5, 10, 10, "#a1a1aa", rx=1, sw=0)
        s.text(jx + 18 * i, jy + 18, t, 8, "middle", "#a1a1aa", "800")
    s.rect(jx - 8, jy - 9, 34, 18, "none", "#fde047", rx=3, sw=2.5)
    s.rect(BX + 150, BY + 600, 44, 28, "#9ca3af", "#6b7280", rx=6); s.text(BX + 172, BY + 640, "USB-C 5V", 8, "middle", "#e5e7eb", "800")
    s.rect(BX + 230, BY + 596, 52, 40, "#0a0a0a", "#52525b", rx=4); s.text(BX + 256, BY + 592, "DC 6.5–16V", 8, "middle", "#a1a1aa")

# ======================= breadboard (830 points) =======================
RY = {"t+": 776, "t-": 794, "a": 824, "b": 840, "c": 856, "d": 872, "e": 888, "f": 918, "g": 934, "h": 950, "i": 966, "j": 982, "b+": 1006, "b-": 1022}
AX0, NA = 40, 63
def ha(c, r): return (AX0 + 18 * c, RY[r])
def breadboard(s):
    w = 18 * (NA + 1) + 6
    s.rect(AX0 - 4, 760, w, 280, "#f5f5f4", "#d6d3d1", rx=10)
    s.rect(AX0 - 4, 899, w, 8, "#e7e5e4", rx=0, sw=0)
    for r, c in (("t+", V33), ("t-", "#2563eb"), ("b+", V5), ("b-", "#2563eb")):
        y = RY[r] + (-9 if "+" in r else 9)
        s.add(f'<line x1="{AX0+10}" y1="{y}" x2="{AX0 + 18*NA + 4}" y2="{y}" stroke="{c}" stroke-width="2"/>')
    for c in range(1, NA + 1):
        for r, y in RY.items():
            s.rect(AX0 + 18 * c - 3, y - 3, 6, 6, "#a8a29e", rx=1, sw=0)
        if c == 1 or c % 5 == 0:
            s.text(AX0 + 18 * c, 815, str(c), 8, "middle", "#78716c")
    for r, y in (("a", 824), ("e", 888), ("f", 918), ("j", 982)):
        s.text(AX0 + 4, y + 3, r, 8, "middle", "#78716c")
    s.text(AX0 - 8, RY["t+"] + 4, "+3.3V", 10, "end", V33, "800"); s.text(AX0 - 8, RY["t-"] + 4, "GND", 10, "end", "#2563eb", "800")
    s.text(AX0 - 8, RY["b+"] + 4, "+5V", 10, "end", V5, "800"); s.text(AX0 - 8, RY["b-"] + 4, "GND", 10, "end", "#2563eb", "800")
    s.text(AX0, 1058, "Breadboard 830 points (63 columns) · top rails 3.3V / GND · bottom rails 5V / GND (both fed from the expansion-board power pins) · columns 3–11 and 18–21: ECHO dividers · columns 24–49: LEDs", 11, "start", "#475569")

def resistor(s, p0, p1, label=None):
    (x0, y0), (x1, y1) = p0, p1
    s.add(f'<line x1="{x0}" y1="{y0}" x2="{x1}" y2="{y1}" stroke="#9ca3af" stroke-width="2.2"/>')
    mx, my = (x0 + x1) / 2, (y0 + y1) / 2
    if abs(x1 - x0) >= abs(y1 - y0):
        s.rect(mx - 15, my - 6, 30, 12, "#e9d5a7", "#a16207", rx=5, sw=1.2)
        for i, bc in enumerate(["#7c2d12", "#111827", "#dc2626"]):
            s.rect(mx - 10 + 7 * i, my - 6, 3, 12, bc, rx=0, sw=0)
        if label: s.text(mx, my - 10, label, 10, "middle", "#713f12", "800")
    else:
        s.rect(mx - 6, my - 13, 12, 26, "#e9d5a7", "#a16207", rx=5, sw=1.2)
        if label: s.text(mx + 10, my + 4, label, 10, "start", "#713f12", "800")
    s.circle(x0, y0, 3, "#6b7280"); s.circle(x1, y1, 3, "#6b7280")

# ======================= modules =======================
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
def sharp(s, x, y, title):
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

def lcd1602(s, x, y, title):
    s.rect(x, y, 230, 80, "#166534", "#14532d", rx=5)
    s.rect(x + 18, y + 14, 194, 46, "#1d4ed8", "#1e3a8a", rx=3)
    s.text(x + 30, y + 33, "Approchez-vous", 13, "start", "#dbeafe", "700")
    s.text(x + 30, y + 52, "jusqu'a sonnerie", 13, "start", "#dbeafe", "700")
    pins = {}
    for i, nm in enumerate(["GND", "VCC", "SDA", "SCL"]):
        py = y + 14 + 17 * i
        s.rect(x - 12, py - 3, 12, 6, "#d4af37", rx=1, sw=0)
        pins[nm] = (x - 12, py)
    for i, nm in enumerate(["GND", "VCC", "SDA", "SCL"]):
        s.text(x - 16, y + 18 + 17 * i, nm, 8, "end", "#14532d", "800")
    s.text(x + 115, y - 8, title, 12, "middle", "#14532d", "800")
    return pins

def buzzer(s, x, y, title):
    s.rect(x, y, 80, 46, "#18181b", "#09090b", rx=4)
    s.circle(x + 50, y + 22, 16, "#0a0a0a", "#52525b"); s.circle(x + 50, y + 22, 4, "#52525b")
    pins = {}
    for i, nm in enumerate(["S", "+", "−"]):
        py = y + 10 + 13 * i
        s.rect(x - 12, py - 3, 12, 6, "#d4af37", rx=1, sw=0)
        s.text(x + 8, py + 4, nm, 8, "start", "#fafafa", "800")
        pins[nm] = (x - 12, py)
    s.text(x + 40, y - 8, title, 12, "middle", "#18181b", "800")
    return pins
def servo_on_header(s, name, x, y, title):
    """servo body + its 3-wire cable ending in the female plug pushed onto the G-V-S header of `name`"""
    s.rect(x, y, 96, 46, "#2563eb", "#1e3a8a", rx=5)
    s.rect(x - 12, y + 14, 120, 18, "#1d4ed8", rx=4)
    s.circle(x + 70, y + 23, 13, "#f8fafc"); s.rect(x + 64, y - 6, 12, 58, "#f8fafc", rx=5, sw=0)
    s.text(x + 30, y + 27, "SG90", 10, "middle", "#e0f2fe", "800")
    s.text(x + 48, y - 10, title, 12, "middle", "#1e3a8a", "800")
    gx, gy = pin(name, "G"); vx, _ = pin(name, "V"); sx, _ = pin(name, "S")
    for i, (c, px) in enumerate((("#7c2d12", gx), ("#dc2626", vx), ("#f59e0b", sx))):
        x0 = x + 30 + 10 * i
        s.wires.append(f'<path d="M{x0},{y+46} C{x0},{y+140} {px},{gy-90} {px},{gy-8}" fill="none" stroke="#fff" stroke-width="7"/>'
                       f'<path d="M{x0},{y+46} C{x0},{y+140} {px},{gy-90} {px},{gy-8}" fill="none" stroke="{c}" stroke-width="3.5"/>')
    s.top.append(f'<rect x="{gx-9}" y="{gy-10}" width="{sx-gx+18}" height="20" rx="3" fill="#111827" fill-opacity=".85" stroke="#fde047" stroke-width="2"/>')
    s.text((gx + sx) / 2, gy + 4, "plug", 8, "middle", "#fde047", "800", layer=s.top)

DOWN, UP, LEFT, RIGHT = (0, 1), (0, -1), (-1, 0), (1, 0)
def base(used, pused=()):
    s = Sheet(); breadboard(s); board(s, used, pused); return s
sheets = []

# ======================= 1. POWER =======================
s = base(set(), {(0, "PWR"), (0, "GND"), (2, "PWR"), (2, "GND")})
s.rect(1050, 560, 210, 60, "#f1f5f9", "#334155", rx=8)
s.text(1155, 586, "5V 2A USB-C charger", 13, "middle", "#111827", "800"); s.text(1155, 604, "→ expansion board USB-C 5V", 11, "middle", "#475569")
s.add(f'<path d="M1050,600 C 960,640 900,690 {BX+172},{BY+628}" fill="none" stroke="#111" stroke-width="6"/>')
s.rect(80, 420, 190, 60, "#f1f5f9", "#334155", rx=8)
s.text(175, 446, "PC / laptop", 13, "middle", "#111827", "800"); s.text(175, 464, "USB → ESP32 micro-USB", 11, "middle", "#475569")
s.add(f'<path d="M270,450 C 450,450 560,700 {BX+150},{BY+532}" fill="none" stroke="#94a3b8" stroke-width="6"/>')
s.wire(ppin(2, "PWR"), LEFT, ha(30, "t+"), UP, V33, k=140)
s.wire(ppin(2, "GND"), LEFT, ha(28, "t-"), UP, GND, k=160)
s.wire(ppin(0, "PWR"), LEFT, ha(22, "b+"), UP, V5, k=260)
s.wire(ppin(0, "GND"), LEFT, ha(20, "b-"), UP, GND, k=280)
s.label(420, 640, "3.3V pin → top + rail · 5V pin → bottom + rail · GND → both GND rails", "#334155")
s.label(735, 74, "Set JUMP to 5V (V pins = 5V for the servos and HC-SR04)", "#a16207")
rows1 = [("5V 2A USB-C charger", "Expansion board USB-C 5V"), ("PC USB", "ESP32 micro-USB (upload + Serial Monitor)"), ("JUMP", "5V position (all V pins = 5V)"),
         ("Power block 3.3V pin", "Breadboard top + rail"), ("Power block GND pin", "Breadboard top − rail"),
         ("Power block 5V pin", "Breadboard bottom + rail"), ("Power block GND pin", "Breadboard bottom − rail")]
sheets.append(("power", "1 · Power", "The expansion board powers everything (USB-C 5V) · its power pins feed the breadboard: 3.3V on top, 5V at the bottom", s, rows1))

# ======================= 2. GATE SENSORS =======================
TRIG_COL = 22
def trig_bus(s):
    s.wire(pin("D13", "S"), LEFT, ha(TRIG_COL, "a"), UP, "#2563eb", k=200)
    s.label(AX0 + 18 * TRIG_COL, 742, "TRIG bus (col 22)", "#2563eb")
def us_wiring(s, p, c, trig, echo, ct, ce, trow="b"):
    s.wire(p["VCC"], DOWN, pin(trig, "V"), LEFT, V5, k=150)
    s.wire(p["Gnd"], DOWN, pin(trig, "G"), LEFT, GND, k=170)
    s.wire(p["Trig"], DOWN, ha(TRIG_COL, trow), UP, ct, k=150)
    s.wire(p["Echo"], DOWN, ha(c, "a"), UP, ce, k=120)
    resistor(s, ha(c, "c"), ha(c + 2, "c"), "1k")
    resistor(s, ha(c + 2, "e"), ha(c + 3, "e"), "2k")
    s.wire(ha(c + 3, "a"), UP, ha(c + 3, "t-"), DOWN, GND, k=10, w=3)
    s.wire(ha(c + 2, "a"), UP, pin(echo), LEFT, ce, k=220)
used = {("D13", "S"), ("D13", "V"), ("D13", "G"), ("D34", "S"), ("D14", "V"), ("D14", "G"), ("D35", "S")}
s = base(used)
pe = hcsr04(s, 40, 120, "HC-SR04 ENTRY"); px = hcsr04(s, 250, 120, "HC-SR04 EXIT")
trig_bus(s)
us_wiring(s, pe, 3, "D13", "D34", "#2563eb", "#7c3aed", "b")
us_wiring(s, px, 8, "D14", "D35", "#0891b2", "#9333ea", "c")
s.label(300, 300, "VCC / Gnd → header D13 / D14 (V, G) · both Trig → TRIG bus col 22 (fed by D13 S)", "#2563eb")
s.label(300, 700, "Echo → breadboard divider → GPIO34 / GPIO35", "#7c3aed")
rows2 = [("D13 header S", "a22 (TRIG bus for all 3 HC-SR04)"), ("Entry HC-SR04 VCC / Gnd", "D13 header V / G"), ("Entry HC-SR04 Trig", "b22"), ("Entry HC-SR04 Echo", "col 3 (a3)"),
         ("Divider", "1 kΩ c3→c5 · 2 kΩ e5→e6 · jumper a6 → top GND rail"), ("a5", "GPIO34 header S"),
         ("Exit HC-SR04 VCC / Gnd", "D14 header V / G (S stays empty)"), ("Exit HC-SR04 Trig", "c22"), ("Exit HC-SR04 Echo", "col 8 (a8)"),
         ("Divider", "1 kΩ c8→c10 · 2 kΩ e10→e11 · jumper a11 → top GND rail"), ("a10", "GPIO35 header S")]
sheets.append(("gates", "2 · Entry and exit sensors", "HC-SR04 powered from header V / G (5V) · one shared TRIG (GPIO13) on breadboard column 22 · ECHO through 1 kΩ / 2 kΩ to GPIO34 / 35", s, rows2))

# ======================= 3. SPOT SENSORS =======================
used = {("D26", "V"), ("D26", "G"), ("VN", "S"), ("D32", "S"), ("D33", "S"), ("D33", "V"), ("D33", "G")}
s = base(used)
p1 = hcsr04(s, 60, 110, "P1 · HC-SR04")
us_wiring(s, p1, 18, "D26", "VN", "#14b8a6", "#8b5cf6", "d")
p2 = fc51(s, 390, 330, "P2 · FC-51"); p3 = sharp(s, 360, 450, "P3 · Sharp GP2Y0A21")
s.wire(p2["VCC"], DOWN, ha(40, "t+"), UP, V33, k=200)
s.wire(p2["GND"], DOWN, ha(41, "t-"), UP, GND, k=220)
s.wire(p2["OUT"], DOWN, pin("D32"), LEFT, "#0d9488", k=120)
s.wire(p3["red"], UP, pin("D33", "V"), LEFT, V5, k=110)
s.wire(p3["black"], UP, pin("D33", "G"), LEFT, GND, k=130)
s.wire(p3["yellow"], UP, pin("D33", "S"), LEFT, "#ca8a04", k=90)
s.label(300, 300, "P1: VCC / Gnd → header D26 (V, G) · Trig → TRIG bus d22 · Echo → divider (cols 18–21) → GPIO39 (VN)", "#14b8a6")
s.label(440, 600, "P2 FC-51 on 3.3V rail, OUT → GPIO32 · P3 Sharp on header D33: red V, black G, yellow S", "#0d9488")
rows3 = [("P1 HC-SR04 VCC / Gnd", "D26 header V / G (S stays empty)"), ("P1 HC-SR04 Trig", "d22 (TRIG bus)"), ("P1 Echo", "a18 · 1 kΩ c18→c20 · 2 kΩ e20→e21 · jumper a21→GND · a20 → GPIO39 (VN) S"),
         ("P2 FC-51 VCC / GND / OUT", "top + rail (3.3V) / top − rail / GPIO32 header S"), ("P3 Sharp red / black / yellow", "D33 header V (5V) / G / S (analog)")]
sheets.append(("spots", "3 · Spot sensors (P1, P2, P3)", "P1: HC-SR04 (power D26, Trig on the shared bus) with an ECHO divider · P2 FC-51 on the 3.3V rail · P3 Sharp IR on header D33 (5V, analog)", s, rows3))

# ======================= 4. SERVOS + BUZZER =======================
used = {("D18", "S"), ("D18", "V"), ("D18", "G"), ("D19", "S"), ("D19", "V"), ("D19", "G"), ("D25", "S")}
s = base(used)
servo_on_header(s, "D18", 1080, 150, "SG90 ENTRY → D18")
servo_on_header(s, "D19", 1260, 300, "SG90 EXIT → D19")
bz = buzzer(s, 300, 330, "Buzzer HW-508")
s.wire(bz["S"], LEFT, pin("D25"), LEFT, "#db2777", k=140)
s.wire(bz["+"], LEFT, ha(10, "t+"), UP, V33, k=240)
s.wire(bz["−"], LEFT, ha(12, "t-"), UP, GND, k=260)
s.label(1180, 120, "Servo plug straight onto the header: brown → G · red → V (5V) · orange → S", "#b45309")
lp = lcd1602(s, 1120, 560, "LCD 1602 I2C (entry)")
i2c = {"D22": 0, "D21": 1, "VCC": 2, "GND": 3}
def i2cpin(n): return (R_S, pwy(i2c[n]))
for n, (lp_name, col) in {"GND": ("GND", GND), "VCC": ("VCC", V5), "D21": ("SDA", "#0d9488"), "D22": ("SCL", "#7c3aed")}.items():
    s.wire(i2cpin(n), RIGHT, lp[lp_name], LEFT, col, k=120)
s.top.append(f'<rect x="{R_S-9}" y="{pwy(0)-10}" width="18" height="{pwy(3)-pwy(0)+20}" rx="4" fill="none" stroke="#fde047" stroke-width="2.5"/>')
s.label(1235, 535, "LCD on the I2C header: GND · VCC · SDA (D21) · SCL (D22)", "#166534")
s.label(340, 300, "S → GPIO25 · + → 3.3V rail · − → GND rail", "#db2777")
rows4 = [("Entry servo plug", "D18 header (brown G · red V · orange S) — no jumper wire"), ("Exit servo plug", "D19 header (brown G · red V · orange S) — no jumper wire"),
         ("Buzzer HW-508 S / + / −", "GPIO25 header S / top + rail (3.3V) / top − rail"),
         ("LCD 1602 I2C GND / VCC / SDA / SCL", "I2C header GND / VCC / D21 / D22 (4 female–female)")]
sheets.append(("actuators", "4 · Servos, buzzer and entry LCD", "Servo plugs straight onto their header (JUMP on 5V) · buzzer on 3.3V · LCD 1602 on the I2C header (D21 SDA, D22 SCL)", s, rows4))

# ======================= 5. LEDs =======================
used = {(p, "S") for p in ("D4", "D16", "D17", "D5", "D23", "D2", "D15")} | {("D27", "S"), ("D14", "S"), ("D26", "S")}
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
         ("D23", (WC[1], "a"), "#64748b"), ("D2", (WC[4], "a"), "#78716c"), ("D15", (WC[3], "a"), "#57534e")]
for p, (c, r), col in links:
    s.wire(pin(p), RIGHT, ha(c, r), UP, col, k=140)
s.wire(pin("D27"), LEFT, ha(WC[2], "a"), UP, "#475569", k=260)
s.wire(pin("D14"), LEFT, ha(RGBC[2] + 3, "a"), UP, "#3b82f6", k=240)
s.wire(pin("D26"), LEFT, ha(RGBC[2] + 2, "a"), UP, "#22c55e", k=220)
s.wire(ha(57, "b+"), UP, ha(WC[0], "a"), UP, V5, k=150, w=3)          # W1: 5V into its top strip, then 220 ohm
s.label(1150, 680, "RGB: GPIO4/16 → P1 blue/green · GPIO17/5 → P2 · GPIO14/26 → P3", "#1d4ed8")
s.label(1150, 708, "White: GPIO23 → W2 · GPIO27 → W3 · GPIO15 → W4 · GPIO2 → W5 · W1 → 5V rail", "#475569")
s.label(1150, 736, "Resistors: 100 Ω (or 2 × 220 Ω in parallel) on GPIO LEDs · 220 Ω on W1 (5V)", "#a16207")
rows5 = [("P1 RGB blue / green", "GPIO4 → a27 (B) / GPIO16 → a26 (G) → 100 Ω each"),
         ("P2 RGB blue / green", "GPIO17 → a32 (B) / GPIO5 → a31 (G) → 100 Ω each"),
         ("P3 RGB blue / green", "GPIO14 → a37 (B) / GPIO26 → a36 (G) → 100 Ω each"),
         ("W1 entrance", "bottom + rail (5V, col 57) → a40 → 220 Ω — always ON"),
         ("W2 / W3 / W4 (in front of P1 / P2 / P3)", "GPIO23 → a42 / GPIO27 → a44 / GPIO15 → a46 → 100 Ω"),
         ("W5 exit", "GPIO2 → a48 → 100 Ω"),
         ("All LED − legs", "j-row jumper → bottom GND rail (RGB: longest leg)")]
sheets.append(("leds", "5 · Spot RGB LEDs and white path LEDs", "3 RGB LEDs use their blue AND green legs (blue = free, flashing blue = assigned, green = parked) · 5 white path LEDs", s, rows5))

for sid, title, sub, sh, rows in sheets:
    open(os.path.join(OUTDIR, f"esp32-{sid}.svg"), "w", encoding="utf-8").write(sh.svg(title, sub))
json.dump([(sid, title, sub, rows) for sid, title, sub, _, rows in sheets], open(os.path.join(OUTDIR, "esp32-sheets.json"), "w", encoding="utf-8"), ensure_ascii=False)
print("ok", len(sheets))
