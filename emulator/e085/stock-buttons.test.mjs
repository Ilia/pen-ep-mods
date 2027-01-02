import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { setProbes } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { STOCK } from '../check_e085_lv.mjs';
import { A, CALL, callAt, replayFor, stopAtIdle } from './lv.mjs';
import { boot, capture, display, KEYS, plane, press } from './session.mjs';

const image = process.env.E085_EXIF_IMAGE;
const sequence = [
  ['CUSTOM', 4, 6], ['CUSTOM2', 4, 6], ['RIGHT', 4, 6], ['LEFT', 4, 6],
  ['HALF', 2, 3], ['MENU', 3, 2], ['MENU', 2, 3], ['CUSTOM', 4, 6],
  ['CUSTOM2', 4, 6], ['HALF', 2, 3], ['CUSTOM2', 2, 31], ['HALF', 2, 3],
  ['CUSTOM', 4, 6], ['HALF', 2, 3],
];

function lcd(e, pixels) {
  return createHash('sha256').update(display(e, pixels).rgb).digest('hex');
}

// Inspected stock composites, before and after the shooting icons fade.
// These four have IS 1 and −3.0 in phase. Keep the split phase out of
// the general comparison: it occurs only at the fade in the second trace.
const shooting = [
  '04f0f587169874c2089a5230cefb0a280c9e809ce6d80bf30079648928bcb01e',
  '44498926ac1f2bb5baf3fbfa6d51c225d7dc055e95bb8cc745187338b80d9505',
  'fbe8296043752dbe71b4558ef771f1b104ed7be3a2e4ad4e4c1d3df417d857dd',
  'a49d975bf60139bc56b23ad4d62487f4b0c01e3247d922d81f6e82aec61e46a7',
];
const split = 'cd7898dba98792b7c15d34e673be12fc7b5a658f2e15c7abd98a5623c5510744';

// Moving the first stock key by one millisecond changes the redraw
// schedule after HALF. Require one whole replay, never a mix of frames
// from the two schedules. Both boots must still open in 4/9.
function compareOpening(stock, adjacent, candidate) {
  const frames = [...shooting, split];
  const samples = phases => Array.from(phases, i => [-30, frames[i]]);
  assert.deepEqual(stock.samples, samples('0000111000111100011100001133222233322233'), 'stock +101 ms redraw');
  const screens = stock.screens.slice();
  assert.equal(screens.length, sequence.length);
  assert.deepEqual([screens[11], screens[13]], [shooting[2], shooting[1]]);
  screens[11] = shooting[3];
  screens[13] = shooting[0];
  assert.deepEqual(adjacent.screens, screens, 'stock +102 ms key screens');
  assert.deepEqual(adjacent.samples, samples('0011100011110001110000111044443332223333'), 'stock +102 ms redraw');
  assert.deepEqual(candidate, candidate.screens[11] === screens[11] ? adjacent : stock, 'Fn opening LCD sequence');
}

function compare(stock, candidate, delay) {
  if (delay !== 3) assert.deepEqual(candidate, stock);
  const phase = hash => {
    const index = shooting.indexOf(hash);
    assert.notEqual(index, -1, `unknown shooting LCD ${hash}`);
    return index;
  };
  const states = ({ screens, samples }) => {
    assert.equal(screens.length, sequence.length);
    assert.equal(samples.length, 40);
    assert.deepEqual([...new Set(samples.map(([bias]) => bias))], [-30]);
    const frames = samples.map(([, hash]) => phase(hash));
    assert.equal(new Set(frames).size, 4);
    const changes = [];
    for (let i = 1; i < frames.length; i++) {
      if ((frames[i] ^ frames[i - 1]) & 1) changes.push(i);
    }
    assert.ok(changes.length >= 10 && changes.length <= 13, 'M meter blink cadence');
    return {
      screens: screens.map((hash, i) => sequence[i][2] === 3 ? phase(hash) >> 1 : hash),
      initial: frames[0], icons: frames.map(index => index >> 1), changes,
    };
  };
  const a = states(stock), b = states(candidate);
  assert.deepEqual(b.screens, a.screens, `Fn sequence at +${delay} ms`);
  // An inverted blink has exactly the same transition times.
  assert.equal(b.initial, a.initial, 'initial M meter blink phase');
  assert.deepEqual(b.icons, a.icons);
  assert.equal(b.changes.length, a.changes.length);
  for (const [i, tick] of a.changes.entries()) assert.ok(Math.abs(tick - b.changes[i]) <= 1, 'blink phase');
}

