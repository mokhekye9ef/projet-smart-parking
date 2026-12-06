"""End-to-end test of plate_server.py without the hardware.

A fake ESP32 (TCP socket speaking the same serial protocol as parking_esp32.ino) talks to
plate_server.py started with --port socket://127.0.0.1:<port>. The camera is a generated
plate image, so the real EasyOCR pipeline runs.

Run from the laptop folder:  python tests/test_plate_server.py
"""
import json
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import http.client

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import plate_server  # noqa: E402  (unit tests of the parser and the plate masking)

SERVER = Path(__file__).resolve().parent.parent / "plate_server.py"
ESP32_WAIT_S = 8.0          # PLATE_WAIT_MS in the sketch
failures = []


def check(name, cond, detail=""):
    print(f"  {'PASS' if cond else 'FAIL'}  {name}{'  -> ' + detail if detail and not cond else ''}")
    if not cond:
        failures.append(name)


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def plate_image(text, folder):
    img = np.full((220, 640, 3), 255, np.uint8)
    cv2.rectangle(img, (10, 10), (630, 210), (0, 0, 0), 6)
    cv2.putText(img, text, (50, 150), cv2.FONT_HERSHEY_SIMPLEX, 4, (0, 0, 0), 12)
    path = Path(folder) / f"{text}.png"
    cv2.imwrite(str(path), img)
    return str(path)


