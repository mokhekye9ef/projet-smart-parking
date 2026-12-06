// Headless check: run every scenario through the firmware port and verify the
// timings against arduino_parking/parking_esp32/parking_esp32.ino.
//   node test/timing.test.mjs            (add --verbose for the event list)
import { Simulation } from '../sim/engine.js';
import { SCENARIOS } from '../sim/scenarios.js';
import { C, LOOP_MS } from '../sim/firmware.js';

const verbose = process.argv.includes('--verbose');
const TOL = LOOP_MS + 20;          // the firmware only reacts once per loop() pass
let failures = 0, checks = 0;

function check(name, cond, detail = '') {
  checks++;
  if (!cond) { failures++; console.log(`   ✗ ${name} ${detail}`); }
  else if (verbose) console.log(`   ✓ ${name} ${detail}`);
}
const near = (a, b, tol = TOL) => Math.abs(a - b) <= tol;

for (const sc of SCENARIOS) {
  const sim = new Simulation(sc);
  let guard = 0;
  while (!sim.done && guard++ < 60 * 400) sim.step();
  const ev = sim.events;
  // firmware events are compared on the firmware clock (millis), like the .ino does
  const find = (type, pred, from = 0) => ev.find((e) => e.type === type && e.millis >= from && (!pred || pred(e)));
  const all = (type, pred) => ev.filter((e) => e.type === type && (!pred || pred(e)));
  const ms = (e) => e.millis;
  console.log(`#${sc.id} ${sc.slug}: ${(sim.t / 1000).toFixed(1)} s sim, ${ev.length} events, ended=${!!find('scenarioEnd')}`);
  check('scenario reaches its end condition', !!find('scenarioEnd'), find('timeout') ? '(timed out)' : '');

  // every plate check: buzzer on for exactly BUZZ_MS (unless the car left first)
  for (const req of all('serial', (e) => e.line.startsWith('PLATE_REQ'))) {
    const on = find('buzzer', (e) => e.on, req.millis);
    const off = find('buzzer', (e) => !e.on, req.millis);
    const idleEarly = find('state', (e) => e.state === 'IDLE', req.millis);
    if (on && off && !(idleEarly && idleEarly.millis < req.millis + C.BUZZ_MS)) {
      check(`buzzer lasts BUZZ_MS (${req.line})`, near(off.millis - on.millis, C.BUZZ_MS), `${off.millis - on.millis} ms`);
    }
    const open = find('state', (e) => e.state === 'OPEN', req.millis);
    const refused = find('state', (e) => e.state === 'REFUSED', req.millis);
    const nextReq = all('serial', (e) => e.line.startsWith('PLATE_REQ') && e.millis > req.millis)[0];
    const decision = [open, refused].filter((x) => x && (!nextReq || x.millis < nextReq.millis)).sort((a, b) => a.millis - b.millis)[0];
    if (decision) {
      const dt = decision.millis - req.millis;
      const lcd = (find('lcd', null, decision.millis) || {}).l1;
      if (lcd === 'Plaque illisible') check('no answer → refused at PLATE_WAIT_MS', near(dt, C.PLATE_WAIT_MS), `${dt} ms`);
      else check('decision not before BUZZ_MS', dt >= C.BUZZ_MS - 1 && dt <= C.BUZZ_MS + TOL + 3000, `${dt} ms`);
      if (decision.state === 'OPEN') {
        // the entry gate closes CLEAR_MS after the entry sensor stopped seeing the car
        const close = find('gate', (e) => e.gate === 'entry' && e.angle === 0, decision.millis);
        check('entry gate closes after the car passed', !!close);
        const idleText = ['Approchez-vous', 'Parking complet', 'Mauvaise place!'];
        if (close) check('LCD back to the idle text when the barrier closes', idleText.includes(close.snapshot.lcd[0]) || find('lcd', (e) => idleText.includes(e.l1), close.millis)?.millis - close.millis < 5);
      }
      if (decision.state === 'REFUSED' && lcd === 'Plaque inconnue') check('unknown plate never opens the barrier', !find('gate', (e) => e.gate === 'entry' && e.angle === 90, decision.millis) || sc.slug === 'rush_hour');
    }
  }
  // reservations
  for (const r of all('reserve', (e) => e.reserved)) {
    const end = find('reserve', (e) => !e.reserved && e.spot === r.spot, r.millis);
    if (end && end.why === 'expired') check(`reservation of P${r.spot + 1} expires at RESERVE_MS`, near(end.millis - r.millis, C.RESERVE_MS), `${end.millis - r.millis} ms`);
    if (end && end.why === 'parked') {
      const reset = find('ledsReset', null, end.millis);
      if (reset) check('white LEDs reset RESET_WAIT_MS after parking', near(reset.millis - end.millis, C.RESET_WAIT_MS), `${reset.millis - end.millis} ms`);
    }
  }
  // exit barrier: closes CLEAR_MS after opening at the earliest
  for (const o of all('gate', (e) => e.gate === 'exit' && e.angle === 90)) {
    const cl = find('gate', (e) => e.gate === 'exit' && e.angle === 0, o.millis + 1);
    check('exit gate closes again', !!cl);
    if (cl) check('exit gate open ≥ CLEAR_MS', cl.millis - o.millis >= C.CLEAR_MS, `${cl.millis - o.millis} ms`);
  }
  // per-scenario expectations
  const lcds = all('lcd').map((e) => e.l1);
  const expectLcd = { registered_car: 'Bienvenue AB123', unknown_plate: 'Plaque inconnue', parking_full: 'Parking complet', laptop_no_answer: 'Plaque illisible' };
  if (expectLcd[sc.slug]) check(`LCD shows "${expectLcd[sc.slug]}"`, lcds.includes(expectLcd[sc.slug]));
  if (sc.slug === 'car_leaves_early') check('late RESULT ignored', !!find('answerIgnored'));
  const reqs = all('serial', (e) => e.line.startsWith('PLATE_REQ')).length;
  if (sc.slug === 'reservation_timeout') check('reservation expired', !!find('reserve', (e) => e.why === 'expired'));
  if (sc.slug === 'wrong_spot') {
    check('wrong spot detected and reported', !!find('wrongSpot') && !!find('serial', (e) => e.line.startsWith('WRONG_SPOT')));
    check('reserved spot freed at once', !!find('reserve', (e) => e.why === 'wrongSpot') && !find('reserve', (e) => e.why === 'expired'));
    check('LCD shows "Mauvaise place!"', lcds.includes('Mauvaise place!'));
  }
  if (sc.slug === 'refused_car_stays') check('unknown car that stays is checked only once', reqs === 1, `${reqs} PLATE_REQ`);
  if (sc.slug === 'queue_when_full') {
    check('waiting car re-checked when a spot frees up', !!find('queueRecheck'));
    check('waiting car finally accepted', lcds.includes('Parking complet') && !!find('state', (e) => e.state === 'OPEN'));
  }
  if (sc.slug === 'second_chance') check('unreadable plate retried once, then accepted', reqs === 2 && lcds.includes('Plaque illisible') && !!find('state', (e) => e.state === 'OPEN'), `${reqs} PLATE_REQ`);
  if (sc.slug === 'laptop_no_answer') check('unreadable plate retried at most MAX_CHECKS times', reqs <= C.MAX_CHECKS, `${reqs} PLATE_REQ`);
  // the TWIN line is sent on every change and at least every TWIN_EVERY_MS
  const twins = all('serial', (e) => e.line.startsWith('TWIN '));
  check('TWIN heartbeat', twins.length > 0 && twins.every((e, i) => i === 0 || e.millis - twins[i - 1].millis <= C.TWIN_EVERY_MS + TOL));
  if (sc.slug === 'rush_hour') {
    check('rush hour: 4 accepted', all('reserve', (e) => e.reserved).length === 4, `${all('reserve', (e) => e.reserved).length}`);
    check('rush hour: unknown + full refusals', lcds.includes('Plaque inconnue') && lcds.includes('Parking complet'));
  }

  if (verbose) {
    for (const e of ev) {
      if (['pin', 'guide'].includes(e.type)) continue;
      const { snapshot, t, millis, type, ...rest } = e;
      console.log(`     ${String(t).padStart(6)} ms  ${type.padEnd(12)} ${JSON.stringify(rest)}  lcd="${snapshot ? snapshot.lcd.join(' | ') : ''}"`);
    }
  }
}
console.log(`\n${checks - failures}/${checks} checks passed`);
process.exit(failures ? 1 : 0);
