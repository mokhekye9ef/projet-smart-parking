"""Smart Parking - laptop side (plate_server.py).

Talks to the ESP32 over the USB cable (the same serial port the Arduino IDE uses),
reads licence plates from the camera with EasyOCR, checks them in a SQLite database
and serves a live dashboard on http://localhost:5000

SERIAL PROTOCOL (115200 baud, one line each) - must match parking_esp32.ino:
  ESP32  -> laptop : "PLATE_REQ 5"          a car is at the entry (request #5)
  laptop -> ESP32  : "RESULT 5 1 AB123"     plate registered    -> the ESP32 picks a free spot and opens
                     "RESULT 5 0 XY999"     plate not registered -> "Plaque inconnue"
  No answer within 8 s                      -> the ESP32 shows "Plaque illisible"
  ESP32  -> laptop : "TWIN IDLE 0 0 0 0 0 010 000 1111 Approchez-vous|Places libres: 2"
                     full state of the board for the digital twin (http://localhost:5000/twin/)
  ESP32  -> laptop : "WRONG_SPOT P1 expected P2"
  Every other line from the ESP32 is a debug message; the dashboard uses some of them
  ("Spot P2 occupied", "Plate AB123 accepted -> P2", ...).

The ESP32 chooses the spot and detects "parking full" itself: the laptop only says
whether the plate is registered (and whether a visitor pass is still valid).

Install:  pip install pyserial opencv-python easyocr   (+ ultralytics for --model, "npm install" in ../simulator for the 3D twin)
Run:      python plate_server.py --port COM5 --camera 0
          python plate_server.py --port COM5 --camera http://192.168.0.103:4747/video
          python plate_server.py --port COM5 --camera 0 --lan     (twin viewable from a phone on the same Wi-Fi)
          python plate_server.py --port COM3 --camera http://IP:4747/video --model best.pt   (Tunisian plates, YOLOv8)
          python plate_server.py --list-ports
          python plate_server.py --add "TN 123" Sami [--hours 2]  (--remove PLATE, --plates)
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
from pathlib import Path
from urllib.parse import urlparse, parse_qs

import serial
import serial.tools.list_ports

# ---------- Settings ----------
BAUD = 115200
OCR_DEADLINE_S = 6.0      # the ESP32 gives up after 8 s; keep a margin for the serial answer
VOTES_TO_DECIDE = 2       # same text read on 2 frames -> answer at once
MIN_CONF = 0.4
YOLO_CONF = 0.25          # --model: minimum YOLO confidence for a plate box (low: half boxes get merged)
TN_PLATE = re.compile(r"^[0-9]{1,3}TU[0-9]{1,4}$")   # Tunisian plate 199 تونس 199, stored as 199TU199
RESERVE_S = 30            # RESERVE_MS in the sketch
RETENTION_DAYS = 30       # entry log and stays older than this are deleted at start-up (privacy)
TWIN_HISTORY_S = 15 * 60  # the twin can replay the last 15 minutes
SIM_DIR = Path(__file__).resolve().parent.parent / "simulator"   # 3D scene reused by the digital twin
STATIC_TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript", ".mjs": "text/javascript",
                ".css": "text/css", ".json": "application/json"}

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
    "twin": {"line": "", "at": 0.0},  # last TWIN line from the ESP32
    "spot_plates": {1: "", 2: "", 3: ""},   # plate guided to / parked in each spot
    "parked_at": {},          # spot -> time its sensor saw the car
    "entry_plate": "",        # plate of the car at the entry (last read)
    "last_answer": {},        # plate -> "registered" / "unknown" (to tell "full" from "unknown")
}
twin_history = deque()       # (time, TWIN line) for the replay
manual_plate = {}            # request id -> plate typed on the dashboard (demo fallback)


# ---------- Database ----------
class Database:
    def __init__(self, path):
        self.path = path
        with self._con() as con:
            con.execute("CREATE TABLE IF NOT EXISTS plates (plate TEXT PRIMARY KEY, owner TEXT, until TEXT)")
            if "until" not in [r[1] for r in con.execute("PRAGMA table_info(plates)")]:   # database from v1
                con.execute("ALTER TABLE plates ADD COLUMN until TEXT")
            con.execute("CREATE TABLE IF NOT EXISTS events (t TEXT, plate TEXT, result TEXT)")
            con.execute("CREATE TABLE IF NOT EXISTS stays (plate TEXT, spot INTEGER, t_in TEXT, t_out TEXT, minutes REAL)")
            if con.execute("SELECT COUNT(*) FROM plates").fetchone()[0] == 0:   # new database only
                con.executemany("INSERT INTO plates (plate, owner) VALUES (?, ?)", SEED)
            limit = stamp(dt.datetime.now() - dt.timedelta(days=RETENTION_DAYS))
            con.execute("DELETE FROM events WHERE t < ?", (limit,))
            con.execute("DELETE FROM stays WHERE t_out < ?", (limit,))
            con.execute("DELETE FROM plates WHERE until IS NOT NULL AND until < ?", (limit,))   # old visitor passes

    def _con(self):
        return sqlite3.connect(self.path)

    def owner(self, plate):
        """Owner of a registered plate, or None (unknown plate or expired visitor pass)."""
        with self._con() as con:
            row = con.execute("SELECT owner FROM plates WHERE plate = ? AND (until IS NULL OR until > ?)",
                              (plate, stamp())).fetchone()
        return row[0] if row else None

    def add(self, plate, owner, hours=None):
        until = stamp(dt.datetime.now() + dt.timedelta(hours=hours)) if hours else None
        with self._con() as con:
            con.execute("INSERT OR REPLACE INTO plates (plate, owner, until) VALUES (?, ?, ?)", (plate, owner, until))
        return until

    def remove(self, plate):
        with self._con() as con:
            return con.execute("DELETE FROM plates WHERE plate = ?", (plate,)).rowcount

    def plates(self):
        with self._con() as con:
            return con.execute("SELECT plate, owner, until FROM plates ORDER BY until IS NOT NULL, plate").fetchall()

    def log(self, plate, result):
        with self._con() as con:
            con.execute("INSERT INTO events VALUES (?, ?, ?)", (stamp(), plate, result))

    def stay(self, plate, spot, t_in, t_out):
        with self._con() as con:
            con.execute("INSERT INTO stays VALUES (?, ?, ?, ?, ?)",
                        (plate, spot, stamp(dt.datetime.fromtimestamp(t_in)), stamp(dt.datetime.fromtimestamp(t_out)),
                         round((t_out - t_in) / 60, 2)))

    def stats(self):
        """Today's figures for the dashboard and the twin."""
        day = dt.date.today().isoformat()
        with self._con() as con:
            counts = dict(con.execute("SELECT result, COUNT(*) FROM events WHERE t >= ? GROUP BY result", (day,)).fetchall())
            hours = con.execute("SELECT substr(t, 12, 2) h, COUNT(*) n FROM events WHERE t >= ? AND result = 'accepted' "
                                "GROUP BY h ORDER BY n DESC, h LIMIT 1", (day,)).fetchone()
            avg = con.execute("SELECT AVG(minutes), COUNT(*) FROM stays WHERE t_out >= ?", (day,)).fetchone()
        return {
            "accepted": counts.get("accepted", 0), "unknown": counts.get("unknown", 0),
            "full": counts.get("full", 0), "unreadable": counts.get("unreadable", 0),
            "wrong_spot": counts.get("wrong_spot", 0),
            "busiest_hour": f"{hours[0]}h" if hours else "",
            "avg_stay_min": round(avg[0], 1) if avg[0] is not None else None, "stays": avg[1],
        }


