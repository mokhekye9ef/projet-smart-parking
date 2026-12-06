import sys, html, os
page, base = sys.argv[1], sys.argv[2]
t = open(page, encoding="utf-8").read()
TESTS = {
 "gates": ("test2_gate_sensors", [
   ("Nothing in front of the sensors", "ENTRY and EXIT show a distance (about 20–400 cm)"),
   ("Hand 5 cm in front of the entry sensor", "ENTRY drops under 10 cm and shows <b>CAR</b>"),
   ("Hand 5 cm in front of the exit sensor", "EXIT drops under 10 cm and shows <b>CAR</b>")],
   [("<b>no echo</b> all the time", "ECHO divider wiring (1 kΩ c→c+2, 2 kΩ, GND jumper), or VCC not on the V pin (5V, JUMP on 5V)"),
    ("Value never changes", "Trig and Echo swapped, or wrong GPIO header"),
    ("ENTRY moves when you test EXIT", "the Trig wires of the two sensors are swapped")]),
 "spots": ("test3_spot_sensors", [
   ("Spots empty", "S1 to S4 show <b>free</b>"),
   ("Toy car / hand at S1 or S2 (under 8 cm)", "that spot shows <b>CAR</b> with its distance"),
   ("Toy car at S3 (FC-51)", "S3 shows <b>CAR</b> (raw=0) and the small LED on the FC-51 lights"),
   ("Toy car about 10–20 cm in front of S4 (Sharp)", "S4 mV goes up (about 1400–2300 mV) and shows <b>CAR</b>")],
   [("S3 always CAR or never CAR", "turn the blue potentiometer on the FC-51"),
    ("S4 always about 0 mV", "Sharp not powered: red on D33 V (5V, JUMP on 5V), black on G, yellow on S"),("S4 CAR when the spot is empty", "something else is within ~20 cm: raise S4_CAR_MV, or keep the sensor 10–80 cm from the car (below 10 cm it reads wrong)"),
    ("S1 / S2 show -1 cm", "check the ECHO divider on columns 13–16 / 18–21")]),
 "actuators": ("test4_servos_buzzer", [
   ("1 beep", "entry barrier opens (90°), then closes"),
   ("2 beeps", "exit barrier opens, then closes"),
   ("Serial Monitor", "prints each action")],
   [("Servos do not move", "JUMP is not on 5V, or the plug is reversed (brown must be on G)"),
    ("ESP32 restarts when a servo moves", "use a 5V 2A charger on the USB-C 5V port"),
    ("No sound", "buzzer + on the 3.3V rail and S on GPIO25; swap + and − if needed"),
    ("Beeps never stop", "the buzzer module is active-low: tell me and the code will be inverted")]),
 "leds": ("test5_leds", [
   ("Always", "W1 (entrance) is ON"),
   ("Step by step (1 s each)", "S1, S2, S3, S4 green, then W2, W3, then W4 + W5 together"),
   ("End of the loop", "everything ON for 2 s, then OFF for 1 s")],
   [("A green LED lights blue or red", "the RGB leg order differs: move the resistor to the leg that gives green"),
    ("LED very dim", "use 100 Ω (or two 220 Ω in parallel) instead of 220 Ω"),
    ("LED never lights", "LED reversed (long leg of a white LED = +), or its cathode jumper to the GND rail is missing")]),
}
for sid, (folder, expect, fix) in TESTS.items():
    code = open(os.path.join(base, folder, folder + ".ino"), encoding="utf-8").read()
    ex = "".join(f"<tr><td>{a}</td><td>{b}</td></tr>" for a, b in expect)
    fx = "".join(f"<tr><td>{a}</td><td>{b}</td></tr>" for a, b in fix)
    block = f"""<div class="testbox"><h3>✔ Test this step before going on — {folder}.ino</h3>
<p>Upload it (board <b>ESP32 Dev Module</b>, hold <b>BOOT</b> at "Connecting…"), then open the Serial Monitor at <b>115200</b>.</p>
<button class="copy" onclick="navigator.clipboard.writeText(this.nextElementSibling.innerText);this.textContent='Copied ✓'">Copy code</button>
<pre class="code">{html.escape(code)}</pre>
<table><tr><th>Do this</th><th>You should see</th></tr>{ex}</table>
<table><tr><th>If it does not work</th><th>Check</th></tr>{fx}</table></div>"""
    a = t.index(f'<section id="sheet-{sid}">')
    old = t.find('<div class="testbox">', a)
    end = t.index("</section>", a)
    if old != -1 and old < end:
        t = t[:old] + t[end:]
        end = t.index("</section>", a)
    t = t[:end] + block + t[end:]
css = (".testbox{margin-top:16px;border:2px solid #86efac;background:#f0fdf4;border-radius:12px;padding:14px 16px}"
       ".testbox h3{margin:0 0 6px;color:#166534;font-size:16px}.testbox table{margin-top:10px;background:#fff}"
       ".code{background:#0f172a;color:#e2e8f0;padding:12px 14px;border-radius:8px;overflow:auto;max-height:340px;font-size:12.5px;line-height:1.45}"
       ".copy{float:right;padding:5px 10px;font-size:12px}")
if ".testbox{" not in t:
    t = t.replace("</style>", css + "</style>", 1)
open(page, "w", encoding="utf-8").write(t)
print("ok")
