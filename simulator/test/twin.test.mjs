// Digital twin check: every scenario runs through the firmware simulator; the twin only gets the
// TWIN lines (and the debug lines for plates), exactly like in live mode. At the end of each scenario
// the twin must show the same board as the simulator: LCD, barriers, spot states, one car per occupied spot.
//   node test/twin.test.mjs
import { Simulation, DT } from '../sim/engine.js';
import { SCENARIOS } from '../sim/scenarios.js';
import { parseTwin, PlateTracker, TwinModel } from '../sim/twinmodel.js';

let checks = 0, failures = 0;
function check(name, cond, detail = '') {
  checks++;
  if (!cond) { failures++; console.log(`   ✗ ${name} ${detail}`); }
}

// parser
const t = parseTwin('TWIN OPEN 90 0 1 1 0 010 100 1000 Bienvenue AB123|Votre place: P1');
check('parser reads all fields', t && t.state === 'OPEN' && t.entry === 90 && t.exit === 0 && t.buzzer && t.carIn && !t.carOut &&
  t.occ.join() === 'false,true,false' && t.res.join() === 'true,false,false' && t.white.join() === 'true,false,false,false' &&
  t.lcd[0] === 'Bienvenue AB123' && t.lcd[1] === 'Votre place: P1');
check('parser rejects other lines', parseTwin('Spot P1 occupied') === null && parseTwin('TWIN IDLE 0') === null);

for (const sc of SCENARIOS) {
  const sim = new Simulation(sc);
  const twin = new TwinModel(), plates = new PlateTracker();
  let read = 0, lines = 0, guard = 0;
  while (!sim.done && guard++ < 60 * 400) {
    sim.step();
    for (; read < sim.serialLog.length; read++) {
      const { line, dir } = sim.serialLog[read];
      if (dir === 'out' && line.startsWith('TWIN ')) { twin.apply(parseTwin(line), plates.spots, plates.entry); lines++; }
      else plates.onLine(line);
    }
    twin.step(DT);
  }
  for (let k = 0; k < 60 * 8; k++) twin.step(DT);     // let the twin's cars finish their moves
  const fw = sim.fw, tw = twin.fw;
  const parked = twin.spotCar.map((c) => !!c && !c.done);
  const moving = twin.world.cars.filter((c) => !c.done && c.job).length;
  console.log(`#${sc.id} ${sc.slug}: ${lines} TWIN lines`);
  check('LCD mirrored', tw.lcdL1 === fw.lcdL1 && tw.lcdL2 === fw.lcdL2, `"${tw.lcdL1}|${tw.lcdL2}" vs "${fw.lcdL1}|${fw.lcdL2}"`);
  check('entry state mirrored', tw.entryState === fw.entryState, `${tw.entryState} vs ${fw.entryState}`);
  check('barriers mirrored', Math.round(twin.world.gate.entry) === fw.entryGate && Math.round(twin.world.gate.exit) === fw.exitGate);
  check('one twin car per occupied spot', parked.join() === fw.occupied.join(), `${parked} vs ${fw.occupied}`);
  check('no twin car stuck on the road', moving === 0, `${moving} still moving`);
  for (let i = 0; i < 3; i++) {
    if (fw.occupied[i] && plates.spots[i + 1]) check(`plate of P${i + 1} shown`, twin.spotCar[i] && twin.spotCar[i].plate === plates.spots[i + 1], twin.spotCar[i] && twin.spotCar[i].plate);
  }
}
// wrong spot in both directions (expected spot checked before and after the taken one)
for (const [expected, taken] of [[0, 1], [1, 0], [2, 0], [0, 2]]) {
  const twin = new TwinModel();
  const bits = (k) => [0, 1, 2].map((i) => (i === k ? '1' : '0')).join('');
  twin.apply(parseTwin('TWIN IDLE 0 0 0 0 0 000 000 1111 Approchez-vous|Places libres: 3'));
  twin.apply(parseTwin('TWIN CHECKING 0 0 1 1 0 000 000 1111 Lecture plaque|Patientez...'), null, 'AB123');
  twin.apply(parseTwin(`TWIN OPEN 90 0 0 1 0 000 ${bits(expected)} ${bits(expected)}0 Bienvenue AB123|Votre place: P${expected + 1}`));
  twin.apply(parseTwin(`TWIN OPEN 90 0 0 0 0 000 ${bits(expected)} ${bits(expected)}0 Bienvenue AB123|Votre place: P${expected + 1}`));
  for (let k = 0; k < 60 * 3; k++) twin.step(DT);
  twin.apply(parseTwin(`TWIN OPEN 90 0 0 0 0 ${bits(taken)} 000 ${bits(expected)}0 Mauvaise place!|P${taken + 1} au lieu de P${expected + 1}`));
  for (let k = 0; k < 60 * 10; k++) twin.step(DT);
  const cars = twin.world.cars.filter((c) => !c.done);
  check(`wrong spot P${taken + 1} instead of P${expected + 1}: the same car moves there`,
    cars.length === 1 && twin.spotCar[taken] === cars[0] && Math.abs(cars[0].pos[0] - (30 + 12 * taken)) < 1 && cars[0].plate === 'AB123',
    `${cars.length} cars, at ${cars[0] && cars[0].pos.map(Math.round)}`);
}
console.log(`\n${checks - failures}/${checks} checks passed`);
process.exit(failures ? 1 : 0);
