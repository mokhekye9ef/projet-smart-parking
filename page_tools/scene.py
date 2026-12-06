# U-shaped parking scene (top view, wide format), shared by the interactive page and the animated SVG
# Road: entry lane down on the left -> horizontal aisle -> exit lane up on the right.
# The 3 spots are at the bottom of the image, just below the aisle.
import random

VW, VH = 760, 520
LEFT_X, RIGHT_X, AISLE_Y = 110, 650, 330
SPOT_X = [260, 380, 500]                 # spot centres
SPOT_TOP, SPOT_BOTTOM = 382, 512
SPOT_PARK_Y = 450
WHITE_POS = [(LEFT_X, 125), (SPOT_X[0], AISLE_Y), (SPOT_X[1], AISLE_Y), (SPOT_X[2], AISLE_Y), (RIGHT_X, 200)]
RGB_POS = [(x - 36, 496) for x in SPOT_X]
SENS_POS = [(x + 24, 496) for x in SPOT_X]
SENS_TYPE = ["HC-SR04", "FC-51", "Sharp IR"]

def flowers():
    random.seed(7)
    out = []
    cols = ["#f472b6", "#facc15", "#ffffff", "#c084fc", "#fb7185", "#fde047"]
    def ok(x, y):
        left = LEFT_X - 56 < x < LEFT_X + 56 and y < AISLE_Y + 56
        right = RIGHT_X - 56 < x < RIGHT_X + 56 and y < AISLE_Y + 56
        aisle = AISLE_Y - 56 < y < AISLE_Y + 56 and LEFT_X - 56 < x < RIGHT_X + 56
        spots = SPOT_X[0] - 70 < x < SPOT_X[2] + 70 and y > AISLE_Y + 40
        return not (left or right or aisle or spots)
    for _ in range(420):
        x, y = random.uniform(5, VW - 5), random.uniform(5, VH - 5)
        if not ok(x, y): continue
        c = random.choice(cols); r = random.uniform(3, 5.5)
        out.append(f'<g opacity=".95"><circle cx="{x-r*.7:.1f}" cy="{y:.1f}" r="{r*.75:.1f}" fill="{c}"/><circle cx="{x+r*.7:.1f}" cy="{y:.1f}" r="{r*.75:.1f}" fill="{c}"/>'
                   f'<circle cx="{x:.1f}" cy="{y-r*.7:.1f}" r="{r*.75:.1f}" fill="{c}"/><circle cx="{x:.1f}" cy="{y+r*.7:.1f}" r="{r*.75:.1f}" fill="{c}"/>'
                   f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r*.45:.1f}" fill="#f59e0b"/></g>')
    for _ in range(110):
        x, y = random.uniform(5, VW - 5), random.uniform(5, VH - 5)
        if not ok(x, y): continue
        out.append(f'<ellipse cx="{x:.1f}" cy="{y:.1f}" rx="7" ry="3" fill="#4d7c0f" opacity=".5" transform="rotate({random.uniform(0,180):.0f} {x:.1f} {y:.1f})"/>')
    return "".join(out)