class FakeEsp32:
    """Plays the ESP32 side of the USB serial link."""

    def __init__(self, camera, tmp):
        self.tcp, self.http = free_port(), free_port()
        self.listener = socket.create_server(("127.0.0.1", self.tcp))
        self.proc = subprocess.Popen(
            [sys.executable, str(SERVER), "--port", f"socket://127.0.0.1:{self.tcp}", "--camera", camera,
             "--db", str(Path(tmp) / f"db_{self.tcp}.sqlite"), "--http", str(self.http)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.listener.settimeout(20)
        self.accept()

    def accept(self):
        # pyserial flushes its input buffer right after connecting; a real ESP32 also needs ~2 s to boot
        self.conn, _ = self.listener.accept()
        self.buf = b""
        time.sleep(0.5)

    def send(self, line):
        self.conn.sendall((line + "\n").encode())

    def wait_line(self, prefix, timeout):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            while b"\n" in self.buf:
                raw, self.buf = self.buf.split(b"\n", 1)
                if raw.decode().strip().startswith(prefix):
                    return raw.decode().strip()
            self.conn.settimeout(max(0.01, end - time.monotonic()))
            try:
                chunk = self.conn.recv(256)
            except socket.timeout:
                break
            if not chunk:
                break
            self.buf += chunk
        return None

    def api(self, path="/api/status", body=None):
        req = urllib.request.Request(f"http://127.0.0.1:{self.http}{path}",
                                     data=json.dumps(body).encode() if body else None)
        with urllib.request.urlopen(req, timeout=3) as r:
            data = r.read().decode()
        return json.loads(data) if path == "/api/status" else data

    def get(self, path):
        """GET without any URL normalisation: returns (status, body text)."""
        c = http.client.HTTPConnection("127.0.0.1", self.http, timeout=3)
        c.request("GET", path)
        r = c.getresponse()
        body = r.read().decode(errors="replace")
        c.close()
        return r.status, body

    def json(self, path, body=None):
        if body is None:
            return json.loads(self.get(path)[1])
        return json.loads(self.api(path, body))

    def wait_status(self, cond, timeout):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            try:
                s = self.api()
                if cond(s):
                    return s
            except OSError:
                pass
            time.sleep(0.2)
        return None

    def close(self):
        self.proc.terminate()
        self.proc.wait(5)
        self.conn.close()
        self.listener.close()


def ask_plate(esp, req):
    t0 = time.monotonic()
    esp.send(f"PLATE_REQ {req}")
    line = esp.wait_line("RESULT", ESP32_WAIT_S)
    return line, time.monotonic() - t0


def main():
    with tempfile.TemporaryDirectory() as tmp:
        print("1. Registered plate read by OCR")
        esp = FakeEsp32(plate_image("AB123", tmp), tmp)
        try:
            esp.send("Parking ready")
            check("OCR model loads", esp.wait_status(lambda s: s["ocr"] == "ready", 120) is not None)
            line, dt = ask_plate(esp, 1)
            check("answers RESULT 1 1 AB123", line == "RESULT 1 1 AB123", repr(line))
            check(f"answer in time ({dt:.1f} s < {ESP32_WAIT_S:.0f} s)", dt < ESP32_WAIT_S)

            print("2. Dashboard follows the ESP32 debug lines")
            esp.send("Plate AB123 accepted -> P2")
            esp.send("Spot P1 occupied")
            s = esp.wait_status(lambda s: s["spots"]["2"] == "reserved" and s["spots"]["1"] == "occupied", 3)
            check("P2 reserved, P1 occupied", s is not None)
            esp.send("Spot P2 occupied")
            check("P2 occupied when the car parks",
                  esp.wait_status(lambda s: s["spots"]["2"] == "occupied", 3) is not None)
            s = esp.api()
            check("decision logged with owner", any(e["plate"] == "AB123" and e["owner"] == "Sami" for e in s["events"]))
            check("dashboard page served", "Smart Parking" in esp.api("/"))

            print("3. Serial link survives an ESP32 reset (port closed and reopened)")
            esp.conn.close()
            esp.accept()
            esp.send("Parking ready")
            line, _ = ask_plate(esp, 1)
            check("answers again after reconnection", line == "RESULT 1 1 AB123", repr(line))
        finally:
            esp.close()

        print("4. Unknown plate")
        esp = FakeEsp32(plate_image("XY999", tmp), tmp)
        try:
            esp.wait_status(lambda s: s["ocr"] == "ready", 120)
            line, _ = ask_plate(esp, 7)
            check("answers RESULT 7 0 XY999", line == "RESULT 7 0 XY999", repr(line))
        finally:
            esp.close()

        print("5. No camera: manual entry on the dashboard, then no answer at all")
        esp = FakeEsp32("none", tmp)
        try:
            esp.send("PLATE_REQ 3")
            check("pending request shown", esp.wait_status(lambda s: s["pending"] and s["pending"]["id"] == 3, 3))
            esp.api("/api/plate", {"id": 3, "plate": "cd-456"})
            line = esp.wait_line("RESULT", ESP32_WAIT_S)
            check("manual plate answered (normalised)", line == "RESULT 3 1 CD456", repr(line))
            line, _ = ask_plate(esp, 4)
            check("unreadable -> no answer, ESP32 shows 'Plaque illisible'", line is None, repr(line))
        finally:
            esp.close()

        print("6. Digital twin, wrong spot, statistics, visitor pass, twin files")
        esp = FakeEsp32("none", tmp)
        try:
            esp.send("TWIN IDLE 0 0 0 0 0 000 000 1111 Approchez-vous|Places libres: 3")
            tw = None
            for _ in range(15):
                tw = esp.json("/api/twin")
                if tw["line"]:
                    break
                time.sleep(0.2)
            check("TWIN line relayed on /api/twin", tw["line"].endswith("Places libres: 3") and tw["age"] < 4, repr(tw))
            esp.send("TWIN OPEN 90 0 0 1 0 000 010 0100 Bienvenue AB123|Votre place: P2")
            check("spot states taken from the TWIN line",
                  esp.wait_status(lambda s: s["spots"]["2"] == "reserved" and s["twin_age"] < 4, 3) is not None)
            esp.send("Plate AB123 accepted -> P2")
            esp.send("WRONG_SPOT P1 expected P2")
            s = esp.wait_status(lambda s: s["spot_plates"]["1"] == "AB123" and s["spot_plates"]["2"] == "", 3)
            check("wrong spot moves the plate to P1", s is not None)
            check("wrong spot shown in the decisions", s and any("mauvaise place" in e["result"] for e in s["events"]))
            esp.send("Spot P1 occupied")
            time.sleep(1.2)
            esp.send("Spot P1 free")
            st = None
            for _ in range(15):
                st = esp.json("/api/stats")
                if st["stays"] == 1:
                    break
                time.sleep(0.2)
            check("stay recorded with its duration", st["stays"] == 1 and st["avg_stay_min"] is not None, repr(st))
            check("stats count accepted + wrong spot", st["accepted"] == 1 and st["wrong_spot"] == 1, repr(st))
            hist = esp.json("/api/twin/history?minutes=5")
            check("twin history kept for the replay", len(hist["lines"]) == 2, f"{len(hist['lines'])} lines")

            esp.send("PLATE_REQ 9")
            time.sleep(0.3)
            esp.api("/api/plate", {"id": 9, "plate": "AB123"})
            check("registered plate answered", esp.wait_line("RESULT", ESP32_WAIT_S) == "RESULT 9 1 AB123")
            esp.send("Plate AB123 refused")
            check("registered but refused = parking full", esp.wait_status(
                lambda s: s["stats"]["full"] == 1 and any("parking complet" in e["result"] for e in s["events"]), 3) is not None)

            esp.json("/api/plates/add", {"plate": "vi-001", "owner": "Visiteur", "hours": 0.0006})   # ~2 s pass
            plates = esp.json("/api/plates")
            check("visitor pass listed", any(p["plate"] == "VI001" and p["until"] and p["valid"] for p in plates))
            esp.send("PLATE_REQ 10")
            time.sleep(0.3)
            esp.api("/api/plate", {"id": 10, "plate": "VI001"})
            check("visitor accepted while the pass is valid", esp.wait_line("RESULT", ESP32_WAIT_S) == "RESULT 10 1 VI001")
            time.sleep(2.5)
            esp.send("PLATE_REQ 11")
            time.sleep(0.3)
            esp.api("/api/plate", {"id": 11, "plate": "VI001"})
            check("visitor refused once the pass expired", esp.wait_line("RESULT", ESP32_WAIT_S) == "RESULT 11 0 VI001")
            check("plate removed from the dashboard", esp.json("/api/plates/remove", {"plate": "CD456"})["removed"] == 1)

            code, body = esp.get("/twin/")
            check("twin page served", code == 200 and "JUMEAU" in body.upper())
            code, body = esp.get("/twin/sim/twinmodel.js")
            check("twin model served", code == 200 and "parseTwin" in body)
            check("no access outside the simulator folder", esp.get("/twin/../laptop/plate_server.py")[0] == 404
                  and esp.get("/twin/%2e%2e/laptop/plate_server.py")[0] == 404)
            if (plate_server.SIM_DIR / "node_modules" / "three").is_dir():
                check("three.js served for the 3D scene", esp.get("/twin/node_modules/three/build/three.module.js")[0] == 200)
        finally:
            esp.close()

        print("7. Parser and privacy helpers")
        t = plate_server.parse_twin("TWIN OPEN 90 0 1 1 0 010 100 1000 Bienvenue AB123|Votre place: P1")
        check("parse_twin reads every field", t == {
            "state": "OPEN", "entry": 90, "exit": 0, "buzzer": True, "car_in": True, "car_out": False,
            "occ": [False, True, False], "res": [True, False, False], "white": [True, False, False, False],
            "lcd": ["Bienvenue AB123", "Votre place: P1"]}, repr(t))
        check("parse_twin rejects other lines", plate_server.parse_twin("Spot P1 free") is None
              and plate_server.parse_twin("TWIN OPEN x") is None)
        check("plates masked for screens on the network", plate_server.mask("AB123") == "AB\u2022\u2022\u2022")

        print("8. Tunisian plates (--model): normalisation and number / gap / number check")
        n = plate_server.norm
        check("199 \u062a\u0648\u0646\u0633 199, 199 TUN 199, 199TU199 -> 199TU199",
              n("199 \u062a\u0648\u0646\u0633 199") == n("199 TUN 199") == n("199TU199") == "199TU199")
        check("other plates unchanged", n("ab-123") == "AB123" and n("TN 123") == "TN123")

        def box(x, w, txt, y=50, h=40, conf=0.9):   # EasyOCR result: (corner points, text, confidence)
            return ([[x, y - h / 2], [x + w, y - h / 2], [x + w, y + h / 2], [x, y + h / 2]], txt, conf)
        pfb = plate_server.plate_from_boxes
        check("two numbers with the Arabic word between them", pfb([box(10, 60, "199"), box(160, 60, "199")]) == "199TU199")
        check("a date is not a plate", pfb([box(10, 200, "27.01.2022"), box(226, 100, "17:36")]) is None)
        check("text on another line is ignored", pfb([box(10, 60, "199"), box(160, 60, "199", y=200)]) is None)
        check("YOLO half boxes merged", plate_server.merge_boxes([[0, 0, 50, 20], [45, 2, 100, 21]]) == [[0, 0, 100, 21]])

    print("\nALL PASSED" if not failures else f"\n{len(failures)} FAILED: {failures}")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
