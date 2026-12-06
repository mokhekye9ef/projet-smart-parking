"""Render the simulator scenarios to MP4 (H.264, 1920x1080) with a synthesized audio track.

Usage (from the simulator folder):
    python render.py                      # all scenarios + 00_full_demo.mp4
    python render.py --only 1 2           # some scenarios
    python render.py --stills 1 --at 4000 7000   # PNG stills of scenario 1 at sim times (ms)
    python render.py --fps 30             # faster render

Needs: pip install playwright ; ffmpeg on PATH (or pip install imageio-ffmpeg).
Uses the installed Microsoft Edge (or Chrome), so no browser download is needed.
"""
import argparse
import base64
import functools
import http.server
import json
import math
import os
import random
import shutil
import struct
import subprocess
import sys
import threading
import time
import wave
from pathlib import Path

from playwright.sync_api import sync_playwright

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "videos"
SR = 48000


def ffmpeg_exe():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        sys.exit("ffmpeg not found: install it or `pip install imageio-ffmpeg`")


def serve(port):
    class Quiet(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass
    handler = functools.partial(Quiet, directory=str(ROOT))
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def launch(p):
    args = []  # extra GPU flags (--use-angle=d3d11 ...) break shader validation in headless Edge
    for channel in ("msedge", "chrome", None):
        try:
            return p.chromium.launch(channel=channel, headless=True, args=args) if channel else p.chromium.launch(headless=True, args=args)
        except Exception as e:  # channel not installed
            last = e
    raise last


def open_page(browser, port, fps):
    page = browser.new_page(viewport={"width": 1920, "height": 1080}, device_scale_factor=1)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.goto(f"http://127.0.0.1:{port}/index.html?render=1&fps={fps}")
    page.wait_for_function("window.SIM_READY === true", timeout=60000)
    return page, errors


# ---------- audio ----------
def synth_audio(states, fps, path):
    """Buzzer (2 kHz square, like the ESP32 PWM), servo whine when a barrier moves, soft room tone."""
    n = int(len(states) / fps * SR) + SR // 10
    rnd = random.Random(7)
    buf = bytearray()
    spf = SR / fps
    phase = 0.0
    hum = 0.0
    servo_env = 0.0
    for i in range(n):
        f = min(len(states) - 1, int(i / spf))
        s = states[f]
        v = (rnd.random() - 0.5) * 0.004                      # room tone
        hum = hum * 0.995 + (rnd.random() - 0.5) * 0.02
        v += hum * 0.08 * min(1.0, s["carsMoving"])            # tiny toy-car rumble
        if s["buzzer"]:
            phase += 2000 / SR
            sq = 1.0 if (phase % 1.0) < 0.5 else -1.0
            v += 0.09 * sq
        target = 1.0 if s["gateMoving"] else 0.0
        servo_env += (target - servo_env) * 0.004
        if servo_env > 0.001:
            t = i / SR
            v += servo_env * 0.05 * (math.sin(2 * math.pi * 330 * t) + 0.5 * math.sin(2 * math.pi * 990 * t) + (rnd.random() - 0.5) * 0.6)
        buf += struct.pack("<h", int(max(-1, min(1, v)) * 32767))
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(bytes(buf))


# ---------- video ----------
def capture(cdp, tries=8):
    """Headless Edge sometimes refuses one screenshot ("Unable to capture screenshot"): retry it."""
    for i in range(tries):
        try:
            return cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 92, "optimizeForSpeed": True})
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(0.25 * (i + 1))


