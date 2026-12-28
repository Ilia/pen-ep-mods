import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { setProbes } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { compose } from '../../third_party/om-emu/emu/src/boot/e101screen.mjs';
import { checkRun } from './boot.mjs';

const keys = new Map([
  ['MENU', [0x89, 10]], ['LEFT', [7, 40]], ['DOWN', [6, 135]], ['RIGHT', [8, 245]],
  ['UP', [5, 300]], ['INFO', [0x1205, 360]],
  ['OK', [4, null, 0x35]], ['FN', [0x120a, null, 0x31]], ['MAGNIFY', [0x120b, null, 0x42]],
]);

// Only the indexed panels. The update file does not contain the camera's
// background pictures. Use the same flat video underlay on every replay.
export function panelPixels(e) {
  const flags = e.store.get(0x9a900030);
  assert.ok(flags & 1, 'E108 OSD disabled');
  assert.equal(e.store.get(0x9a9000e0) & 0xffff, 720, 'E108 OSD width');
  assert.equal(e.store.get(0x9a9000e8), 480, 'E108 OSD height');
  const order = ['p4a', 'p4b', 'p8'].filter((_, i) => flags & (4 >> i));
  const screen = compose(e, { order });
  assert.ok(screen.stats.p8 > 0, 'empty E108 OSD');
  return screen.rgb;
}

export function panel(e) {
  return createHash('sha256').update(panelPixels(e)).digest('hex');
}

function switchKey(e, adc, pin, down) {
  if (adc === null) {
    e.pins.set(pin, down ? 0 : 1);
  } else {
    e.adc[3] = down ? adc : 1023;
    if (down) e.post(0x7e1cde3b, 0x7e4236ac);
  }
}

function watch({ e, cpu }, edges, missing) {
  // 0x7E34A827 rejects a ROM picture larger than the destination.
  // Only an absent entry in the background table explains this error.
  setProbes([0x7e1ccf76, 0x7e34a827], pc => {
    if (pc === 0x7e1ccf76) edges.push(cpu.R[0]);
    else {
      const entry = e.r32(0x605d3088);
      assert.equal(e.r32(entry + 4), 0xffffffff, 'unexpected ROM picture length');
      missing.push(entry);
    }
  });
}

export function press(lab, key) {
  const { e } = lab;
  assert.ok(keys.has(key), 'unknown E108 key');
  const [id, adc, pin] = keys.get(key);
  const edges = [], missing = [], expectedErrors = new Map(e.errSeen);
  watch(lab, edges, missing);
  try {
    switchKey(e, adc, pin, true);
    e.at(e.labMs() + 100, () => switchKey(e, adc, pin, false));
    checkRun(e, e.run({ maxLabMs: 700, maxInsns: 300e6, maxMs: 30000, clock() {
      const { user, system } = process.cpuUsage();
      return (user + system) / 1000;
    } }));
  } finally {
    setProbes([], null);
  }
  assert.deepEqual(edges, [0x02000000 | id, 0x02010000 | id], key);
  // errLog only retains the first three instances. Check every occurrence.
  const background = `${0x1f000004}:${0x7e34a843}`;
  if (missing.length) expectedErrors.set(background, (expectedErrors.get(background) ?? 0) + missing.length);
  assert.deepEqual(e.errSeen, expectedErrors, `${key}: unexpected firmware errors`);
  return panel(e);
}
