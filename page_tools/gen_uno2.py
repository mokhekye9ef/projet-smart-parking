import sys
OUT = sys.argv[1]
FONT = "Segoe UI, Arial, sans-serif"
V5, GND = "#e11d48", "#111827"
O = 340   # x offset of everything right of the breadboard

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

# ---------------- geometry ----------------
NCOL = 40
BBX = lambda c: 30 + 20 * c
ROW = {"a": 240, "b": 260, "c": 280, "d": 300, "e": 320, "f": 360, "g": 380, "h": 400, "i": 420, "j": 440}
T_P, T_N, B_P, B_N = 180, 200, 470, 490
UX0, UY0, UX1, UY1 = 560 + O, 260, 1100 + O, 580
DX = {f"D{n}": 630 + O + 32 * (13 - n) for n in range(14)}
D_ROW = {"G": 510, "V": 530, "S": 550}
AX = {f"A{k}": 790 + O + 32 * k for k in range(6)}
A_ROW = {"S": 290, "V": 310, "G": 330}

paths = []
def path(pts, color, w=4):
    paths.append((pts, color, w))

# ---------------- LED placement on the breadboard ----------------
RGB_C = [3, 8, 13, 18]            # legs R, -, G, B at c, c+1, c+2, c+3 (row c)
W_TOP = [24, 27, 30]              # W1..W3: anode a, cathode a+1 (row c), signal from below
W_BOT = [33, 36]                  # W4, W5: anode a, cathode a+1 (row h), signal from above

# signals from the digital header (bottom edge) -> lanes below -> j-row of the column
dig = [("D13", RGB_C[0] + 2), ("D12", RGB_C[1] + 2), ("D11", RGB_C[2] + 2), ("D10", RGB_C[3] + 2),
       ("D8", W_TOP[1]), ("D4", W_TOP[2])]
cols = ["#16a34a", "#15803d", "#22c55e", "#4d7c0f", "#64748b", "#475569"]
for k, (pin, col) in enumerate(dig):
    lane = 700 - 10 * k
    x0, xc = DX[pin], BBX(col)
    path([(x0, D_ROW["S"]), (x0, lane), (xc, lane), (xc, ROW["j"])], cols[k])
# W1: always ON -> fed from the bottom + rail (5V) into its resistor column
path([(BBX(W_TOP[0]), B_P), (BBX(W_TOP[0]), ROW["j"])], V5, 3)

# W4 + W5 both from A2 (top edge) -> lane above -> a-row of W4, jumper b-row W4 -> W5
path([(AX["A2"], A_ROW["S"]), (AX["A2"], 100), (BBX(W_BOT[0]), 100), (BBX(W_BOT[0]), ROW["a"])], "#78716c")
path([(BBX(W_BOT[0]), ROW["b"]), (BBX(W_BOT[1]), ROW["b"])], "#78716c", 3)
# common ground: D4 header G -> bottom - rail (col 22)
path([(DX["D4"], D_ROW["G"]), (DX["D4"] + 10, D_ROW["G"]), (DX["D4"] + 10, 595), (BBX(22), 595), (BBX(22), B_N)], GND)

# ---------------- spot sensors ----------------
SPOTC = {"S1": "#0ea5e9", "S2": "#6366f1", "S3": "#0d9488", "S4": "#ca8a04"}
# S1: HC-SR04 (single pin) below the board -> D9
S1X, S1Y = 930, 800
path([(S1X + 60, S1Y), (S1X + 60, 750), (DX["D9"], 750), (DX["D9"], D_ROW["S"])], SPOTC["S1"])
path([(S1X + 30, S1Y), (S1X + 30, 756), (DX["D9"] - 10, 756), (DX["D9"] - 10, D_ROW["V"]), (DX["D9"], D_ROW["V"])], V5)
path([(S1X + 120, S1Y), (S1X + 120, 762), (DX["D9"] + 10, 762), (DX["D9"] + 10, D_ROW["G"]), (DX["D9"], D_ROW["G"])], GND)
# S2: HC-SR04 (single pin) above -> A3 ; S3: FC-51 -> A4 ; S4: KY-033 -> A5
S2X, S3X, S4X, TOPY = 1290, 1490, 1620, 200
def top_sensor(pin, sig_x, v_x, g_x, ly, col):
    path([(sig_x, TOPY), (sig_x, ly), (AX[pin], ly), (AX[pin], A_ROW["S"])], col)
    path([(v_x, TOPY), (v_x, ly + 6), (AX[pin] - 10, ly + 6), (AX[pin] - 10, A_ROW["V"]), (AX[pin], A_ROW["V"])], V5)
    path([(g_x, TOPY), (g_x, ly + 12), (AX[pin] + 10, ly + 12), (AX[pin] + 10, A_ROW["G"]), (AX[pin], A_ROW["G"])], GND)
