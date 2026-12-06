"""Smart Parking - laptop side (plate_server.py).

Talks to the ESP32 over the USB cable (the same serial port the Arduino IDE uses),
reads licence plates from the camera with EasyOCR, checks them in a SQLite database
and serves a live dashboard on http://localhost:5000

SERIAL PROTOCOL (115200 baud, one line each) - must match parking_esp32.ino:
  ESP32  -> laptop : "PLATE_REQ 5"          a car is at the entry (request #5)
  laptop -> ESP32  : "RESULT 5 1 AB123"     plate registered    -> the ESP32 picks a free spot and opens
                     "RESULT 5 0 XY999"     plate not registered -> "Plaque inconnue"
  No answer within 8 s                      -> the ESP32 shows "Plaque illisible"
  Every other line from the ESP32 is a debug message; the dashboard uses some of them
  ("Spot P2 occupied", "Plate AB123 accepted -> P2", ...).

The ESP32 chooses the spot and detects "parking full" itself: the laptop only says
whether the plate is registered.

Install:  pip install pyserial opencv-python easyocr
Run:      python plate_server.py --port COM5 --camera 0
          python plate_server.py --port COM5 --camera http://192.168.0.103:4747/video
          python plate_server.py --list-ports
          python plate_server.py --add "TN 123" Sami     (--remove PLATE, --plates)
Close the Arduino Serial Monitor first: only one program can open the port.
"""
import argparse
import datetime as dt
import json
import re
import sqlite3
import threading
import time
from collections import Counter, deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import serial
import serial.tools.list_ports

# ---------- Settings ----------
BAUD = 115200
OCR_DEADLINE_S = 6.0      # the ESP32 gives up after 8 s; keep a margin for the serial answer
VOTES_TO_DECIDE = 2       # same text read on 2 frames -> answer at once
MIN_CONF = 0.4
RESERVE_S = 30            # RESERVE_MS in the sketch
RETENTION_DAYS = 30       # entry log older than this is deleted at start-up (privacy)

# Demo cars put in a NEW database (plates stored without spaces or dashes). Manage them with --add / --remove.
SEED = [("AB123", "Sami"), ("CD456", "Lina"), ("EF789", "Omar")]

lock = threading.Lock()
state = {
    "connected": False,
    "port": "",
    "camera": "not started",
    "ocr": "loading",
    "pending": None,          # {"id": 5, "since": 1712.3} while a car waits at the entry
    "spots": {1: "free", 2: "free", 3: "free"},
    "reserved_at": {},        # spot -> time it was reserved (the ESP32 frees it silently after 30 s)
    "events": deque(maxlen=20),   # decisions shown on the dashboard
    "serial_log": deque(maxlen=40),
}
manual_plate = {}            # request id -> plate typed on the dashboard (demo fallback)


# ---------- Database ----------
class Database:
    def __init__(self, path):
        self.path = path
        with self._con() as con:
            con.execute("CREATE TABLE IF NOT EXISTS plates (plate TEXT PRIMARY KEY, owner TEXT)")
            con.execute("CREATE TABLE IF NOT EXISTS events (t TEXT, plate TEXT, result TEXT)")
            if con.execute("SELECT COUNT(*) FROM plates").fetchone()[0] == 0:   # new database only
                con.executemany("INSERT INTO plates (plate, owner) VALUES (?, ?)", SEED)
            limit = (dt.datetime.now() - dt.timedelta(days=RETENTION_DAYS)).isoformat(" ", "seconds")
            con.execute("DELETE FROM events WHERE t < ?", (limit,))

    def _con(self):
        return sqlite3.connect(self.path)

    def owner(self, plate):
        with self._con() as con:
            row = con.execute("SELECT owner FROM plates WHERE plate = ?", (plate,)).fetchone()
        return row[0] if row else None

    def add(self, plate, owner):
        with self._con() as con:
            con.execute("INSERT OR REPLACE INTO plates (plate, owner) VALUES (?, ?)", (plate, owner))

    def remove(self, plate):
        with self._con() as con:
            return con.execute("DELETE FROM plates WHERE plate = ?", (plate,)).rowcount

    def plates(self):
        with self._con() as con:
            return con.execute("SELECT plate, owner FROM plates ORDER BY plate").fetchall()

    def log(self, plate, result):
        with self._con() as con:
            con.execute("INSERT INTO events VALUES (?, ?, ?)",
                        (dt.datetime.now().isoformat(" ", "seconds"), plate, result))


