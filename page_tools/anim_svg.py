# standalone animated prototype (SMIL) - one car cycle, 22 s loop
import sys
sys.path.insert(0, sys.argv[2])
from scene import scene, CAR, SPOT_X, LEFT_X, RIGHT_X, AISLE_Y, SPOT_TOP, SPOT_PARK_Y, ARM_IN_PIVOT, ARM_OUT_PIVOT, VW
OUT = sys.argv[1]
T = 22.0
def kt(*ts): return ";".join(f"{t/T:.4f}" for t in ts)
def disc(target, attr, pairs):
    ts = [p[0] for p in pairs]; vs = [p[1] for p in pairs]
    return f'<animate href="#{target}" attributeName="{attr}" dur="{T}s" repeatCount="indefinite" calcMode="discrete" keyTimes="{kt(*ts)}" values="{";".join(map(str, vs))}"/>'

a = []
BLUE, BLUE_OFF, GREEN = "#3b82f6", "#1e293b", "#22c55e"
pairs = [(0, BLUE)]
t = 4.5; on = False
while t < 11.5:
    pairs.append((round(t, 2), BLUE if on else BLUE_OFF)); on = not on; t += 0.4
pairs += [(11.5, GREEN), (18.0, BLUE)]
a.append(disc("rgb1", "fill", pairs)); a.append(disc("rgbhalo1", "fill", pairs))
a.append(disc("rgbhalo1", "opacity", [(0, .9)] + [(p[0], 0 if p[1] == BLUE_OFF else .9) for p in pairs[1:]]))
for i in (1, 3, 4):
    a.append(disc(f"w{i}", "fill", [(0, "#fffbe6"), (4.5, "#6b7280"), (14.5, "#fffbe6")]))
    a.append(disc(f"whalo{i}", "opacity", [(0, .95), (4.5, 0), (14.5, .95)]))
a.append(disc("spot1", "stroke", [(0, "#f8fafc"), (4.5, "#fde047"), (11.5, "#f8fafc")]))
a.append(f'<path d="M{LEFT_X},125 V{AISLE_Y} H{SPOT_X[1]} V{SPOT_TOP}" fill="none" stroke="#fde047" stroke-width="6" stroke-dasharray="14 10" stroke-linecap="round" opacity="0">'
         f'<animate attributeName="opacity" dur="{T}s" repeatCount="indefinite" calcMode="discrete" keyTimes="{kt(0, 4.5, 11.5)}" values="0;.9;0"/>'
         f'<animate attributeName="stroke-dashoffset" from="48" to="0" dur="0.8s" repeatCount="indefinite"/></path>')
a.append(disc("sens1", "fill", [(0, "#1d4ed8"), (11.5, "#dc2626"), (17.4, "#1d4ed8")]))
a.append(disc("buzzWave", "opacity", [(0, 0), (1.5, 1), (4.5, 0)]))
# LCD messages + camera
a.append(disc("camCone", "opacity", [(0, 0), (1.5, .25), (4.5, 0)]))
a.append(disc("lcd1", "opacity", [(0, 1), (1.5, 0), (8.5, 1)]))
a.append(disc("lcd2", "opacity", [(0, 1), (1.5, 0), (8.5, 1)]))
def lcdtxt(y, s, t0, t1):
    return (f'<text x="{LEFT_X+76}" y="{y}" font-size="12.5" font-family="Consolas, monospace" font-weight="700" fill="#dbeafe" opacity="0">{s}'
            f'<animate attributeName="opacity" dur="{T}s" repeatCount="indefinite" calcMode="discrete" keyTimes="{kt(0, t0, t1)}" values="0;1;0"/></text>')
a += [lcdtxt(86, "Lecture plaque", 1.5, 4.5), lcdtxt(104, "Patientez...", 1.5, 4.5),
      lcdtxt(86, "Bienvenue AB123", 4.5, 8.5), lcdtxt(104, "Votre place: P2", 4.5, 8.5)]
