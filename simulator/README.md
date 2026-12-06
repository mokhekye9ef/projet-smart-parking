# Smart Parking — simulator and digital twin

A 3D, firmware-accurate simulation of the parking prototype, and a digital twin built on the same scene.

- `sim/firmware.js` is a line-by-line port of `arduino_parking/parking_esp32/parking_esp32.ino`. It only sees
  sensor values (cm, FC-51 level, Sharp mV) and serial lines, the same way the real ESP32 does. The cars are only
  "drivers"; everything the parking does comes from the firmware.
- `twin.html` shows the **real** board: it reads the `TWIN` lines the ESP32 sends over USB (relayed by
  `laptop/plate_server.py`) and rebuilds the scene from them — barriers, LCD, LEDs, buzzer, and the cars,
  inferred from the entry/exit/spot sensors.

## Setup
```
npm install          # three.js, once
```

## Run it
- **Interactive simulator:** start the `simulator` preview (or `python -m http.server 8770 --directory simulator`),
  then open http://localhost:8770. Pick a scenario, play/pause (space), restart (R), scrub, change speed or camera.
- **Digital twin, live:** run `python laptop/plate_server.py --port COM5 --camera 0` and open
  http://localhost:5000/twin/. Buttons: *Direct* (live, polled every 150 ms), *Relecture* (last 10 minutes at 4×),
  *Simulation* (any scenario below, no hardware). Add `--lan` to open it from a phone (plates masked).
- **Digital twin without hardware:** http://localhost:8770/twin.html?source=sim&scenario=9.
- **Tests:** `npm test` runs both suites:
  - `test/timing.test.mjs` (113 checks, `--verbose` for the event list): buzzer = 3 s, decision ≥ 3 s,
    no-answer timeout = 8 s, gate close = 6 s after the sensor clears, reservation = 30 s, LED reset = 3 s
    against the `.ino` constants; wrong-spot detection, queue when full, second chance, one check only for an
    unknown plate, `TWIN` heartbeat every 2 s.
  - `test/twin.test.mjs` (78 checks): every scenario is replayed through the twin from its `TWIN` lines only.
    It checks that the twin's LCD, state and gates match the firmware, that there is one car per occupied spot,
    that no car stays stuck, the plates, and wrong-spot parking in all 4 directions.
- **Timelines:** `npm run timelines` writes `videos/timelines/*.json` (firmware millis, LCD, gates, LEDs, serial)
  for every scenario, without rendering video.
- **Videos:** `python render.py` renders every scenario plus `videos/00_full_demo.mp4`
  (`--only 1 2`, `--fps 30`, `--stills 1 --at 4000 7000`). It needs `pip install playwright` and ffmpeg,
  and uses the installed Edge. The `.mp4` files are not in Git.

## Scenarios
| # | | |
|---|---|---|
| 1 | registered_car | registered plate, free spot, guided to it |
| 2 | unknown_plate | refused, the barrier stays closed until the car leaves |
| 3 | parking_full | registered plate but no spot: "Parking complet" |
| 4 | laptop_no_answer | no answer in 8 s: "Plaque illisible" |
| 5 | car_leaves_early | the answer arrives after the car has left: ignored |
| 6 | reservation_timeout | the guided car never parks: spot freed after 30 s |
| 7 | wrong_spot | the car parks in another free spot: reservation moved, "Mauvaise place!" |
| 8 | car_exits | exit barrier |
| 9 | rush_hour | several cars in a row, entries and exits |
| 10 | refused_car_stays | unknown car that stays: checked once only |
| 11 | queue_when_full | the car waits at the entry and gets in when a spot frees up |
| 12 | second_chance | first read fails (laptop offline), the automatic retry succeeds |

## Files
| | |
|---|---|
| `sim/firmware.js` | ESP32 loop() port: IDLE/CHECKING/OPEN/REFUSED, debounce, spots, LEDs, serial, TWIN lines |
| `sim/world.js` | board layout (cm), car paths, kinematics, servo barriers, HC-SR04 / FC-51 / Sharp models, laptop OCR |
| `sim/engine.js` | deterministic fixed-step simulation (60 Hz physics, loop() every 100 ms) |
| `sim/scenarios.js` | the 12 scenarios + captions |
| `sim/scene.js`, `sim/hud.js` | Three.js scene, camera director, HUD overlay |
| `sim/twinmodel.js` | digital twin model (no DOM): `parseTwin`, plate tracking, cars inferred from the sensors |
| `sim/twin.js`, `twin.html` | twin page: live / replay / simulation sources, side panel, voice announcements |
| `timelines.mjs` | writes `videos/timelines/*.json` |

## Assumptions
- One `loop()` pass ≈ 100 ms (three `readCm()` calls with `delay(30)` each). Setup takes 1.8 s.
- The laptop answers ~2.2 s after `PLATE_REQ` (EasyOCR over 8 frames on CPU).
- GH012 and JK345 are simulator-only plates added to the database for the full/rush-hour scenarios.
- The twin knows the board state, not the cars: a car is placed where the sensors see one and driven along the
  same paths as the simulator. A reply that arrives after the car has left is ignored by the ESP32, but the
  laptop still logs the plate (scenario 5).