// On the pinned early-blink builds the last HALF release lands one
// blink sample earlier. Require the complete +3 ms stock trace,
// including all 14 key screens.
function controlsOpening(stock, adjacent, candidate) {
  compare(stock, adjacent, 3);
  const phases = seq => Array.from(seq, i => [-30, shooting[i]]);
  assert.deepEqual(stock.samples, phases('0001110000111000111100013332223333222333'));
  assert.deepEqual(adjacent.samples, phases('0011110001110000111000113322223332223333'));
  assert.equal(stock.screens[13], shooting[1]);
  assert.deepEqual(adjacent.screens, [...stock.screens.slice(0, 13), shooting[0]]);
  assert.deepEqual(candidate, adjacent);
}

// The native-label build keeps the same 14 key screens. On stock,
// starting 1.75 ms later moves the icon fade by two 100 ms samples.
// Require that entire stock run, including the meter under the icons.
function nativeOpening(stock, adjacent, candidate) {
  const phases = seq => Array.from(seq, i => [-30, shooting[i]]);
  assert.deepEqual(stock.samples, phases('0001110000111000111100013332223333222333'));
  assert.deepEqual(adjacent.screens, stock.screens);
  assert.deepEqual(adjacent.samples, phases('0001110000111000111100011133222333222233'));
  assert.deepEqual(candidate, adjacent);
}

test('E085: reject a mixed M-mode trace even when it matches a changed reference', () => {
  const samples = phases => Array.from(phases, i => [-30, shooting[i]]);
  const stock = { screens: [...shooting], samples: samples('0001110000111000111100013332223333222333') };
  const adjacent = { ...stock, samples: samples('0001110000111000111100011133222333222233') };
  const mixed = structuredClone(adjacent);
  mixed.samples[24] = stock.samples[24];
  nativeOpening(stock, adjacent, structuredClone(adjacent));
  assert.throws(() => nativeOpening(stock, adjacent, mixed), { code: 'ERR_ASSERTION' });
  assert.throws(() => nativeOpening(stock, mixed, mixed), { code: 'ERR_ASSERTION' });
});

function replayKey(lab, events, [key, group, state]) {
  const { e } = lab;
  events.length = 0;
  press(lab, key);
  assert.equal(replayFor(e, 300).why, 'labtime');
  const s = capture(lab);
  assert.deepEqual(events, [0x02000000 | KEYS[key], 0x02010000 | KEYS[key]], key);
  assert.deepEqual([s.guiSuper, s.guiState, s.picture, s.aspect], [group, state, 2, 1], key);
  return lcd(e, s.pixels);
}