top_sensor("A3", S2X + 60, S2X + 30, S2X + 120, 206, SPOTC["S2"])
top_sensor("A4", S3X + 60, S3X + 20, S3X + 40, 224, SPOTC["S3"])      # FC-51: VCC, GND, OUT
top_sensor("A5", S4X + 20, S4X + 40, S4X + 60, 242, SPOTC["S4"])      # KY-033: S, V+, G

# LED cathodes -> rails
for c in RGB_C:
    path([(BBX(c + 1), ROW["a"]), (BBX(c + 1), T_N)], GND, 3)
for a in W_TOP:
    path([(BBX(a + 1), ROW["a"]), (BBX(a + 1), T_N)], GND, 3)
for a in W_BOT:
    path([(BBX(a + 1), ROW["j"]), (BBX(a + 1), B_N)], GND, 3)

# servos (below)
ORANGE, RED, BROWN = "#f59e0b", "#dc2626", "#7c2d12"
ENT, EXT, SVY = 790 + O, 900 + O, 780
path([(ENT + 24, SVY), (ENT + 24, 720), (DX["D7"], 720), (DX["D7"], D_ROW["S"])], ORANGE)
path([(ENT + 12, SVY), (ENT + 12, 900), (BBX(1), 900), (BBX(1), B_P)], RED)
path([(ENT, SVY), (ENT, 910), (BBX(2), 910), (BBX(2), B_N)], BROWN)
path([(EXT + 24, SVY), (EXT + 24, 745), (DX["D6"], 745), (DX["D6"], D_ROW["S"])], ORANGE)
path([(EXT + 12, SVY), (EXT + 12, 920), (BBX(3), 920), (BBX(3), B_P)], RED)
path([(EXT, SVY), (EXT, 930), (BBX(4), 930), (BBX(4), B_N)], BROWN)

# buzzer -> D5
BZX, BZY = 980 + O + 40, 700
path([(BZX, BZY), (BZX, 665), (DX["D5"], 665), (DX["D5"], D_ROW["S"])], "#db2777")
path([(BZX + 20, BZY), (BZX + 20, 675), (DX["D5"] - 10, 675), (DX["D5"] - 10, D_ROW["V"]), (DX["D5"], D_ROW["V"])], V5)
path([(BZX + 40, BZY), (BZX + 40, 685), (DX["D5"] + 10, 685), (DX["D5"] + 10, D_ROW["G"]), (DX["D5"], D_ROW["G"])], GND)

# entry ultrasonic -> D2/D3
USX, USY = 1160 + O + 40, 640
pv, pt, pe, pg = USX + 30, USX + 60, USX + 90, USX + 120
path([(pt, USY), (pt, 600), (DX["D2"], 600), (DX["D2"], D_ROW["S"])], "#2563eb")
path([(pe, USY), (pe, 610), (DX["D3"], 610), (DX["D3"], D_ROW["S"])], "#7c3aed")
path([(pv, USY), (pv, 620), (DX["D2"] - 10, 620), (DX["D2"] - 10, D_ROW["V"]), (DX["D2"], D_ROW["V"])], V5)
path([(pg, USY), (pg, 630), (DX["D2"] + 10, 630), (DX["D2"] + 10, D_ROW["G"]), (DX["D2"], D_ROW["G"])], GND)

# exit ultrasonic -> A0/A1
EUX, EUY = 900, 200
ev, et, ee, eg = EUX + 30, EUX + 60, EUX + 90, EUX + 120
path([(et, EUY), (et, 215), (AX["A0"], 215), (AX["A0"], A_ROW["S"])], "#0891b2")
path([(ee, EUY), (ee, 225), (AX["A1"], 225), (AX["A1"], A_ROW["S"])], "#9333ea")
path([(ev, EUY), (ev, 235), (AX["A0"] - 10, 235), (AX["A0"] - 10, A_ROW["V"]), (AX["A0"], A_ROW["V"])], V5)
path([(eg, EUY), (eg, 245), (AX["A0"] + 10, 245), (AX["A0"] + 10, A_ROW["G"]), (AX["A0"], A_ROW["G"])], GND)

# ---------------- hops ----------------
hsegs = []
for pi, (pts, *_ ) in enumerate(paths):
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        if y1 == y2 and x1 != x2:
            hsegs.append((min(x1, x2), max(x1, x2), y1, pi))
