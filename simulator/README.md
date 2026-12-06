# Smart Parking — video simulator

A 3D, firmware-accurate simulation of the parking prototype. `sim/firmware.js` is a line-by-line port of
`arduino_parking/parking_esp32/parking_esp32.ino`. It only sees sensor values (cm, FC-51 level, Sharp mV)
and serial lines, the same way the real ESP32 does. The cars are only "drivers"; everything the parking does
comes from the firmware.

## Run it
- **Interactive player:** start the `simulator` preview (or `python -m http.server 8770 --directory simulator`),
  then open http://localhost:8770. Pick a scenario, play/pause (space), restart (R), scrub, change speed or camera.
- **Timing test:** `node test/timing.test.mjs` (add `--verbose` for the full event list). It checks buzzer = 3 s,
  decision ≥ 3 s, no-answer timeout = 8 s, gate close = 2 s after the sensor clears, reservation = 30 s and
  LED reset = 3 s against the `.ino` constants.
- **Videos:** `python render.py` renders every scenario plus `videos/00_full_demo.mp4`
  (`--only 1 2`, `--fps 30`, `--stills 1 --at 4000 7000`). It needs `pip install playwright` and ffmpeg,
  and uses the installed Edge.

## Files
| | |
|---|---|
| `sim/firmware.js` | ESP32 loop() port: IDLE/CHECKING/OPEN/REFUSED, debounce, spots, LEDs, serial |
| `sim/world.js` | board layout (cm), car paths, kinematics, servo barriers, HC-SR04 / FC-51 / Sharp models, laptop OCR |
| `sim/engine.js` | deterministic fixed-step simulation (60 Hz physics, loop() every 100 ms) |
| `sim/scenarios.js` | the 10 scenarios + captions |
| `sim/scene.js`, `sim/hud.js` | Three.js scene, camera director, HUD overlay |
| `videos/timelines/*.json` | per-scenario event log (firmware millis, LCD text, gate angles, LEDs, serial) |

## Assumptions
- One `loop()` pass ≈ 100 ms (three `readCm()` calls with `delay(30)` each). Setup takes 1.8 s.
- The laptop answers ~2.2 s after `PLATE_REQ` (EasyOCR over 8 frames on CPU).
- GH012 and JK345 are simulator-only plates added to the database for the full/rush-hour scenarios.

## Firmware behaviour the simulation shows (simulated as written, not fixed)
- **A refused car that stays is re-checked every ~9 s.** REFUSED → IDLE after 6 s, the car is still detected,
  so a new `PLATE_REQ` starts with the buzzer (scenario 10).
- **A car can park in any free spot.** The assigned spot keeps flashing and its guide LED stays on until the
  30 s reservation expires (scenario 7).
- **A reply that arrives after the car has left is ignored.** That's correct, but the laptop still logs the plate (scenario 5).
- **The laptop side** is `laptop/plate_server.py` (USB serial, `PLATE_REQ` / `RESULT`); the simulator models its
  answer delay only.