async function replay(file, flash, delay) {
  const lab = await boot(file, { flashState: { flash: structuredClone(flash) } });
  const { e, cpu } = lab, events = [];
  assert.deepEqual([e.r16(0x60542368), e.r8(0x6055f505), e.bcLog.length], [1, 1, 7]);
  const errors = e.errLog.length;
  const screens = [], samples = [], bias = [];
  let grids = 0;
  setProbes([0x6e85beeb, 0x6e8711ac, 0x6e874888], pc => {
    if (pc === 0x6e8711ac) {
      assert.ok(e.rd(cpu.R[5] >>> 0, 18 * 18 * 4).every(v => !v), 'stale AE sample');
      grids++;
      return;
    }
    if (pc === 0x6e874888) {
      bias.push(cpu.R[0] << 16 >> 16);
      return;
    }
    const key = cpu.R[0];
    if (key >>> 24 === 2 || key === 0) events.push(key);
  });
  try {
    if (delay) assert.equal(replayFor(e, delay).why, 'labtime');
    for (const [i, step] of sequence.entries()) {
      // At +101 and +102 ms stock still has the opening state at the first
      // sample. The next key must reach 4/6 without a retry.
      const expected = i === 0 && (delay === 101 || delay === 102) ? ['CUSTOM', 4, 9] : step;
      screens.push(replayKey(lab, events, expected));
    }
    grids = 0;
    bias.length = 0;
    for (let i = 0; i < 40; i++) {
      assert.equal(replayFor(e, 100).why, 'labtime');
      samples.push([e.r16(0x6034e20c) << 16 >> 16, lcd(e, plane(e))]);
    }
  } finally {
    setProbes([], null);
  }
  assert.ok(stopAtIdle(lab));
  assert.ok(grids >= 200 && bias.length >= 14, 'meter stopped');
  assert.deepEqual([...new Set(bias)], [-2969], 'native M exposure before display clipping');
  assert.deepEqual(e.errLog.slice(errors), []);
  for (const [id, value] of [[36, 6], [72, 15135], [74, 2252]]) {
    const result = callAt(lab, A.info, CALL.info, { 0: id });
    assert.deepEqual([result.ok, result.d0], [true, value], `setting ${id}`);
  }
  return { screens, samples };
}

if (image) test('E085: default Fn assignments preserve the M-mode meter and full LCD', async () => {
  const first = await boot(STOCK);
  const saved = await boot(STOCK, { flashState: first.e.flashStateDoc() });
  const { flash } = saved.e.flashStateDoc();
  const digest = createHash('sha256').update(readFileSync(image)).digest('hex');
  const nativeLabels = [
    '10f901fb9b2edca8d1f2b6241813828c6c08a90494fab751891d4c088692972b',
    'a3c038a5423c2d66fe930fdfc62c2c9ee58030c90ba149bef1c7b0b1aed59c64',
    'f0931799c6a8b9988e679347a96f236d61711cff0f58a2b169882759594724aa',
    'a9c09a3355ba18ce641e05c7f85cbdb6ac2cb988972f60557dd2f1a760c972ea',
    'e18ed4b3e71f4a2f5c56c19ee15aebcf347623a82182d95b5ffe4e7f182ef576',
  ].includes(digest);
  const earlyBlink = [
    '1d44fe69b74ecc91862f2f5ab81752907c7184f7f0549c130cc91fcd1bf37e57',
    'f519d5ec977fe12cc74347b56c9fcfd9bdec19a3bf9e10def6b83ffd74079aa4',
    '464bbe790afae09b84916eeb2963107163f8d9a4413c6d44fbf4de3f1b080ac0',
    'af0923bc6cba8d647deb0b954477a9f3d091ea4b1b9eef1e3fb09d27bd6514a8',
    '3bf5adf8480a843255f80d025d1306f60bac9cb3f6c0be559340150c91044e9a',
    '98798ac5781609182c1a940e6e132ec313787f0a2b7031082cc772c2189c95af',
    'd82eddbf45001f0dedefb47703a120d0000fd9324008dc5d9ad94c82e427e375',
    'b854ef9a87cf29c0072e5c41b24f481d76df88e6d8f5ee2027bf655e059efd03',
    '650530d33ede5703eb5ea66a365c96527dd84ddac55506514e5ffe5983646fbc',
    '42ff492d3be0972fc2f0197577e4c8514d05f18df945f0d035b89ce0e8cd3683',
  ].includes(digest);
  let adjacent;
  for (const delay of [0, 3, 17, 101]) {
    const stock = delay === 3 && adjacent ? adjacent : await replay(STOCK, flash, delay);
    const candidate = await replay(image, flash, delay);
    if (nativeLabels && delay === 0) {
      nativeOpening(stock, await replay(STOCK, flash, 1.75), candidate);
    } else if (earlyBlink && delay === 0) {
      adjacent = await replay(STOCK, flash, 3);
      controlsOpening(stock, adjacent, candidate);
    } else if (delay === 101) compareOpening(stock, await replay(STOCK, flash, 102), candidate);
    else compare(stock, candidate, delay);
  }
});
