// Writes videos/timelines/<id>_<slug>.json for every scenario without rendering any video:
// firmware millis, LCD text, gate angles, LEDs and serial lines, straight from the simulation.
// render.py writes the same files (plus the video frame count) when it renders the videos.
//   node timelines.mjs
import { mkdirSync, writeFileSync } from 'node:fs';
import { Simulation } from './sim/engine.js';
import { SCENARIOS } from './sim/scenarios.js';

const dir = new URL('./videos/timelines/', import.meta.url);
mkdirSync(dir, { recursive: true });
for (const sc of SCENARIOS) {
  const sim = new Simulation(sc);
  while (!sim.done) sim.step();
  const name = sc.id ? `${String(sc.id).padStart(2, '0')}_${sc.slug}` : '00_intro';
  writeFileSync(new URL(`${name}.json`, dir), JSON.stringify(sim.timeline(), null, 1));
  console.log(`${name}.json  ${(sim.t / 1000).toFixed(1)} s`);
}