def stamp(when=None):
    return (when or dt.datetime.now()).isoformat(" ", "seconds")


def mask(plate):
    """Plate shown to screens on the network (--lan): only the first 2 characters."""
    return plate[:2] + "•" * max(0, len(plate) - 2) if plate else plate


def norm(text):
    """'AB-123' -> 'AB123'. Tunisian plates: '199 TU 199', '199 TUN 199', '199 تونس 199' -> '199TU199'."""
    m = re.fullmatch(r"\s*([0-9]{1,3})\s*(?:TUN|TU|TN|تونس)\s*([0-9]{1,4})\s*", text.upper())
    if m:
        return f"{m.group(1)}TU{m.group(2)}"
    return re.sub(r"[^A-Z0-9]", "", text.upper())


def merge_boxes(boxes):
    """YOLO sometimes returns 2 boxes for one long plate (left half / right half): join overlapping ones."""
    out = []
    for b in sorted(boxes):
        if out:
            a = out[-1]
            overlap_y = min(a[3], b[3]) - max(a[1], b[1])
            if b[0] <= a[2] + 10 and overlap_y > 0.5 * min(a[3] - a[1], b[3] - b[1]):
                out[-1] = [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]
                continue
        out.append(list(b))
    return out


def plate_from_boxes(results):
    """EasyOCR boxes (digits only) -> '199TU199', or None.
    A Tunisian plate is two numbers on the same line, same size, with the Arabic word تونس between them,
    so the gap between them is at least ~1 digit height wide. This rejects:
    - a date '27.01.2022 17:36' (numbers separated by a dot or a space only)
    - small text under the plate read as digits: another line / another size
    - the Arabic word forced into digits: low confidence"""
    boxes = []
    for pts, txt, conf in results:
        d = re.sub(r"[^0-9]", "", txt)
        if d and conf >= MIN_CONF:
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            boxes.append((min(xs), max(xs), (min(ys) + max(ys)) / 2, max(ys) - min(ys), d))
    boxes.sort()
    found = []
    for i, (l1, r1, y1, h1, left) in enumerate(boxes):
        line = [b for b in boxes if b is not boxes[i] and abs(b[2] - y1) < 0.4 * h1 and 0.7 < b[3] / h1 < 1.4]
        after = [b for b in line if b[0] > l1]
        # a whole number has free space on its outer side ('27' in '27.01.2022' has not)
        if any(0 <= l1 - b[1] < 0.5 * h1 for b in line if b[0] < l1):
            continue
        for j, (l2, r2, y2, h2, right) in enumerate(after[:2]):   # next number, or the one after a piece
            h = (h1 + h2) / 2                                    # of the Arabic word read as a digit
            glued_after = any(0 <= b[0] - r2 < 0.5 * h for b in after[j + 1:])
            if len(left) <= 3 and len(right) <= 4 and 0.8 * h < l2 - r1 < 5 * h and not glued_after:
                found.append((h, f"{left}TU{right}"))
                break
    return max(found)[1] if found else None             # several candidates: the biggest text wins