def scene(svg_id="lot", extra_defs=""):
    road = f"M{LEFT_X},-20 V{AISLE_Y} H{RIGHT_X} V-20"
    s = [f'<svg id="{svg_id}" viewBox="0 0 {VW} {VH}" xmlns="http://www.w3.org/2000/svg" font-family="Segoe UI, Arial, sans-serif">',
         '<defs><filter id="glow" x="-100%" y="-100%" width="300%" height="300%"><feGaussianBlur stdDeviation="5"/></filter>' + extra_defs + '</defs>',
         f'<rect width="{VW}" height="{VH}" fill="#86c96a"/>', flowers(),
         f'<path d="{road}" fill="none" stroke="#4b5563" stroke-width="92" stroke-linejoin="round"/>',
         f'<path d="{road}" fill="none" stroke="#e5e7eb" stroke-width="2.5" stroke-dasharray="14 12" stroke-linejoin="round" opacity=".7"/>',
         f'<rect x="{SPOT_X[0]-66}" y="{AISLE_Y+44}" width="{SPOT_X[2]-SPOT_X[0]+132}" height="{VH-AISLE_Y-44}" fill="#6b7280"/>']
    for i, x in enumerate(SPOT_X):
        s.append(f'<rect id="spot{i}" x="{x-60}" y="{SPOT_TOP}" width="120" height="{SPOT_BOTTOM-SPOT_TOP}" fill="none" stroke="#f8fafc" stroke-width="4"/>')
        s.append(f'<text x="{x}" y="{SPOT_TOP+56}" font-size="34" font-weight="800" fill="#e5e7eb" text-anchor="middle" opacity=".45">P{i+1}</text>')
    s.append('<path id="arrow" d="" fill="none" stroke="#fde047" stroke-width="6" stroke-dasharray="14 10" stroke-linecap="round" opacity="0"/>')
    for i, (x, y) in enumerate(SENS_POS):
        s.append(f'<g><rect id="sens{i}" x="{x-24}" y="{y-8}" width="48" height="16" rx="4" fill="#1d4ed8" stroke="#e5e7eb" stroke-width="1.2"/>'
                 f'<text x="{x}" y="{y+4}" font-size="8.5" font-weight="800" fill="#fff" text-anchor="middle">{SENS_TYPE[i]}</text></g>')
    for i, (x, y) in enumerate(RGB_POS):
        s.append(f'<circle id="rgbhalo{i}" cx="{x}" cy="{y}" r="17" fill="#3b82f6" filter="url(#glow)" opacity=".9"/>'
                 f'<circle id="rgb{i}" cx="{x}" cy="{y}" r="9" fill="#3b82f6" stroke="#e5e7eb" stroke-width="2"/>')
    for i, (x, y) in enumerate(WHITE_POS):
        side = i in (1, 2, 3)
        s.append(f'<circle id="whalo{i}" cx="{x}" cy="{y}" r="16" fill="#fffbe6" filter="url(#glow)" opacity=".95"/>'
                 f'<circle id="w{i}" cx="{x}" cy="{y}" r="8" fill="#fffbe6" stroke="#e5e7eb" stroke-width="2"/>'
                 f'<text x="{x + (0 if side else 22)}" y="{y + (-16 if side else 4)}" font-size="11" font-weight="800" fill="#f1f5f9" text-anchor="middle">W{i+1}</text>')
    L0, L1, R0, R1 = LEFT_X - 46, LEFT_X + 46, RIGHT_X - 46, RIGHT_X + 46
    s.append(f'<rect x="{L1+2}" y="32" width="26" height="16" rx="3" fill="#1d4ed8" stroke="#e5e7eb"/><line id="beamIn" x1="{L1+2}" y1="40" x2="{L0}" y2="40" stroke="#38bdf8" stroke-width="3" stroke-dasharray="6 5" opacity="0"/>')
    s.append(f'<rect x="{R0-28}" y="97" width="26" height="16" rx="3" fill="#1d4ed8" stroke="#e5e7eb"/><line id="beamOut" x1="{R0-2}" y1="105" x2="{R1}" y2="105" stroke="#38bdf8" stroke-width="3" stroke-dasharray="6 5" opacity="0"/>')
    s.append(f'<rect x="{L0-16}" y="62" width="18" height="18" rx="3" fill="#2563eb"/>'
             f'<rect id="armIn" x="{L0-2}" y="67" width="96" height="8" rx="3" fill="#ef4444" stroke="#fff" stroke-width="1" style="transform-box:view-box;transform-origin:{L0-7}px 71px;transition:transform .6s"/>')
    s.append(f'<rect x="{R1-2}" y="62" width="18" height="18" rx="3" fill="#2563eb"/>'
             f'<rect id="armOut" x="{R0-2}" y="67" width="96" height="8" rx="3" fill="#ef4444" stroke="#fff" stroke-width="1" style="transform-box:view-box;transform-origin:{R1+7}px 71px;transition:transform .6s"/>')
    s.append('<g><circle cx="28" cy="170" r="15" fill="#18181b"/><circle cx="28" cy="170" r="4" fill="#52525b"/>'
             '<circle id="buzzWave" cx="28" cy="170" r="24" fill="none" stroke="#f59e0b" stroke-width="3" opacity="0"/></g>')
    s.append(f'<text x="{LEFT_X}" y="18" font-size="13" font-weight="800" fill="#fff" text-anchor="middle">ENTRY ↓</text>')
    s.append(f'<text x="{RIGHT_X}" y="18" font-size="13" font-weight="800" fill="#fff" text-anchor="middle">EXIT ↑</text>')
    # iPhone camera (looks at the plate of the waiting car) + view cone
    s.append(f'<path id="camCone" d="M34,52 L{LEFT_X-30},-6 L{LEFT_X+30},-6 Z" fill="#38bdf8" opacity="0"/>'
             '<g><rect x="12" y="32" width="24" height="42" rx="5" fill="#0f172a" stroke="#94a3b8" stroke-width="1.5"/>'
             '<circle cx="24" cy="40" r="3.5" fill="#38bdf8"/><text x="24" y="88" font-size="9" font-weight="800" fill="#fff" text-anchor="middle">iPhone</text></g>')
    # LCD 1602 at the entry
    s.append(f'<g><rect x="{LEFT_X+60}" y="62" width="176" height="56" rx="6" fill="#166534" stroke="#14532d" stroke-width="2"/>'
             f'<rect x="{LEFT_X+68}" y="69" width="160" height="42" rx="3" fill="#1d4ed8"/>'
             f'<text id="lcd1" x="{LEFT_X+76}" y="86" font-size="12.5" font-family="Consolas, monospace" font-weight="700" fill="#dbeafe">Approchez-vous</text>'
             f'<text id="lcd2" x="{LEFT_X+76}" y="104" font-size="12.5" font-family="Consolas, monospace" font-weight="700" fill="#dbeafe">jusqu\'a sonnerie</text>'
             f'<text x="{LEFT_X+148}" y="132" font-size="9" font-weight="800" fill="#14532d" text-anchor="middle">LCD 1602</text></g>')
    s.append('<g id="cars"></g>')
    return "".join(s)

ARM_IN_PIVOT = (LEFT_X - 53, 71)
ARM_OUT_PIVOT = (RIGHT_X + 53, 71)
CAR = ('<rect x="-30" y="-15" width="60" height="30" rx="8" fill="{col}" stroke="#111827" stroke-width="1.5"/>'
       '<rect x="5" y="-11" width="12" height="22" rx="3" fill="#1e293b" opacity=".85"/><rect x="-22" y="-10" width="8" height="20" rx="3" fill="#1e293b" opacity=".6"/>'
       '<circle cx="28" cy="-9" r="2.5" fill="#fef9c3"/><circle cx="28" cy="9" r="2.5" fill="#fef9c3"/>')