for y in (T_P, T_N, B_P, B_N):
    hsegs.append((BBX(1) - 10, BBX(NCOL) + 10, y, -1))
def hops_for(pi, pts):
    hs = []
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        if x1 == x2 and y1 != y2:
            lo, hi = min(y1, y2), max(y1, y2)
            for a, b, y, pj in hsegs:
                if pj != pi and a < x1 < b and lo < y < hi:
                    hs.append((x1, y))
    return hs
def d_with_hops(pts, hops, r=6):
    d = f"M{pts[0][0]},{pts[0][1]}"
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        if x1 == x2:
            s = 1 if y2 > y1 else -1
            for _, hy in sorted([h for h in hops if h[0] == x1 and min(y1, y2) < h[1] < max(y1, y2)], key=lambda h: h[1] * s):
                d += f" L{x1},{hy - s * r} A{r},{r} 0 0 {0 if s > 0 else 1} {x1},{hy + s * r}"
        d += f" L{x2},{y2}"
    return d

# ---------------- draw ----------------
W, H = 1760, 1000
add(f'<rect width="{W}" height="{H}" fill="#ffffff"/>')
text(30, 40, "Automated parking — Arduino UNO + Sensor Shield V5 + breadboard", 20, weight="800")
text(30, 62, "4 RGB spot LEDs (green leg used) · 5 white path LEDs · Fritzing-style top view", 13, color="#64748b", weight="600")

# breadboard
rect(30, 160, BBX(NCOL) + 30, 345, "#f5f5f4", "#d6d3d1", rx=10)
rect(30, 336, BBX(NCOL) + 30, 8, "#e7e5e4", rx=0, sw=0)
for y, c in ((T_P - 10, V5), (T_N + 10, "#2563eb"), (B_P - 10, V5), (B_N + 10, "#2563eb")):
    add(f'<line x1="44" y1="{y}" x2="{BBX(37)}" y2="{y}" stroke="{c}" stroke-width="2"/>')
for c in range(1, 38):
    for y in list(ROW.values()) + [T_P, T_N, B_P, B_N]:
        add(f'<rect x="{BBX(c)-3}" y="{y-3}" width="6" height="6" rx="1" fill="#a8a29e"/>')
    if c == 1 or c % 5 == 0:
        text(BBX(c), 154, str(c), 9, "middle", "#78716c", "700")
for r, y in ROW.items():
    text(40, y + 4, r, 9, "middle", "#78716c", "700")
text(26, T_P + 4, "+", 13, "end", V5, "800"); text(26, T_N + 4, "−", 13, "end", "#2563eb", "800")
text(26, B_P + 4, "+", 13, "end", V5, "800"); text(26, B_N + 4, "−", 13, "end", "#2563eb", "800")
text(30, 84, "Breadboard: + rails = 5V from MB102 (servos + W1) · − rails = GND (LED cathodes, servos, Arduino via D4-G)", 11, color="#475569", weight="700")

# MB102
mx = BBX(38) - 8
rect(mx, 164, 60, 337, "#1f2937", "#0f172a", rx=6)
text(mx + 34, 330, "MB102", 12, "middle", "#f9fafb", "800", rot=90)
text(mx + 16, 250, "5V", 10, "middle", "#fca5a5", "800"); text(mx + 16, 420, "5V", 10, "middle", "#fca5a5", "800")
for y in (T_P, T_N, B_P, B_N):
    dot(mx + 6, y, "#fbbf24", 3)
rect(900, 16, 170, 56, "#f1f5f9", "#334155", rx=8)
text(985, 40, "5V 2A adapter", 13, "middle", weight="800"); text(985, 58, "→ MB102 USB input", 11, "middle", "#475569")
add(f'<path d="M900,44 C 840,44 860,120 {mx + 30},164" fill="none" stroke="#111" stroke-width="6"/>')

# resistors (220 ohm, across the centre gap)
def resistor(c):
    add(f'<line x1="{BBX(c)}" y1="{ROW["e"]}" x2="{BBX(c)}" y2="{ROW["f"]}" stroke="#9ca3af" stroke-width="2"/>')
    rect(BBX(c) - 6, ROW["e"] + 6, 12, 28, "#e9d5a7", "#a16207", rx=5, sw=1.2)
    for i, bc in enumerate(["#dc2626", "#dc2626", "#7c2d12"]):
        add(f'<rect x="{BBX(c)-6}" y="{ROW["e"] + 10 + i * 6}" width="12" height="3" fill="{bc}"/>')

