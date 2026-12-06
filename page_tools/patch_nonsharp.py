"""Changes kept on the page besides P3 = Sharp: no animated section, Tunisian plate format"""
import re, os
H = os.path.dirname(os.path.abspath(__file__))
p = os.path.join(H, "build_page.py")
t = open(p, encoding="utf-8").read()
t = re.sub(r'<section id="animated">.*?</section>\s*\n', "", t, flags=re.S)
for a, b in [
    ("<b>EasyOCR</b> (A–Z, 0–9) reads it", "<b>EasyOCR</b> reads the two numbers (the Arabic word تونس in the middle is skipped)"),
    ("format check <code>AB123</code>", "format check <code>199TU199</code> (plate <b>199 تونس 199</b>)"),
    ('"Bienvenue AB123 / Votre place: P2"', '"Bienvenue 199TU199 / Votre place: P2"'),
    ('<code>plate_server.py --add AB123 "Sami"</code>', '<code>plate_server.py --add "199 TU 199" "Sami"</code>'),
]:
    assert a in t, a
    t = t.replace(a, b)
open(p, "w", encoding="utf-8").write(t)
print("ok, animated left:", "animated" in t)