def norm(text):
    return re.sub(r"[^A-Z0-9]", "", text.upper())


# ---------- Camera + OCR ----------
class PlateReader:
    """Keeps the newest camera frame in memory (IP streams lag if frames are not consumed)
    and runs EasyOCR on demand."""

    def __init__(self, source):
        self.source = int(source) if str(source).isdigit() else source
        self.frame = None
        self.frame_no = 0
        self.cond = threading.Condition()
        self.reader = None
        threading.Thread(target=self._load_ocr, daemon=True).start()
        threading.Thread(target=self._grab, daemon=True).start()

    def _load_ocr(self):
        import easyocr  # slow import (torch): done in the background so the serial link starts at once
        self.reader = easyocr.Reader(["en"], gpu=False, verbose=False)
        set_state(ocr="ready")

    def _grab(self):
        import cv2
        while True:
            cam = cv2.VideoCapture(self.source)
            if not cam.isOpened():
                set_state(camera=f"cannot open {self.source} (retrying)")
                time.sleep(3)
                continue
            set_state(camera=f"ok ({self.source})")
            while True:
                ok, frame = cam.read()
                if not ok:
                    break
                with self.cond:
                    self.frame, self.frame_no = frame, self.frame_no + 1
                    self.cond.notify_all()
                if isinstance(self.source, str) and not self.source.startswith(("http", "rtsp")):
                    time.sleep(0.05)   # image or video file used for testing: don't spin
            cam.release()
            if isinstance(self.source, str) and not self.source.startswith(("http", "rtsp")):
                time.sleep(0.5)        # file: reopen in a loop
            else:
                set_state(camera=f"lost {self.source} (reconnecting)")
                time.sleep(1)

    def _next_frame(self, last_no, timeout):
        with self.cond:
            self.cond.wait_for(lambda: self.frame_no != last_no, timeout=timeout)
            return self.frame, self.frame_no

    def read(self, deadline, stop):
        """Read frames until one text is seen VOTES_TO_DECIDE times, stop() is true or the deadline passes.
        Returns the plate seen most often, or "" if nothing readable."""
        import cv2
        votes, last_no = Counter(), -1
        while time.monotonic() < deadline and not stop():
            if self.reader is None:
                time.sleep(0.1)
                continue
            frame, last_no = self._next_frame(last_no, timeout=0.5)
            if frame is None:
                continue
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            for _, text, conf in self.reader.readtext(gray, allowlist="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-"):
                plate = norm(text)
                if conf >= MIN_CONF and 4 <= len(plate) <= 10:
                    votes[plate] += 1
            if votes and votes.most_common(1)[0][1] >= VOTES_TO_DECIDE:
                break
        return votes.most_common(1)[0][0] if votes else ""


class NoCamera:
    """--camera none: plates are only typed on the dashboard."""

    def read(self, deadline, stop):
        while time.monotonic() < deadline and not stop():
            time.sleep(0.1)
        return ""


# ---------- Shared state ----------
def set_state(**kw):
    with lock:
        state.update(kw)


def add_event(plate, result, owner=None):
    with lock:
        state["events"].appendleft({"t": time.strftime("%H:%M:%S"), "plate": plate or "-",
                                    "owner": owner or "", "result": result})


