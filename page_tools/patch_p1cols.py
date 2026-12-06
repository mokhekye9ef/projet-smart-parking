import sys
scr = sys.argv[1]
def patch(path, pairs):
    t = open(path, encoding="utf-8").read()
    for a, b in pairs:
        if a not in t: raise SystemExit(f"missing in {path}: {a[:70]}")
        t = t.replace(a, b)
    open(path, "w", encoding="utf-8").write(t)
patch(scr + r"\gen_sheets3.py", [
 ('us_wiring(s, p1, 13, "D26", "VN", "#14b8a6", "#8b5cf6")', 'us_wiring(s, p1, 18, "D26", "VN", "#14b8a6", "#8b5cf6")'),
 ("Echo → divider (cols 13–16) → GPIO39 (VN)", "Echo → divider (cols 18–21) → GPIO39 (VN)"),
 ('("P1 Echo", "a13 · 1 kΩ c13→c15 · 2 kΩ e15→e16 · jumper a16→GND · a15 → GPIO39 (VN) S")',
  '("P1 Echo", "a18 · 1 kΩ c18→c20 · 2 kΩ e20→e21 · jumper a21→GND · a20 → GPIO39 (VN) S")'),
 ("columns 3–16: ECHO dividers", "columns 3–11 and 18–21: ECHO dividers"),
])
patch(scr + r"\build_page.py", [
 ('("3 · P1 HC-SR04", "Echo", "Breadboard a13", "MF")', '("3 · P1 HC-SR04", "Echo", "Breadboard a18", "MF")'),
 ('("3 · P1 divider", "Breadboard a15", "GPIO39 (VN) header S", "MF")', '("3 · P1 divider", "Breadboard a20", "GPIO39 (VN) header S", "MF")'),
 ('("3 · P1 divider", "Breadboard a16", "Top − rail (GND)", "MM")', '("3 · P1 divider", "Breadboard a21", "Top − rail (GND)", "MM")'),
 ('divider on columns 13–16, wire a15 → VN (S pin), GND jumper a16', 'divider on columns 18–21, wire a20 → VN (S pin), GND jumper a21'),
 ("(3 dividers, columns 3–16)", "(3 dividers: columns 3–6, 8–11, 18–21)"),
])
print("ok")
