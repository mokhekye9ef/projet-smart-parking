import sys
OUT = sys.argv[1]
FONT = "Segoe UI, Arial, sans-serif"
V5, V33, GND = "#e11d48", "#f97316", "#111827"
o = []
def add(x): o.append(x)
def text(x, y, s, size=13, anchor="start", color="#111827", weight="400", mono=False, rot=None):
    ff = ' font-family="Consolas, monospace"' if mono else ""
    tr = f' transform="rotate({rot} {x} {y})"' if rot is not None else ""
    add(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" fill="{color}" font-weight="{weight}"{ff}{tr}>{s}</text>')
def rect(x, y, w, h, fill, stroke="none", rx=6, sw=2, extra=""):
    add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" {extra}/>')
def dot(x, y, c, r=5):
    add(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}" stroke="#fff" stroke-width="1.5"/>')

W, H = 1990, 1250
paths = []
def path(pts, color, w=4):
    paths.append((pts, color, w))

# ---------------- ESP32 expansion board ----------------
BX0, BX1, BY0, BY1 = 760, 1100, 140, 800
LS, LV, LG = 790, 810, 830          # left header columns  (S outer)
RG, RV, RS = 1030, 1050, 1070       # right header columns (S outer)
ROWY = lambda i: 200 + 40 * i
LEFT = ["EN", "VP", "VN", "D34", "D35", "D32", "D33", "D25", "D26", "D27", "D14", "D12", "D13", "GND", "VIN"]
RIGHT = ["D23", "D22", "TX0", "RX0", "D21", "D19", "D18", "D5", "D17", "D16", "D4", "D2", "D15", "GND", "3V3"]
LY = {n: ROWY(i) for i, n in enumerate(LEFT)}
RY = {n: ROWY(i) for i, n in enumerate(RIGHT)}

# ---------------- left power rails (small breadboard) ----------------
X5, X3, XG = 470, 495, 520
RAIL_Y0, RAIL_Y1 = 110, 1100
vrails = [(X5, RAIL_Y0, RAIL_Y1), (X3, RAIL_Y0, RAIL_Y1), (XG, RAIL_Y0, RAIL_Y1)]

# ---------------- left sensors ----------------
MX = 380        # x of module pins (right edge)
sensors = []    # drawn later
lane = [650]
def next_lane():
    lane[0] += 11
    return lane[0]
def sig(y_mod, header, col, echo=False):
    lx = next_lane()
    hy = LY[header]
    if echo:
        path([(MX, y_mod), (548, y_mod)], col)
        dividers.append((548, 608, y_mod, col))
        path([(608, y_mod), (lx, y_mod), (lx, hy), (LS, hy)], col)
    else:
        path([(MX, y_mod), (lx, y_mod), (lx, hy), (LS, hy)], col)
dividers = []
def hcsr04(y0, name, trig, echo, ct, ce):
    sensors.append(("us", y0, name))
    path([(MX, y0 + 25), (X5, y0 + 25)], V5)
    sig(y0 + 50, trig, ct)
    sig(y0 + 80, echo, ce, echo=True)
    path([(MX, y0 + 105), (XG, y0 + 105)], GND)
hcsr04(130, "HC-SR04 ENTRY", "D13", "D34", "#2563eb", "#7c3aed")
hcsr04(290, "HC-SR04 EXIT", "D14", "D35", "#0891b2", "#9333ea")
hcsr04(450, "S1 · HC-SR04 (spot)", "D27", "VP", "#0ea5e9", "#6366f1")
hcsr04(610, "S2 · HC-SR04 (spot)", "D26", "VN", "#14b8a6", "#8b5cf6")
# FC-51 (VCC, GND, OUT)
sensors.append(("fc51", 770, "S3 · FC-51"))
path([(MX, 790), (X3, 790)], V33); path([(MX, 810), (XG, 810)], GND); sig(830, "D32", "#0d9488")
# KY-033 (S, V+, G)
sensors.append(("ky033", 870, "S4 · KY-033"))
sig(890, "D33", "#ca8a04"); path([(MX, 910), (X3, 910)], V33); path([(MX, 930), (XG, 930)], GND)
# buzzer (S, +, -)
sensors.append(("buzzer", 970, "Buzzer HW-508"))
sig(990, "D25", "#db2777"); path([(MX, 1010), (X3, 1010)], V33); path([(MX, 1030), (XG, 1030)], GND)
# ESP32 GND -> left GND rail
path([(LS, LY["GND"]), (XG, LY["GND"])], GND)

# ---------------- right side: breadboard with LEDs ----------------
BBX = lambda c: 1110 + 20 * c
BROW = {"a": 900, "b": 920, "c": 940, "d": 960, "e": 980, "f": 1020, "g": 1040, "h": 1060, "i": 1080, "j": 1100}
TP, TN, BP, BN = 840, 860, 1130, 1150
RGB_C = [3, 8, 13, 18]
W_COL = [24, 27, 30, 33, 36]      # W1..W5 anode columns (legs in row h: anode a, cathode a+1)
leds = [("D4", RGB_C[0] + 2, "#16a34a"), ("D16", RGB_C[1] + 2, "#15803d"), ("D17", RGB_C[2] + 2, "#22c55e"),
        ("D5", RGB_C[3] + 2, "#4d7c0f"), ("D21", W_COL[1], "#64748b"), ("D22", W_COL[2], "#475569"), ("D23", W_COL[3], "#78716c")]
for pin, col, c in leds:
    path([(RS, RY[pin]), (BBX(col), RY[pin]), (BBX(col), BROW["a"])], c)
path([(BBX(W_COL[3]), BROW["b"]), (BBX(W_COL[4]), BROW["b"])], "#78716c", 3)        # W4 -> W5 jumper
path([(BBX(W_COL[0]), TP), (BBX(W_COL[0]), BROW["a"])], V5, 3)                      # W1 from + rail
for c in RGB_C:
    path([(BBX(c + 1), BROW["j"]), (BBX(c + 1), BN)], GND, 3)
for a in W_COL:
    path([(BBX(a + 1), BROW["j"]), (BBX(a + 1), BN)], GND, 3)

# servos (top right)
ORANGE, RED, BROWN = "#f59e0b", "#dc2626", "#7c2d12"
ENT, EXT, SVY = 1200, 1380, 120
path([(ENT + 24, SVY), (ENT + 24, RY["D18"]), (RS, RY["D18"])], ORANGE)
path([(EXT + 24, SVY), (EXT + 24, RY["D19"]), (RS, RY["D19"])], ORANGE)
path([(ENT + 12, SVY), (ENT + 12, 128), (BBX(1), 128), (BBX(1), TP)], RED)
path([(ENT, SVY), (ENT, 136), (BBX(2), 136), (BBX(2), TN)], BROWN)
path([(EXT + 12, SVY), (EXT + 12, 144), (BBX(3), 144), (BBX(3), TP)], RED)
path([(EXT, SVY), (EXT, 152), (BBX(4), 152), (BBX(4), TN)], BROWN)

# feeds for the left rails (along the bottom)
path([(BBX(1), BP), (BBX(1), 1185), (X5, 1185), (X5, RAIL_Y1)], V5)
path([(BBX(2), BN), (BBX(2), 1200), (XG, 1200), (XG, RAIL_Y1)], GND)
path([(RS, RY["3V3"]), (1090, RY["3V3"]), (1090, 1215), (X3, 1215), (X3, RAIL_Y1)], V33)

# ---------------- hops ----------------
vsegs = [(x, y0, y1, -1) for x, y0, y1 in vrails]
for pi, (pts, *_ ) in enumerate(paths):
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        if x1 == x2 and y1 != y2:
            vsegs.append((x1, min(y1, y2), max(y1, y2), pi))
hrails = [TP, TN, BP, BN]
def hops_for(pi, pts):
    hs = []
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        if y1 == y2 and x1 != x2:
            lo, hi = min(x1, x2), max(x1, x2)
            for x, a, b, pj in vsegs:
                if pj != pi and lo < x < hi and a < y1 < b:
                    hs.append((x, y1))
        elif x1 == x2 and y1 != y2:
            lo, hi = min(y1, y2), max(y1, y2)
            if BBX(1) - 10 <= x1 <= BBX(40):
                for y in hrails:
                    if lo < y < hi:
                        hs.append((x1, y))
    return hs
def d_with_hops(pts, hops, r=6):
    d = f"M{pts[0][0]},{pts[0][1]}"
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        if y1 == y2 and x1 != x2:
            s = 1 if x2 > x1 else -1
            for hx, _ in sorted([h for h in hops if h[1] == y1 and min(x1, x2) < h[0] < max(x1, x2)], key=lambda h: h[0] * s):
                d += f" L{hx - s * r},{y1} A{r},{r} 0 0 {1 if s > 0 else 0} {hx + s * r},{y1}"
        elif x1 == x2:
            s = 1 if y2 > y1 else -1
            for _, hy in sorted([h for h in hops if h[0] == x1 and min(y1, y2) < h[1] < max(y1, y2)], key=lambda h: h[1] * s):
                d += f" L{x1},{hy - s * r} A{r},{r} 0 0 {0 if s > 0 else 1} {x1},{hy + s * r}"
        d += f" L{x2},{y2}"
    return d

# ---------------- draw ----------------
add(f'<rect width="{W}" height="{H}" fill="#ffffff"/>')
text(30, 40, "Automated parking — ESP32 DevKit + expansion board", 20, weight="800")
text(30, 62, "3.3V logic: every HC-SR04 ECHO goes through a 1 kΩ / 2 kΩ divider · FC-51, KY-033, buzzer on 3.3V · servos and W1 on 5V (MB102)", 12, color="#64748b", weight="700")

# left rails
for x, c, lab in ((X5, V5, "5V"), (X3, V33, "3V3"), (XG, GND, "GND")):
    rect(x - 5, RAIL_Y0, 10, RAIL_Y1 - RAIL_Y0, c, rx=5)
    text(x, RAIL_Y0 - 8, lab, 11, "middle", c, "800")
text(495, 84, "power rails", 11, "middle", "#475569", "700")

# breadboard (right, bottom)
rect(1110, 820, BBX(40) - 1100, 345, "#f5f5f4", "#d6d3d1", rx=10)
rect(1110, 996, BBX(40) - 1100, 8, "#e7e5e4", rx=0, sw=0)
for y, c in ((TP - 10, V5), (TN + 10, "#2563eb"), (BP - 10, V5), (BN + 10, "#2563eb")):
    add(f'<line x1="1124" y1="{y}" x2="{BBX(37)}" y2="{y}" stroke="{c}" stroke-width="2"/>')
for c in range(1, 38):
    for y in list(BROW.values()) + [TP, TN, BP, BN]:
        add(f'<rect x="{BBX(c)-3}" y="{y-3}" width="6" height="6" rx="1" fill="#a8a29e"/>')
mx = BBX(38) - 8
rect(mx, 824, 60, 337, "#1f2937", "#0f172a", rx=6)
text(mx + 34, 990, "MB102", 12, "middle", "#f9fafb", "800", rot=90)
rect(1750, 1190, 170, 50, "#f1f5f9", "#334155", rx=8)
text(1835, 1212, "5V 2A adapter", 12, "middle", weight="800"); text(1835, 1228, "→ MB102 USB", 10, "middle", "#475569")
add(f'<path d="M1880,1190 C 1880,1175 {mx+30},1180 {mx+30},1161" fill="none" stroke="#111" stroke-width="6"/>')

def resistor(c):
    add(f'<line x1="{BBX(c)}" y1="{BROW["e"]}" x2="{BBX(c)}" y2="{BROW["f"]}" stroke="#9ca3af" stroke-width="2"/>')
    rect(BBX(c) - 6, BROW["e"] + 6, 12, 28, "#e9d5a7", "#a16207", rx=5, sw=1.2)
for k, c in enumerate(RGB_C):
    resistor(c + 2)
    add(f'<ellipse cx="{BBX(c) + 30}" cy="{BROW["h"]}" rx="38" ry="12" fill="#f8fafc" stroke="#64748b" stroke-width="2"/>')
    for i, col in enumerate(["#dc2626", GND, "#16a34a", "#2563eb"]):
        dot(BBX(c + i), BROW["h"], col, 3.5)
    text(BBX(c) + 30, BROW["h"] + 28, f"S{k+1} RGB", 11, "middle", "#14532d", "800")
for k, a in enumerate(W_COL):
    resistor(a)
    add(f'<ellipse cx="{BBX(a) + 10}" cy="{BROW["h"]}" rx="17" ry="11" fill="#fefce8" stroke="#a16207" stroke-width="2"/>')
    dot(BBX(a), BROW["h"], "#a16207", 3); dot(BBX(a + 1), BROW["h"], GND, 3)
    text(BBX(a) + 10, BROW["h"] + 28, "W1 (5V)" if k == 0 else f"W{k+1}", 11, "middle", "#713f12", "800")
text(1120, 1182, "220 Ω on every LED · RGB: only the G leg is wired · W4 and W5 share D23", 11, "start", "#713f12", "800")

# expansion board + ESP32
rect(BX0, BY0, BX1 - BX0, BY1 - BY0, "#111827", "#000", rx=10)
rect(850, 150, 160, 640, "#1f2937", "#0b0f19", rx=8)
rect(870, 165, 120, 120, "#cbd5e1", "#94a3b8", rx=4)
text(930, 232, "ESP32", 16, "middle", "#334155", "800")
text(930, 470, "ESP32 DevKit", 13, "middle", "#e5e7eb", "800", rot=90)
text(930, 785, "USB → PC", 10, "middle", "#93c5fd", "800")
HC = {"G": "#111827", "V": "#dc2626", "S": "#facc15"}
for n, y in LY.items():
    for x, k in ((LS, "S"), (LV, "V"), (LG, "G")):
        add(f'<rect x="{x-6}" y="{y-6}" width="12" height="12" rx="2" fill="{HC[k]}" stroke="#4b5563" stroke-width="1"/>')
    text(856, y + 4, n, 10, "start", "#e5e7eb", "800")
for n, y in RY.items():
    for x, k in ((RG, "G"), (RV, "V"), (RS, "S")):
        add(f'<rect x="{x-6}" y="{y-6}" width="12" height="12" rx="2" fill="{HC[k]}" stroke="#4b5563" stroke-width="1"/>')
    text(1004, y + 4, n, 10, "end", "#e5e7eb", "800")
for x, k in ((LS, "S"), (LV, "V"), (LG, "G"), (RG, "G"), (RV, "V"), (RS, "S")):
    text(x, 186, k, 10, "middle", "#e5e7eb", "800")

# left modules
def module_us(y0, name):
    rect(200, y0, 180, 130, "#1d4ed8", "#1e3a8a", rx=6)
    for cx in (245, 320):
        add(f'<circle cx="{cx}" cy="{y0+65}" r="26" fill="#cbd5e1" stroke="#64748b" stroke-width="2"/><circle cx="{cx}" cy="{y0+65}" r="16" fill="#334155"/>')
    for dy, nm in ((25, "VCC"), (50, "TRIG"), (80, "ECHO"), (105, "GND")):
        text(372, y0 + dy + 4, nm, 9, "end", "#e0f2fe", "800")
    text(290, y0 - 6, name, 12, "middle", "#1e3a8a", "800")
for kind, y0, name in sensors:
    if kind == "us":
        module_us(y0, name)
    elif kind == "fc51":
        rect(240, y0, 140, 75, "#1d4ed8", "#1e3a8a", rx=6)
        add(f'<circle cx="{262}" cy="{y0+25}" r="9" fill="#e5e7eb"/><circle cx="{262}" cy="{y0+50}" r="9" fill="#111827"/>')
        for dy, nm in ((20, "VCC"), (40, "GND"), (60, "OUT")):
            text(372, y0 + dy + 4, nm, 9, "end", "#e0f2fe", "800")
        text(310, y0 - 6, name, 12, "middle", "#1e3a8a", "800")
    elif kind == "ky033":
        rect(240, y0, 140, 75, "#18181b", "#09090b", rx=6)
        add(f'<circle cx="{262}" cy="{y0+25}" r="8" fill="#2563eb"/><circle cx="{262}" cy="{y0+48}" r="8" fill="#111827" stroke="#52525b"/>')
        for dy, nm in ((20, "S"), (40, "V+"), (60, "G")):
            text(372, y0 + dy + 4, nm, 9, "end", "#fafafa", "800")
        text(310, y0 - 6, name, 12, "middle", "#18181b", "800")
    else:
        rect(260, y0, 120, 75, "#27272a", "#09090b", rx=6)
        add(f'<circle cx="{290}" cy="{y0+38}" r="16" fill="#0a0a0a" stroke="#52525b"/>')
        for dy, nm in ((20, "S"), (40, "+"), (60, "−")):
            text(372, y0 + dy + 4, nm, 10, "end", "#fafafa", "800")
        text(320, y0 - 6, name, 12, "middle", "#27272a", "800")

def servo(x, title):
    rect(x - 8, 40, 100, 50, "#2563eb", "#1e3a8a", rx=6)
    add(f'<circle cx="{x + 62}" cy="65" r="14" fill="#f8fafc"/>')
    rect(x - 6, SVY - 12, 36, 12, "#111827", rx=2)
    text(x + 42, 34, title, 12, "middle", "#1e3a8a", "800")
servo(ENT, "SG90 ENTRY")
servo(EXT, "SG90 EXIT")

# wires
for pi, (pts, color, w) in enumerate(paths):
    d = d_with_hops(pts, hops_for(pi, pts))
    add(f'<path d="{d}" fill="none" stroke="#fff" stroke-width="{w + 4}" stroke-linejoin="round" stroke-linecap="round"/>')
    add(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round"/>')
    dot(*pts[0], color, 4); dot(*pts[-1], color, 4)

# echo dividers (1k in series, 2k to GND)
for x1, x2, y, col in dividers:
    add(f'<line x1="{x1}" y1="{y}" x2="{x2}" y2="{y}" stroke="{col}" stroke-width="3"/>')
    rect(x1 + 8, y - 7, x2 - x1 - 16, 14, "#e9d5a7", "#a16207", rx=6, sw=1.2)
    text((x1 + x2) / 2, y - 10, "1k", 9, "middle", "#713f12", "800")
    jx = x2 + 12
    add(f'<line x1="{x2}" y1="{y}" x2="{jx}" y2="{y}" stroke="{col}" stroke-width="3"/>')
    dot(jx, y, col, 4)
    add(f'<line x1="{jx}" y1="{y}" x2="{jx}" y2="{y+34}" stroke="#78716c" stroke-width="2"/>')
    rect(jx - 6, y + 6, 12, 22, "#e9d5a7", "#a16207", rx=5, sw=1.2)
    text(jx - 9, y + 22, "2k", 9, "end", "#713f12", "800")
    add(f'<path d="M{jx-8},{y+34} H{jx+8} M{jx-5},{y+38} H{jx+5} M{jx-2},{y+42} H{jx+2}" stroke="{GND}" stroke-width="2"/>')

text(30, 1240, "● = connected · ⌒ = wires cross, not connected · ⏚ = GND rail · Expansion-board headers: G = GND, V = supply, S = signal (GPIO)", 12, color="#475569", weight="700")
open(OUT, "w", encoding="utf-8").write(f'<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" font-family="{FONT}">' + "".join(o) + "</svg>")
print("ok")