def render_scenario(page, sc, fps, ff):
    info = page.evaluate(f"SIM.load({sc['id']})")
    name = f"{sc['id']:02d}_{sc['slug']}" if sc["id"] else "00_intro"
    silent = OUT / f".{name}.video.mp4"
    final = OUT / f"{name}.mp4"
    cdp = page.context.new_cdp_session(page)
    enc = subprocess.Popen(
        [ff, "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(fps), "-c:v", "mjpeg", "-i", "-",
         "-c:v", "libx264", "-preset", "medium", "-crf", "18",
         "-threads", "4", "-x264-params", "rc-lookahead=20",   # less RAM: the OCR server may run at the same time
         "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(silent)],
        stdin=subprocess.PIPE)
    states = []
    t0 = time.time()
    while True:
        st = page.evaluate("SIM.renderFrame()")
        shot = capture(cdp)
        enc.stdin.write(base64.b64decode(shot["data"]))
        states.append(st)
        if len(states) % (fps * 10) == 0:
            print(f"   {name}: {len(states) / fps:5.0f} s video, sim {st['t'] / 1000:6.1f} s, {len(states) / (time.time() - t0):4.1f} fps", flush=True)
        if st["done"]:
            break
    enc.stdin.close()
    enc.wait()
    wav = OUT / f".{name}.wav"
    synth_audio(states, fps, wav)
    subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(silent), "-i", str(wav), "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
                    "-shortest", "-movflags", "+faststart", str(final)], check=True)
    silent.unlink()
    wav.unlink()
    tl = page.evaluate("SIM.timeline()")
    tl["video"] = {"file": final.name, "fps": fps, "frames": len(states), "durationS": round(len(states) / fps, 2)}
    (OUT / "timelines").mkdir(parents=True, exist_ok=True)
    (OUT / "timelines" / f"{name}.json").write_text(json.dumps(tl, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"✓ {final.name}: {len(states) / fps:.1f} s, rendered in {time.time() - t0:.0f} s", flush=True)
    return final


def make_reel(ff, scenarios, files):
    lst = OUT / ".concat.txt"
    order = [files[s["id"]] for s in scenarios if s["id"] in files]
    lst.write_text("".join(f"file '{f.as_posix()}'\n" for f in order), encoding="utf-8")
    reel = OUT / "00_full_demo.mp4"
    subprocess.run([ff, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", "-movflags", "+faststart", str(reel)], check=True)
    lst.unlink()
    print(f"✓ {reel.name}: {len(order)} parts")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", type=int)
    ap.add_argument("--fps", type=int, default=60)
    ap.add_argument("--port", type=int, default=8791)
    ap.add_argument("--stills", type=int)
    ap.add_argument("--at", nargs="*", type=int, default=[])
    ap.add_argument("--no-reel", action="store_true")
    ap.add_argument("--reel-only", action="store_true", help="only re-join the existing videos into 00_full_demo.mp4")
    a = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    ff = ffmpeg_exe()
    serve(a.port)
    with sync_playwright() as p:
        browser = launch(p)
        page, errors = open_page(browser, a.port, a.fps)
        print("GPU:", page.evaluate("(() => { const g = document.createElement('canvas').getContext('webgl2'); const d = g.getExtension('WEBGL_debug_renderer_info'); return d ? g.getParameter(d.UNMASKED_RENDERER_WEBGL) : 'unknown'; })()"))
        scenarios = page.evaluate("SIM.scenarios")
        if a.stills is not None:
            stills = ROOT / "test" / "stills"
            stills.mkdir(parents=True, exist_ok=True)
            page.evaluate(f"SIM.load({a.stills})")
            for t in a.at:
                page.evaluate(f"SIM.seek({t})")
                path = stills / f"s{a.stills:02d}_{t:06d}.png"
                page.screenshot(path=str(path))
                print(path)
        elif a.reel_only:
            files = {s["id"]: OUT / (f"{s['id']:02d}_{s['slug']}.mp4" if s["id"] else "00_intro.mp4") for s in scenarios}
            files = {k: v for k, v in files.items() if v.exists()}
            a.only = None
            make_reel(ff, scenarios, files)
        else:
            todo = [s for s in scenarios if (a.only is None and True) or (a.only and s["id"] in a.only)]
            files = {}
            for sc in todo:
                files[sc["id"]] = render_scenario(page, sc, a.fps, ff)
            if not a.no_reel and a.only is None:
                lst = OUT / ".concat.txt"
                order = [files[s["id"]] for s in scenarios if s["id"] in files]
                lst.write_text("".join(f"file '{f.as_posix()}'\n" for f in order), encoding="utf-8")
                reel = OUT / "00_full_demo.mp4"
                subprocess.run([ff, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", "-movflags", "+faststart", str(reel)], check=True)
                lst.unlink()
                intro = OUT / "00_intro.mp4"
                if intro.exists():
                    intro.unlink()
                print(f"✓ {reel.name}")
        if errors:
            print("Page errors:", *errors[:10], sep="\n  ")
        browser.close()


if __name__ == "__main__":
    main()