for k, c in enumerate(RGB_C):
    resistor(c + 2)
    add(f'<ellipse cx="{BBX(c) + 30}" cy="{ROW["c"]}" rx="38" ry="12" fill="#f8fafc" stroke="#64748b" stroke-width="2"/>')
    for i, col in enumerate(["#dc2626", GND, "#16a34a", "#2563eb"]):
        dot(BBX(c + i), ROW["c"], col, 3.5)
    text(BBX(c) + 30, ROW["c"] - 18, f"S{k+1} (RGB)", 11, "middle", "#14532d", "800")
    text(BBX(c), ROW["d"] + 4, "R", 8, "middle", "#dc2626", "800"); text(BBX(c + 3), ROW["d"] + 4, "B", 8, "middle", "#2563eb", "800")
for k, a in enumerate(W_TOP):
    resistor(a)
    add(f'<ellipse cx="{BBX(a) + 10}" cy="{ROW["c"]}" rx="17" ry="11" fill="#fefce8" stroke="#a16207" stroke-width="2"/>')
    dot(BBX(a), ROW["c"], "#a16207", 3); dot(BBX(a + 1), ROW["c"], GND, 3)
    text(BBX(a) + 10, ROW["c"] - 18, "W1 (5V)" if k == 0 else f"W{k+1}", 11, "middle", "#713f12", "800")
for k, a in enumerate(W_BOT):
    resistor(a)
    add(f'<ellipse cx="{BBX(a) + 10}" cy="{ROW["h"]}" rx="17" ry="11" fill="#fefce8" stroke="#a16207" stroke-width="2"/>')
    dot(BBX(a), ROW["h"], "#a16207", 3); dot(BBX(a + 1), ROW["h"], GND, 3)
    text(BBX(a) + 10, ROW["h"] + 26, f"W{k+4}", 11, "middle", "#713f12", "800")
text(BBX(20) + 14, 305, "R and B legs: not connected", 10, "start", "#64748b", "700")
text(BBX(20) + 14, ROW["e"] + 30, "220 Ω ×9", 10, "start", "#713f12", "800")

# Arduino + shield
rect(UX0, UY0, UX1 - UX0, UY1 - UY0, "#0e7490", "#155e75", rx=14, sw=2)
rect(UX0 + 30, UY0 + 12, UX1 - UX0 - 50, UY1 - UY0 - 24, "#1e3a8a", "#172554", rx=10)
text(UX0 + 270, 420, "Arduino UNO", 16, "middle", "#e0f2fe", "800")
text(UX0 + 270, 442, "+ Sensor Shield V5 (mounted)", 13, "middle", "#bfdbfe", "700")
text(UX0 + 270, 462, "SEL jumper ON (V = Arduino 5V)", 11, "middle", "#93c5fd", "700")
rect(UX0 - 18, 300, 46, 44, "#cbd5e1", "#64748b", rx=4)
text(UX0 + 40, 278, "USB → PC (power + upload)", 11, "start", "#e0f2fe", "800")
rect(UX0 - 14, 470, 40, 40, "#111827", rx=4)
HC = {"G": "#111827", "V": "#dc2626", "S": "#facc15"}
for n in range(14):
    x = DX[f"D{n}"]
    for r, y in D_ROW.items():
        add(f'<rect x="{x-6}" y="{y-6}" width="12" height="12" rx="2" fill="{HC[r]}" stroke="#0f172a" stroke-width="1"/>')
    text(x, 494, f"D{n}", 9, "middle", "#e0f2fe", "800")
for r, y in D_ROW.items():
    text(DX["D0"] + 18, y + 4, r, 11, "start", "#e0f2fe", "800")
for k in range(6):
    x = AX[f"A{k}"]
    for r, y in A_ROW.items():
        add(f'<rect x="{x-6}" y="{y-6}" width="12" height="12" rx="2" fill="{HC[r]}" stroke="#0f172a" stroke-width="1"/>')
    text(x, 352, f"A{k}", 9, "middle", "#e0f2fe", "800")
for r, y in A_ROW.items():
    text(AX["A5"] + 18, y + 4, r, 11, "start", "#e0f2fe", "800")

