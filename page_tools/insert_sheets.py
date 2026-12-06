import sys, json, os
page_path, d = sys.argv[1], sys.argv[2]
t = open(page_path, encoding="utf-8").read()
sheets = json.load(open(os.path.join(d, "esp32-sheets.json"), encoding="utf-8"))
html = ['<section><h2>Wiring — 5 sheets</h2><p>Wire one sheet at a time, in order, and tick each wire. The ESP32 header pins used on each sheet are outlined in yellow. '
        'Signals always go to the <b>S</b> pin of the expansion-board header.</p><nav class="sheetnav">' +
        "".join(f'<a href="#sheet-{sid}">{title}</a>' for sid, title, _, _ in sheets) + '</nav></section>']
for sid, title, sub, rows in sheets:
    svg = open(os.path.join(d, f"esp32-{sid}.svg"), encoding="utf-8").read()
    tr = "".join(f"<tr><td><input type=checkbox></td><td>{a}</td><td><b>{b}</b></td></tr>" for a, b in rows)
    html.append(f'<section id="sheet-{sid}"><h2>{title}</h2><p>{sub}</p>{svg}'
                f'<table><tr><th></th><th>From</th><th>To</th></tr>{tr}</table></section>')
a = t.index('<section><h2>Wiring diagram</h2>')
b = t.index('</section>', a) + len('</section>')
t = t[:a] + "".join(html) + t[b:]
t = t.replace("</style>", ".sheetnav{display:flex;flex-wrap:wrap;gap:8px}.sheetnav a{background:#eef2ff;border:1px solid #c7d2fe;border-radius:999px;padding:5px 12px;color:#3730a3;font-weight:700;text-decoration:none;font-size:13px}</style>", 1)
t = t.replace("<h2>Pin-by-pin wiring table</h2>", "<h2>Complete pin-by-pin table (all sheets)</h2>")
open(page_path, "w", encoding="utf-8").write(t)
print("ok")
