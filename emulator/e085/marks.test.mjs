// Run the E085 screen-aid probe as MN10300 code. No camera image is patched.
import assert from 'node:assert/strict';
import test from 'node:test';
import { readFileSync } from 'node:fs';
import { R, S, PC, SP, D0 } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { resetInterp, run, setBreakpoints, RUN_BP } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { initMemory, addRegion, DRAM_OFF, K_RAM, dbgWrite, dbgRead, st32 } from '../../third_party/om-emu/emu/src/core/mem.mjs';
import { callBytes } from './frames.mjs';
import { display } from './screen.mjs';

const probe = process.env.E085_MARKS;
const entry = 0x6ea6d000, frame = 0x6da76300, plane = 0x6ea80000, af = 0x6d87bf00;
const stub = 0x60030000, view = stub + 64, stack = 0x6003f000;
const size = 448 * 240;

function load() {
  initMemory(8 << 20);
  resetInterp();
  for (const [i, base] of [stub, entry, frame, plane, af].entries()) {
    addRegion({ base, size: base === entry ? 0x1000 : 0x100000, off: DRAM_OFF + i * 0x100000, kind: K_RAM, name: 'probe' });
  }
  dbgWrite(entry, readFileSync(probe));
  // The compiler's movm prologue saves its own registers.
  dbgWrite(stub, Buffer.from(callBytes(stub, entry, 0, 0)));
  setBreakpoints([stub + 7]);
}

function render(video, width, height, peak, zebra, boxes) {
  const x = (720 - width) / 2, y = (480 - height) / 2;
  const args = [frame, plane, boxes ? af : 0, x, y, x + width, y + height, peak, zebra];
  args.forEach((word, i) => st32(view + 4 * i, word));
  dbgWrite(frame, video);
  if (boxes) dbgWrite(af, boxes);
  dbgWrite(plane, Buffer.alloc(size + 4, 0xa5));
  R.fill(0);
  R[PC] = stub;
  R[SP] = stack;
  R[D0] = view;
  S.limit = 5e6;
  S.insns = 0;
  S.fault = null;
  assert.equal(run(S.limit), RUN_BP, `guest fault at ${R[PC].toString(16)}: ${JSON.stringify(S.fault)}`);
  assert.deepEqual([R[PC], R[SP]], [stub + 7, stack]);
  if (boxes) assert.ok(boxes.equals(dbgRead(af, size)), 'guest wrote to the AF plane');
  return { drawn: R[D0], data: Buffer.from(dbgRead(plane, size + 4)) };
}

// The expected ink is specified in output coordinates, independently of
// the guest's sampling and stride arithmetic. Compare padding and tail too.
function expected(ink) {
  const bytes = Buffer.alloc(size + 4, 0xa5);
  for (let y = 0; y < 240; y++) {
    for (let x = 0; x < 360; x++) bytes[y * 448 + x] = ink(x, y);
  }
  return bytes;
}

function compare(actual, reference) {
  assert.equal(actual.drawn, 1);
  const i = actual.data.findIndex((v, j) => v !== reference[j]);
  assert.equal(i, -1, `plane offset ${i}: got ${actual.data[i]}, expected ${reference[i]}`);
}

test('E085 marks: horizontal and vertical gradients, sensitivity, clipping and AF handoff', { skip: !probe }, () => {
  load();
  const video = Buffer.alloc(1600 * 480, 0xff);
  for (let i = 0; i < video.length; i += 2) video[i] = 20;
  // Both gradients at once, with different signs. Chroma is deliberately white.
  const centre = 1600 * 240 + 2 * 400;
  video[centre + 2] = 45;
  video[centre + 1600] = 5;
  const dot = expected((x, y) => (x >> 1) === 100 && (y >> 1) === 60 ? 5 : 0);
  const blank = expected(() => 0);
  for (const [threshold, result] of [[24, dot], [40, dot], [64, blank], [0, blank]]) {
    compare(render(video, 640, 480, threshold, 0), result);
  }
  const boxes = Buffer.alloc(size);
  boxes[360] = 2;
  const active = render(video, 640, 480, 40, 0, boxes);
  compare(active, dot);
  const store = new Map([[0x9a900030, 8], [0x9a900040, 0xaea80000], [0x9a900394, 0xff554c]]);
  const { stats, rgb } = display({ store, rd: () => active.data });
  assert.equal(stats.img3, 16);
  assert.deepEqual([...rgb.slice(3 * (240 * 720 + 400), 3 * (240 * 720 + 400) + 3)], [254, 0, 0]);
  boxes[239 * 448 + 359] = 2;
  const busy = render(video, 640, 480, 40, 235, boxes);
  assert.equal(busy.drawn, 0);
  assert.ok(busy.data.every(b => b === 0xa5));
  boxes[239 * 448 + 359] = 0;
  compare(render(video, 640, 480, 40, 0, boxes), dot);
  for (const limit of [220, 235, 250]) {
    video[centre] = limit - 1;
    compare(render(video, 640, 480, 0, limit), blank);
    video[centre]++;
    compare(render(video, 640, 480, 40, limit), expected((x, y) => dot[y * 448 + x] ? 6 : 0));
  }
});

test('E085 zebra: all nine centred LCD rectangles, including both guard cells', { skip: !probe }, () => {
  load();
  const video = Buffer.alloc(1600 * 480, 240);
  // Visible cell bounds [left, right) x [top, bottom) after the guard.
  for (const [w, h, left, right, top, bottom] of [
    [640, 480, 12, 168, 2, 118], [640, 360, 12, 168, 17, 103],
    [640, 426, 12, 168, 9, 111], [480, 480, 32, 148, 2, 118],
    [360, 480, 47, 133, 2, 118], [608, 480, 16, 164, 2, 118],
    [640, 320, 12, 168, 22, 98], [640, 274, 12, 168, 28, 92],
    [640, 236, 12, 168, 33, 87],
  ]) {
    const ref = expected((x, y) => x >= left * 2 && x < right * 2 && y >= top * 2 && y < bottom * 2 ? 6 : 0);
    compare(render(video, w, h, 0, 235), ref);
  }
});