# ---------- Serial link with the ESP32 ----------
class Esp32Link:
    def __init__(self, port, db, plates):
        self.port, self.db, self.plates = port, db, plates
        self.ser = None
        self.write_lock = threading.Lock()

    def send(self, line):
        with self.write_lock:
            if self.ser:
                self.ser.write((line + "\n").encode())
        with lock:
            state["serial_log"].appendleft(f"{time.strftime('%H:%M:%S')}  >> {line}")

    def run(self):
        while True:
            try:
                # serial_for_url accepts COM5, /dev/ttyUSB0 and socket://host:port (used by the tests)
                self.ser = serial.serial_for_url(self.port, BAUD, timeout=0.2)
                set_state(connected=True, port=self.port)
                print(f"[serial] connected to {self.port}")
                buf = b""
                while True:
                    buf += self.ser.read(256)
                    while b"\n" in buf:
                        raw, buf = buf.split(b"\n", 1)
                        line = raw.decode(errors="replace").strip()
                        if line:
                            self.on_line(line)
            except (serial.SerialException, OSError) as e:
                if self.ser:
                    try:
                        self.ser.close()
                    except Exception:
                        pass
                self.ser = None
                set_state(connected=False)
                print(f"[serial] {self.port}: {e.__class__.__name__}: {e} - retrying in 2 s")
                time.sleep(2)

    def on_line(self, line):
        print(f"[esp32] {line}")
        with lock:
            state["serial_log"].appendleft(f"{time.strftime('%H:%M:%S')}  << {line}")
        m = re.fullmatch(r"PLATE_REQ (\d+)", line)
        if m:
            req = int(m.group(1))
            set_state(pending={"id": req, "since": time.time()})
            threading.Thread(target=self.handle_request, args=(req,), daemon=True).start()
            return
        m = re.fullmatch(r"Spot P(\d) (occupied|free)", line)
        if m:
            with lock:
                state["spots"][int(m.group(1))] = m.group(2)
            return
        m = re.fullmatch(r"Plate (\S*) accepted -> P(\d)", line)
        if m:
            with lock:
                state["spots"][int(m.group(2))] = "reserved"   # until "Spot Pn occupied" or the 30 s timeout
                state["reserved_at"][int(m.group(2))] = time.monotonic()
            add_event(m.group(1), f"barrière ouverte -> P{m.group(2)}")
            return
        if line == "Parking ready":
            with lock:
                state["spots"] = {1: "free", 2: "free", 3: "free"}
                state["pending"] = None

    def handle_request(self, req):
        deadline = time.monotonic() + OCR_DEADLINE_S
        ocr = self.plates.read(deadline, stop=lambda: req in manual_plate)
        plate = manual_plate.pop(req, "") or ocr     # a plate typed on the dashboard wins
        with lock:
            if state["pending"] and state["pending"]["id"] == req:
                state["pending"] = None
        if not plate:
            # no answer on purpose: after 8 s the ESP32 shows "Plaque illisible"
            add_event("", "plaque illisible (pas de réponse)")
            self.db.log("", "unreadable")
            return
        owner = self.db.owner(plate)
        self.send(f"RESULT {req} {1 if owner else 0} {plate}")
        add_event(plate, "enregistrée" if owner else "inconnue -> refusée", owner)
        self.db.log(plate, "registered" if owner else "unknown")


# ---------- Dashboard ----------
PAGE = """<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>Smart Parking</title>
<style>
body{font-family:system-ui,sans-serif;margin:24px;background:#f5f6f8;color:#111;max-width:900px}
.bar{display:flex;gap:16px;flex-wrap:wrap;margin:8px 0}.pill{padding:4px 10px;border-radius:99px;background:#e5e7eb}
.ok{background:#dcfce7}.bad{background:#fee2e2}
#grid{display:grid;grid-template-columns:repeat(3,150px);gap:14px;margin:16px 0}
.spot{height:90px;border-radius:10px;color:#fff;display:flex;flex-direction:column;align-items:center;
      justify-content:center;font-size:28px;font-weight:700}.spot small{font-size:13px;font-weight:400}
.free{background:#2563eb}.reserved{background:#2563eb;animation:b .8s infinite}.occupied{background:#16a34a}
@keyframes b{50%{opacity:.35}}
#pending{display:none;padding:12px;border-radius:10px;background:#fef3c7;margin:12px 0}
table{border-collapse:collapse;width:100%}td{padding:4px 10px;border-bottom:1px solid #ddd}
pre{background:#111;color:#d1fae5;padding:10px;border-radius:8px;height:220px;overflow:auto;font-size:12px}
</style></head><body>
<h1>Smart Parking</h1>
<div class="bar"><span id="esp" class="pill">ESP32 …</span><span id="cam" class="pill">Caméra …</span><span id="ocr" class="pill">OCR …</span></div>
<div id="pending">Voiture à l'entrée (demande <b id="req"></b>) - lecture de la plaque…
  <form id="f" style="display:inline"> ou saisie manuelle : <input id="plate" size="8" autocomplete="off">
  <button>Valider</button></form></div>
<div id="grid"></div>
<h3>Décisions</h3><table id="log"></table>
<h3>Liaison série</h3><pre id="serial"></pre>
<script>
const label = {free: 'libre', reserved: 'réservée', occupied: 'occupée'};
async function tick() {
  const s = await (await fetch('/api/status')).json();
  esp.textContent = s.connected ? 'ESP32 connecté (' + s.port + ')' : 'ESP32 non connecté (' + s.port + ')';
  esp.className = 'pill ' + (s.connected ? 'ok' : 'bad');
  cam.textContent = 'Caméra : ' + s.camera; cam.className = 'pill ' + (s.camera.startsWith('ok') ? 'ok' : s.camera.startsWith('none') ? '' : 'bad');
  ocr.textContent = 'OCR : ' + {loading: 'chargement…', ready: 'prêt', off: 'désactivé'}[s.ocr];
  ocr.className = 'pill ' + (s.ocr === 'loading' ? 'bad' : 'ok');
  pending.style.display = s.pending ? 'block' : 'none';
  if (s.pending) req.textContent = '#' + s.pending.id;
  grid.innerHTML = Object.entries(s.spots).map(([id, st]) =>
    `<div class="spot ${st}">P${id}<small>${label[st] || st}</small></div>`).join('');
  log.innerHTML = s.events.map(e =>
    `<tr><td>${e.t}</td><td><b>${e.plate}</b></td><td>${e.owner}</td><td>${e.result}</td></tr>`).join('');
  serial.textContent = s.serial_log.join('\\n');
}
f.onsubmit = async ev => {
  ev.preventDefault();
  await fetch('/api/plate', {method: 'POST', body: JSON.stringify({id: +req.textContent.slice(1), plate: plate.value})});
  plate.value = '';
};
setInterval(() => tick().catch(() => {}), 500); tick();
</script></body></html>"""


