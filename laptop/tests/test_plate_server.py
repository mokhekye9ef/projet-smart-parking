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

import cv2
import numpy as np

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

    print("\nALL PASSED" if not failures else f"\n{len(failures)} FAILED: {failures}")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