# ---------- Camera + OCR ----------
class PlateReader:
    """Keeps the newest camera frame in memory (IP streams lag if frames are not consumed)
    and reads the plate on demand.
    Without --model: EasyOCR on the whole frame (plates like AB123).
    With --model:    YOLOv8 finds the plate, EasyOCR reads the two numbers of a Tunisian plate (199TU199)
                     on a small crop - more reliable, and much less memory than OCR on the whole frame."""

    def __init__(self, source, model=None):
        self.source = int(source) if str(source).isdigit() else source
        self.model = model
        self.yolo = None
        self.frame = None
        self.frame_no = 0
        self.cond = threading.Condition()
        self.reader = None
        set_state(camera="waiting for the OCR libraries")
        threading.Thread(target=self._load_ocr, daemon=True).start()

    def _load_ocr(self):
        # Slow import (torch), done in the background so the serial link starts at once.
        # The camera thread starts only after it: loading torch while OpenCV opens the camera
        # in another thread sometimes crashed the process on Windows (access violation).
        import easyocr
        if self.model:
            from ultralytics import YOLO
            self.yolo = YOLO(self.model)
        threading.Thread(target=self._grab, daemon=True).start()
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
        Returns the plate seen most often, or "" if nothing readable.
        With --model a plate must be read on VOTES_TO_DECIDE different frames: the plates are almost all
        digits and matched exactly, so one misread frame must not decide."""
        import cv2
        votes, last_no = Counter(), -1
        while time.monotonic() < deadline and not stop():
            if self.reader is None:
                time.sleep(0.1)
                continue
            frame, last_no = self._next_frame(last_no, timeout=0.5)
            if frame is None:
                continue
            if self.yolo is not None:
                votes.update(self._read_tunisian(frame))
            else:
                gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
                for _, text, conf in self.reader.readtext(gray, allowlist="ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-"):
                    plate = norm(text)
                    if conf >= MIN_CONF and 4 <= len(plate) <= 10:
                        votes[plate] += 1
            if votes and votes.most_common(1)[0][1] >= VOTES_TO_DECIDE:
                break
        if not votes:
            return ""
        plate, n = votes.most_common(1)[0]
        return plate if self.yolo is None or n >= VOTES_TO_DECIDE else ""

    def _read_tunisian(self, frame):
        """One frame -> {'199TU199'} or an empty set (one vote per frame, even if YOLO gives 2 boxes)."""
        import cv2
        res = self.yolo(frame, conf=YOLO_CONF, verbose=False)[0]
        boxes = merge_boxes([list(map(int, b.xyxy[0])) for b in res.boxes])
        boxes.sort(key=lambda b: (b[2] - b[0]) * (b[3] - b[1]), reverse=True)   # biggest box (the plate) first
        for x1, y1, x2, y2 in boxes:
            # YOLO often boxes only half of the plate: widen the crop by the box width on each side
            # (plate_from_boxes only accepts number/gap/number, extra background is harmless), and add
            # 20 % above and below so the digits are not cut ('228' read as '44').
            px, py = x2 - x1, int(0.2 * (y2 - y1)) + 4
            crop = frame[max(0, y1 - py):y2 + py, max(0, x1 - px):x2 + px]
            if crop.size == 0:
                continue
            gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
            gray = cv2.resize(gray, None, fx=120 / gray.shape[0], fy=120 / gray.shape[0],
                              interpolation=cv2.INTER_CUBIC)                 # plate height -> 120 px
            otsu = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)[1]
            for img in (gray, otsu, 255 - otsu):         # try versions until one gives a valid plate
                # small width_ths + high link_threshold: do not glue "199", the Arabic word and "199" together
                p = plate_from_boxes(self.reader.readtext(img, allowlist="0123456789", width_ths=0.1,
                                                          link_threshold=0.9))
                if p and TN_PLATE.match(p):
                    return {p}   # one car at the gate: stop at the first plate read (OCR is slow on the CPU)
        return set()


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
        if line.startswith("TWIN "):          # several per second: kept for the twin, not printed
            now = time.time()
            with lock:
                state["twin"] = {"line": line, "at": now}
                twin_history.append((now, line))
                while twin_history and twin_history[0][0] < now - TWIN_HISTORY_S:
                    twin_history.popleft()
                t = parse_twin(line)
                if t:                          # spot states straight from the board
                    for i in range(3):
                        state["spots"][i + 1] = "occupied" if t["occ"][i] else "reserved" if t["res"][i] else "free"
                    state["reserved_at"].clear()
            return
        print(f"[esp32] {line}")
        with lock:
            state["serial_log"].appendleft(f"{time.strftime('%H:%M:%S')}  << {line}")
        m = re.fullmatch(r"PLATE_REQ (\d+)", line)
        if m:
            req = int(m.group(1))
            set_state(pending={"id": req, "since": time.time()}, entry_plate="")   # new car: forget the last plate
            threading.Thread(target=self.handle_request, args=(req,), daemon=True).start()
            return
        m = re.fullmatch(r"Spot P(\d) (occupied|free)", line)
        if m:
            n, now, stay = int(m.group(1)), time.time(), None
            with lock:
                state["spots"][n] = m.group(2)
                if m.group(2) == "occupied":
                    state["parked_at"][n] = now
                else:
                    if n in state["parked_at"]:
                        stay = (state["spot_plates"][n], n, state["parked_at"].pop(n), now)
                    state["spot_plates"][n] = ""
            if stay:
                self.db.stay(*stay)
            return
        m = re.fullmatch(r"Plate (\S*) accepted -> P(\d)", line)
        if m:
            plate, n = m.group(1), int(m.group(2))
            with lock:
                state["spots"][n] = "reserved"   # until "Spot Pn occupied" or the 30 s timeout
                state["reserved_at"][n] = time.monotonic()
                state["spot_plates"][n] = plate
            add_event(plate, f"barrière ouverte -> P{n}")
            self.db.log(plate, "accepted")
            return
        m = re.fullmatch(r"Plate (\S*) refused", line)
        if m:
            with lock:
                full = state["last_answer"].get(m.group(1)) == "registered"
            if full:                           # registered but no free spot: the car waits in the queue
                add_event(m.group(1), "parking complet -> file d'attente")
                self.db.log(m.group(1), "full")
            return
        m = re.fullmatch(r"WRONG_SPOT P(\d) expected P(\d)", line)
        if m:
            got, expected = int(m.group(1)), int(m.group(2))
            with lock:
                plate = state["spot_plates"][expected]
                state["spot_plates"][got], state["spot_plates"][expected] = plate, ""
            add_event(plate, f"mauvaise place : P{got} au lieu de P{expected}")
            self.db.log(plate, "wrong_spot")
            return
        if line == "Parking ready":
            with lock:
                state["spots"] = {1: "free", 2: "free", 3: "free"}
                state["spot_plates"] = {1: "", 2: "", 3: ""}
                state["parked_at"] = {}
                state["pending"] = None

    def handle_request(self, req):
        deadline = time.monotonic() + OCR_DEADLINE_S
        ocr = self.plates.read(deadline, stop=lambda: req in manual_plate)
        plate = manual_plate.pop(req, "") or ocr     # a plate typed on the dashboard wins
        with lock:
            if state["pending"] and state["pending"]["id"] == req:
                state["pending"] = None
        if not plate:
            # no answer on purpose: after 8 s the ESP32 shows "Plaque illisible" (and retries once)
            add_event("", "plaque illisible (pas de réponse)")
            self.db.log("", "unreadable")
            return
        owner = self.db.owner(plate)
        with lock:
            state["entry_plate"] = plate
            state["last_answer"][plate] = "registered" if owner else "unknown"
        self.send(f"RESULT {req} {1 if owner else 0} {plate}")
        add_event(plate, "enregistrée" if owner else "inconnue -> refusée", owner)
        self.db.log(plate, "registered" if owner else "unknown")


def parse_twin(line):
    """'TWIN OPEN 90 0 0 1 0 010 100 1000 Bienvenue AB123|Votre place: P1' -> dict (None if malformed).
    Same format as parseTwin() in simulator/sim/twin.js."""
    parts = line.split(" ", 10)
    if len(parts) < 11 or parts[0] != "TWIN":
        return None
    try:
        lcd1, _, lcd2 = parts[10].partition("|")
        return {"state": parts[1], "entry": int(parts[2]), "exit": int(parts[3]), "buzzer": parts[4] == "1",
                "car_in": parts[5] == "1", "car_out": parts[6] == "1",
                "occ": [c == "1" for c in parts[7]], "res": [c == "1" for c in parts[8]],
                "white": [c == "1" for c in parts[9]], "lcd": [lcd1, lcd2]}
    except ValueError:
        return None


# ---------- Dashboard ----------
PAGE = """<!doctype html><html lang="fr"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Smart Parking</title>
<style>
body{font-family:system-ui,sans-serif;margin:24px auto;background:#f5f6f8;color:#111;max-width:960px;padding:0 16px}
h1{display:flex;align-items:center;gap:16px;flex-wrap:wrap}h1 a{font-size:15px;font-weight:600;background:#111;color:#fff;
  padding:8px 14px;border-radius:99px;text-decoration:none}
.bar{display:flex;gap:12px;flex-wrap:wrap;margin:8px 0}.pill{padding:4px 10px;border-radius:99px;background:#e5e7eb}
.ok{background:#dcfce7}.bad{background:#fee2e2}
#grid{display:grid;grid-template-columns:repeat(3,1fr);gap:14px;margin:16px 0;max-width:520px}
.spot{height:96px;border-radius:10px;color:#fff;display:flex;flex-direction:column;align-items:center;
      justify-content:center;font-size:28px;font-weight:700}.spot small{font-size:13px;font-weight:400}
.free{background:#2563eb}.reserved{background:#2563eb;animation:b .8s infinite}.occupied{background:#16a34a}
@keyframes b{50%{opacity:.35}}
#pending{display:none;padding:12px;border-radius:10px;background:#fef3c7;margin:12px 0}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:24px}@media(max-width:760px){.cols{grid-template-columns:1fr}}
.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:8px}.stats div{background:#fff;border-radius:10px;padding:10px}
.stats b{display:block;font-size:22px}.stats span{font-size:12px;color:#555}
table{border-collapse:collapse;width:100%}td{padding:4px 8px;border-bottom:1px solid #ddd;font-size:14px}
form.v{display:flex;gap:6px;flex-wrap:wrap;margin:8px 0}form.v input{padding:5px;width:90px}
pre{background:#111;color:#d1fae5;padding:10px;border-radius:8px;height:200px;overflow:auto;font-size:12px}
button.x{border:0;background:none;color:#b91c1c;cursor:pointer}
</style></head><body>
<h1>Smart Parking <a href="/twin/">Jumeau numérique 3D →</a></h1>
<div class="bar"><span id="esp" class="pill">ESP32 …</span><span id="cam" class="pill">Caméra …</span><span id="ocr" class="pill">OCR …</span><span id="twin" class="pill">Jumeau …</span></div>
<div id="pending">Voiture à l'entrée (demande <b id="req"></b>) - lecture de la plaque…
  <form id="f" style="display:inline"> ou saisie manuelle : <input id="plate" size="8" autocomplete="off">
  <button>Valider</button></form></div>
<div id="grid"></div>
<div class="cols">
 <div><h3>Aujourd'hui</h3><div class="stats" id="stats"></div>
  <h3>Décisions</h3><table id="log"></table></div>
 <div><h3>Plaques autorisées</h3>
  <form class="v" id="vf"><input id="vp" placeholder="Plaque" required><input id="vo" placeholder="Nom" required>
   <input id="vh" type="number" min="0" step="0.5" placeholder="Heures"><button>Ajouter</button></form>
  <small>Heures vide = abonné permanent · sinon pass visiteur qui expire tout seul.</small>
  <table id="plates"></table></div>
</div>
<h3>Liaison série</h3><pre id="serial"></pre>
<script>
const label = {free: 'libre', reserved: 'réservée', occupied: 'occupée'};
const esc = t => String(t ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
async function tick() {
  const s = await (await fetch('/api/status')).json();
  esp.textContent = s.connected ? 'ESP32 connecté (' + s.port + ')' : 'ESP32 non connecté (' + s.port + ')';
  esp.className = 'pill ' + (s.connected ? 'ok' : 'bad');
  cam.textContent = 'Caméra : ' + s.camera; cam.className = 'pill ' + (s.camera.startsWith('ok') ? 'ok' : s.camera.startsWith('none') ? '' : 'bad');
  ocr.textContent = 'OCR : ' + {loading: 'chargement…', ready: 'prêt', off: 'désactivé'}[s.ocr];
  ocr.className = 'pill ' + (s.ocr === 'loading' ? 'bad' : 'ok');
  twin.textContent = s.twin_age === null ? 'Jumeau : pas de données' : s.twin_age < 4 ? 'Jumeau : en direct' : 'Jumeau : hors ligne';
  twin.className = 'pill ' + (s.twin_age !== null && s.twin_age < 4 ? 'ok' : 'bad');
  pending.style.display = s.pending ? 'block' : 'none';
  if (s.pending) req.textContent = '#' + s.pending.id;
  grid.innerHTML = Object.entries(s.spots).map(([id, st]) =>
    `<div class="spot ${st}">P${id}<small>${label[st] || st}${s.spot_plates[id] ? ' · ' + esc(s.spot_plates[id]) : ''}</small></div>`).join('');
  log.innerHTML = s.events.map(e =>
    `<tr><td>${e.t}</td><td><b>${esc(e.plate)}</b></td><td>${esc(e.owner)}</td><td>${esc(e.result)}</td></tr>`).join('');
  serial.textContent = s.serial_log.join('\\n');
  const st = s.stats;
  stats.innerHTML = [[st.accepted, 'entrées'], [st.unknown, 'plaques inconnues'], [st.full, 'refus parking complet'],
    [st.unreadable, 'plaques illisibles'], [st.wrong_spot, 'mauvaises places'],
    [st.avg_stay_min === null ? '–' : st.avg_stay_min + ' min', 'durée moyenne (' + st.stays + ')']]
    .map(([v, l]) => `<div><b>${v}</b><span>${l}</span></div>`).join('') +
    (st.busiest_hour ? `<div style="grid-column:span 3"><span>Heure la plus chargée : <b style="display:inline;font-size:15px">${st.busiest_hour}</b></span></div>` : '');
}
async function loadPlates() {
  const list = await (await fetch('/api/plates')).json();
  plates.innerHTML = list.map(p => `<tr><td><b>${esc(p.plate)}</b></td><td>${esc(p.owner)}</td><td>${p.until ?
    (p.valid ? 'visiteur jusqu\\'à ' + p.until.slice(11, 16) : 'expiré') : 'abonné'}</td>
    <td><button class="x" title="Retirer" onclick="removePlate('${esc(p.plate)}')">✕</button></td></tr>`).join('');
}
async function removePlate(p) { await fetch('/api/plates/remove', {method: 'POST', body: JSON.stringify({plate: p})}); loadPlates(); }
vf.onsubmit = async ev => {
  ev.preventDefault();
  await fetch('/api/plates/add', {method: 'POST', body: JSON.stringify({plate: vp.value, owner: vo.value, hours: +vh.value || null})});
  vf.reset(); loadPlates();
};
f.onsubmit = async ev => {
  ev.preventDefault();
  await fetch('/api/plate', {method: 'POST', body: JSON.stringify({id: +req.textContent.slice(1), plate: plate.value})});
  plate.value = '';
};
setInterval(() => tick().catch(() => {}), 500); tick(); loadPlates(); setInterval(loadPlates, 30000);
</script></body></html>"""


class Dashboard(BaseHTTPRequestHandler):
    db = None          # set in main()
    lan = False

    def _send(self, code, body, ctype, extra=None):
        data = body if isinstance(body, bytes) else body.encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def _json(self, obj):
        return self._send(200, json.dumps(obj), "application/json")

    def _local(self):
        return self.client_address[0] in ("127.0.0.1", "::1", "::ffff:127.0.0.1")

    def do_GET(self):
        url = urlparse(self.path)
        path = url.path
        if path.startswith("/twin"):
            return self._static(path)
        if not self._local():          # --lan: other devices only get the twin (plates masked)
            if path in ("/", "/api/twin", "/api/twin/history"):
                return self._twin_api(path, url) if path != "/" else self._send(302, "", "text/plain", {"Location": "/twin/"})
            return self._send(403, "local access only", "text/plain")
        if path == "/":
            return self._send(200, PAGE, "text/html; charset=utf-8")
        if path == "/api/status":
            with lock:
                for n, t in list(state["reserved_at"].items()):
                    if state["spots"][n] != "reserved" or time.monotonic() - t >= RESERVE_S:
                        del state["reserved_at"][n]
                        if state["spots"][n] == "reserved":
                            state["spots"][n] = "free"
                body = {k: v for k, v in state.items() if k not in ("reserved_at", "twin", "parked_at", "last_answer")}
                body.update(events=list(state["events"]), serial_log=list(state["serial_log"]),
                            twin_age=round(time.time() - state["twin"]["at"], 1) if state["twin"]["at"] else None)
            body["stats"] = self.db.stats()
            return self._json(body)
        if path == "/api/stats":
            return self._json(self.db.stats())
        if path == "/api/plates":
            now = stamp()
            return self._json([{"plate": p, "owner": o, "until": u, "valid": u is None or u > now}
                               for p, o, u in self.db.plates()])
        if path in ("/api/twin", "/api/twin/history"):
            return self._twin_api(path, url)
        self._send(404, "not found", "text/plain")

    def _twin_api(self, path, url):
        hide = (lambda p: p) if self._local() else mask
        with lock:
            if path == "/api/twin/history":
                minutes = float(parse_qs(url.query).get("minutes", ["10"])[0])
                since = time.time() - minutes * 60
                return self._json({"now": time.time(), "lines": [[t, l] for t, l in twin_history if t >= since]})
            body = {
                "connected": state["connected"], "line": state["twin"]["line"],
                "age": round(time.time() - state["twin"]["at"], 2) if state["twin"]["at"] else None,
                "spot_plates": {n: hide(p) for n, p in state["spot_plates"].items()},
                "entry_plate": hide(state["entry_plate"]),
                "events": [{**e, "plate": hide(e["plate"]), "owner": e["owner"] if self._local() else ""}
                           for e in list(state["events"])[:8]],
            }
        return self._json(body)

    def _static(self, path):
        """/twin/... -> files of the simulator folder (3D scene reused by the digital twin)."""
        if path in ("/twin", "/twin/"):
            path = "/twin/twin.html"
        rel = path[len("/twin/"):]
        try:
            f = (SIM_DIR / rel).resolve()
            f.relative_to(SIM_DIR.resolve())          # no ../ outside the simulator folder
        except (ValueError, OSError):
            return self._send(404, "not found", "text/plain")
        if f.suffix not in STATIC_TYPES or not f.is_file():
            hint = " (run 'npm install' in the simulator folder)" if "node_modules" in rel else ""
            return self._send(404, "not found" + hint, "text/plain")
        return self._send(200, f.read_bytes(), STATIC_TYPES[f.suffix])

    def do_POST(self):
        if not self._local():
            return self._send(403, "local access only", "text/plain")
        try:
            body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            if self.path == "/api/plate":
                plate, req = norm(str(body["plate"])), int(body["id"])
                if plate:
                    manual_plate[req] = plate
                return self._send(200, "ok", "text/plain")
            if self.path == "/api/plates/add":
                plate, owner = norm(str(body["plate"])), str(body["owner"]).strip()[:40]
                hours = float(body["hours"]) if body.get("hours") else None
                if not plate or not owner:
                    raise ValueError
                return self._json({"plate": plate, "until": self.db.add(plate, owner, hours)})
            if self.path == "/api/plates/remove":
                return self._json({"removed": self.db.remove(norm(str(body["plate"])))})
        except (ValueError, KeyError, TypeError):
            return self._send(400, "bad request", "text/plain")
        self._send(404, "not found", "text/plain")

    def log_message(self, *args):   # keep the console for serial messages
        pass


# ---------- Main ----------
def main():
    ap = argparse.ArgumentParser(description="Smart Parking laptop server (USB serial link with the ESP32)")
    ap.add_argument("--port", default="COM5", help="ESP32 serial port, e.g. COM5 or /dev/ttyUSB0 (default COM5)")
    ap.add_argument("--camera", default="0",
                    help="webcam index, stream URL (http://IP:4747/video for DroidCam), image/video file, or 'none'")
    ap.add_argument("--model", help="YOLOv8 plate detector (best.pt) for Tunisian plates 199TU199; "
                                    "without it, EasyOCR reads plates like AB123 on the whole frame")
    ap.add_argument("--db", default="parking.db", help="SQLite database file (default parking.db)")
    ap.add_argument("--http", type=int, default=5000, help="dashboard port (default 5000)")
    ap.add_argument("--lan", action="store_true",
                    help="let phones on the same network open the 3D twin (plates masked; dashboard stays local)")
    ap.add_argument("--list-ports", action="store_true", help="list the serial ports and exit")
    ap.add_argument("--add", nargs=2, metavar=("PLATE", "OWNER"), help="register a plate and exit")
    ap.add_argument("--hours", type=float, help="with --add: visitor pass valid for this many hours")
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
            until = db.add(norm(args.add[0]), args.add[1], args.hours)
            print(f"added {norm(args.add[0])} ({args.add[1]})" + (f" until {until}" if until else ""))
        if args.remove:
            print(f"removed {norm(args.remove)}" if db.remove(norm(args.remove)) else f"{norm(args.remove)} not found")
        for plate, owner, until in db.plates():
            print(f"{plate:10} {owner:16} {'visitor until ' + until if until else 'subscriber'}")
        return
    if args.camera.lower() == "none":
        plates = NoCamera()
        set_state(camera="none (manual entry on the dashboard)", ocr="off")
    else:
        if args.model and not Path(args.model).is_file():
            raise SystemExit(f"--model: {args.model} not found")
        plates = PlateReader(args.camera, args.model)
    set_state(port=args.port)
    threading.Thread(target=Esp32Link(args.port, db, plates).run, daemon=True).start()

    Dashboard.db, Dashboard.lan = db, args.lan
    host = "0.0.0.0" if args.lan else "127.0.0.1"
    print(f"Dashboard: http://localhost:{args.http}   Digital twin: http://localhost:{args.http}/twin/   (Ctrl+C to stop)")
    if args.lan:
        print("--lan: other devices on this network can open the twin (plates masked); the dashboard stays local.")
    if not (SIM_DIR / "node_modules" / "three").is_dir():
        print("Note: run 'npm install' in the simulator folder once, the 3D twin needs three.js.")
    try:
        ThreadingHTTPServer((host, args.http), Dashboard).serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