a.append(disc("beamIn", "opacity", [(0, 0), (1.5, 1), (5.4, 0)]))
a.append(disc("beamOut", "opacity", [(0, 0), (20.4, 1), (21.3, 0)]))
px, py = ARM_IN_PIVOT; qx, qy = ARM_OUT_PIVOT
a.append(f'<animateTransform href="#armIn" attributeName="transform" type="rotate" dur="{T}s" repeatCount="indefinite" calcMode="linear" '
         f'keyTimes="{kt(0, 4.5, 5.0, 8.0, 8.5, 22)}" values="0 {px} {py};0 {px} {py};-90 {px} {py};-90 {px} {py};0 {px} {py};0 {px} {py}"/>')
a.append(f'<animateTransform href="#armOut" attributeName="transform" type="rotate" dur="{T}s" repeatCount="indefinite" calcMode="linear" '
         f'keyTimes="{kt(0, 20.5, 21.0, 21.6, 22)}" values="0 {qx} {qy};0 {qx} {qy};90 {qx} {qy};90 {qx} {qy};0 {qx} {qy}"/>')
x2 = SPOT_X[1]
pos = [(0, LEFT_X, -50), (1.5, LEFT_X, 5), (5.0, LEFT_X, 5), (7.6, LEFT_X, AISLE_Y), (9.4, x2, AISLE_Y), (11.5, x2, SPOT_PARK_Y), (17.0, x2, SPOT_PARK_Y),
       (17.8, x2, 400), (18.2, x2, AISLE_Y), (19.6, RIGHT_X, AISLE_Y), (20.4, RIGHT_X, 140), (21.0, RIGHT_X, 140), (22.0, RIGHT_X, -60)]
rot = [(0, 90), (7.6, 0), (9.4, 90), (17.0, -90), (18.2, 0), (19.6, -90)]
car = (f'<g><animateTransform attributeName="transform" type="translate" dur="{T}s" repeatCount="indefinite" calcMode="linear" '
       f'keyTimes="{kt(*[p[0] for p in pos])}" values="{";".join(f"{p[1]} {p[2]}" for p in pos)}"/>'
       f'<g><animateTransform attributeName="transform" type="rotate" dur="{T}s" repeatCount="indefinite" calcMode="discrete" '
       f'keyTimes="{kt(*[r[0] for r in rot])}" values="{";".join(str(r[1]) for r in rot)}"/>{CAR.format(col="#ef4444")}</g></g>')

import re
svg = re.sub(r'style="transform-box:view-box;transform-origin:[^"]*"', "", scene("anim"))
lx = (LEFT_X + RIGHT_X) / 2
legend = (f'<g font-size="11" font-weight="800"><rect x="{lx-160}" y="120" width="320" height="104" rx="10" fill="#ffffff" opacity=".9"/>'
          f'<text x="{lx}" y="140" text-anchor="middle" fill="#111827" font-size="13">Smart Parking — 3 spots</text>'
          f'<circle cx="{lx-140}" cy="160" r="6" fill="#3b82f6"/><text x="{lx-128}" y="164" fill="#334155">blue: free</text>'
          f'<circle cx="{lx-20}" cy="160" r="6" fill="#3b82f6" opacity=".5"/><text x="{lx-8}" y="164" fill="#334155">flashing: assigned</text>'
          f'<circle cx="{lx-140}" cy="182" r="6" fill="#22c55e"/><text x="{lx-128}" y="186" fill="#334155">green: car parked</text>'
          f'<circle cx="{lx-140}" cy="204" r="6" fill="#fffbe6" stroke="#a16207"/><text x="{lx-128}" y="208" fill="#334155">white path: W1 entry · W2–W4 spots · W5 exit</text></g>')
svg = svg.replace('<g id="cars"></g>', legend + car + "".join(a))
open(OUT, "w", encoding="utf-8").write(svg + "</svg>")
print("ok")