class Dashboard(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype):
        data = body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/":
            return self._send(200, PAGE, "text/html; charset=utf-8")
        if self.path == "/api/status":
            with lock:
                for n, t in list(state["reserved_at"].items()):
                    if state["spots"][n] != "reserved" or time.monotonic() - t >= RESERVE_S:
                        del state["reserved_at"][n]
                        if state["spots"][n] == "reserved":
                            state["spots"][n] = "free"
                body = {k: v for k, v in state.items() if k != "reserved_at"}
                body.update(events=list(state["events"]), serial_log=list(state["serial_log"]))
            return self._send(200, json.dumps(body), "application/json")
        self._send(404, "not found", "text/plain")

    def do_POST(self):
        if self.path != "/api/plate":
            return self._send(404, "not found", "text/plain")
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            plate = norm(str(body["plate"]))
            req = int(body["id"])
        except (ValueError, KeyError, TypeError):
            return self._send(400, "bad request", "text/plain")
        if plate:
            manual_plate[req] = plate
        self._send(200, "ok", "text/plain")

    def log_message(self, *args):   # keep the console for serial messages
        pass


# ---------- Main ----------
def main():
    ap = argparse.ArgumentParser(description="Smart Parking laptop server (USB serial link with the ESP32)")
    ap.add_argument("--port", default="COM5", help="ESP32 serial port, e.g. COM5 or /dev/ttyUSB0 (default COM5)")
    ap.add_argument("--camera", default="0",
                    help="webcam index, stream URL (http://IP:4747/video for DroidCam), image/video file, or 'none'")
    ap.add_argument("--db", default="parking.db", help="SQLite database file (default parking.db)")
    ap.add_argument("--http", type=int, default=5000, help="dashboard port (default 5000)")
    ap.add_argument("--list-ports", action="store_true", help="list the serial ports and exit")
    ap.add_argument("--add", nargs=2, metavar=("PLATE", "OWNER"), help="register a plate and exit")
    ap.add_argument("--remove", metavar="PLATE", help="unregister a plate and exit")
    ap.add_argument("--plates", action="store_true", help="list the registered plates and exit")
    args = ap.parse_args()

    if args.list_ports:
        for p in serial.tools.list_ports.comports():
            print(f"{p.device:10} {p.description}")
        return

    db = Database(args.db)
    if args.add or args.remove or args.plates:
        if args.add:
            db.add(norm(args.add[0]), args.add[1])
            print(f"added {norm(args.add[0])} ({args.add[1]})")
        if args.remove:
            print(f"removed {norm(args.remove)}" if db.remove(norm(args.remove)) else f"{norm(args.remove)} not found")
        for plate, owner in db.plates():
            print(f"{plate:10} {owner}")
        return
    if args.camera.lower() == "none":
        plates = NoCamera()
        set_state(camera="none (manual entry on the dashboard)", ocr="off")
    else:
        plates = PlateReader(args.camera)
    set_state(port=args.port)
    threading.Thread(target=Esp32Link(args.port, db, plates).run, daemon=True).start()

    print(f"Dashboard: http://localhost:{args.http}   (Ctrl+C to stop)")
    try:
        ThreadingHTTPServer(("127.0.0.1", args.http), Dashboard).serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