def hcsr04(x, y, title, pins_down):
    rect(x, y - 70 if pins_down else y, 150, 70, "#1d4ed8", "#1e3a8a", rx=6)
    cy = y - 35 if pins_down else y + 35
    for cx in (x + 40, x + 110):
        add(f'<circle cx="{cx}" cy="{cy}" r="24" fill="#cbd5e1" stroke="#64748b" stroke-width="2"/><circle cx="{cx}" cy="{cy}" r="15" fill="#334155"/>')
    text(x + 75, (y - 78) if pins_down else (y + 88), title, 13, "middle", "#1e3a8a", "800")
    for i, nm in enumerate(["VCC", "Trig", "Echo", "GND"]):
        text(x + 30 + 30 * i, (y - 4) if pins_down else (y + 16), nm, 8, "middle", "#e0f2fe", "800")
hcsr04(EUX, EUY, "HC-SR04 EXIT", True)
hcsr04(USX, USY, "HC-SR04 ENTRY", False)

def servo(x, title):
    rect(x - 8, SVY + 10, 100, 50, "#2563eb", "#1e3a8a", rx=6)
    add(f'<circle cx="{x + 62}" cy="{SVY + 35}" r="14" fill="#f8fafc"/>')
    add(f'<rect x="{x + 56}" y="{SVY + 4}" width="12" height="62" rx="5" fill="#f8fafc"/>')
    rect(x - 6, SVY - 2, 36, 12, "#111827", rx=2)
    text(x + 42, SVY + 82, title, 12, "middle", "#1e3a8a", "800")
    text(x + 42, SVY + 96, "brown · red · orange", 9, "middle", "#64748b", "700")
servo(ENT, "SG90 ENTRY")
servo(EXT, "SG90 EXIT")

# spot sensors
def joined_hcsr04(x, y, title, pins_down):
    hcsr04(x, y, title, pins_down)
    py = y if pins_down else y
    add(f'<path d="M{x+60},{py} q15,{-14 if pins_down else 14} 30,0" fill="none" stroke="#f59e0b" stroke-width="3"/>')
    text(x + 75, (y + 26) if pins_down else (y - 8), "Trig+Echo joined", 9, "middle", "#b45309", "800")
joined_hcsr04(S1X, S1Y, "S1 · HC-SR04 (spot)", False)
joined_hcsr04(S2X, TOPY, "S2 · HC-SR04 (spot)", True)
rect(S3X, TOPY - 60, 100, 60, "#1d4ed8", "#1e3a8a", rx=6)
add(f'<circle cx="{S3X+80}" cy="{TOPY-40}" r="8" fill="#e5e7eb"/><circle cx="{S3X+80}" cy="{TOPY-20}" r="8" fill="#111827"/>')
for i, nm in enumerate(["VCC", "GND", "OUT"]):
    text(S3X + 20 + 20 * i, TOPY - 4, nm, 7, "middle", "#e0f2fe", "800")
text(S3X + 50, TOPY - 68, "S3 · FC-51", 12, "middle", "#1e3a8a", "800")
rect(S4X, TOPY - 60, 100, 60, "#18181b", "#09090b", rx=6)
add(f'<circle cx="{S4X+80}" cy="{TOPY-40}" r="7" fill="#2563eb"/><circle cx="{S4X+80}" cy="{TOPY-22}" r="7" fill="#111827" stroke="#52525b"/>')
for i, nm in enumerate(["S", "V+", "G"]):
    text(S4X + 20 + 20 * i, TOPY - 4, nm, 7, "middle", "#fafafa", "800")
text(S4X + 50, TOPY - 68, "S4 · KY-033", 12, "middle", "#18181b", "800")

rect(BZX - 15, BZY, 70, 46, "#27272a", "#09090b", rx=5)
add(f'<circle cx="{BZX + 20}" cy="{BZY + 30}" r="11" fill="#0a0a0a" stroke="#52525b"/>')
for i, nm in enumerate(["S", "+", "−"]):
    text(BZX + 20 * i, BZY + 12, nm, 9, "middle", "#fafafa", "800")
text(BZX + 20, BZY + 62, "Buzzer HW-508", 12, "middle", "#27272a", "800")

for pi, (pts, color, w) in enumerate(paths):
    d = d_with_hops(pts, hops_for(pi, pts))
    add(f'<path d="{d}" fill="none" stroke="#fff" stroke-width="{w + 4}" stroke-linejoin="round" stroke-linecap="round"/>')
    add(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round"/>')
    dot(*pts[0], color, 4); dot(*pts[-1], color, 4)

text(30, 985, "● = wire end plugged in · ⌒ = wires cross, not connected · Shield headers: G (black) = GND, V (red) = 5V, S (yellow) = signal", 12, color="#475569", weight="700")
open(OUT, "w", encoding="utf-8").write(f'<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" font-family="{FONT}">' + "".join(o) + "</svg>")
print("ok")
