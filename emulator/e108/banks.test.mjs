import assert from 'node:assert/strict';
import test from 'node:test';
import { openLab, stock } from './boot.mjs';
import { start, checkLive, checkWindow } from './live.mjs';
import { press } from './menu.mjs';

const image = process.env.E108_STILLS_IMAGE;
const banks = [['mode', 0x6041d764, 0x20000], ['eerom', 0x6040d764, 0x10000]];

test('E108: reject a truncated MODE or oversized EEROM snapshot before copying it', () => {
  for (const [key, size] of [['mode', 65536], ['eerom', 65537], ['mode', 0]]) {
    const ram = { mode: Buffer.alloc(131072, 0x59).toString('base64'),
      [key]: Buffer.alloc(size, 0xa5).toString('base64') };
    const { e } = openLab({ flashState: { flash: [], ram } });
    const before = Buffer.from(e.rd(0x6040d764, 0x30000));
    const restore = e.hooks.get(0x7e141aaf).fn;
    for (let i = 0; i < 2; i++) {
      assert.throws(restore, new RegExp(`invalid E108 ${key} bank length`));
      assert.ok(before.equals(e.rd(0x6040d764, 0x30000)), 'partial settings restore');
    }
  }
});

function checkMode(e) {
  assert.deepEqual([e.r8(0x6042e294), e.r8(0x6041d7df)], [104, 1], 'saved ART 5 variant 1');
  assert.deepEqual([e.r8(0x605ea1e3), e.r8(0x605ea1e5)], [104, 1], 'live ART 5 variant 1');
}

function rejectBadPreview(lab, fast) {
  const { trace, frames } = lab;
  const reject = (change, reason) => assert.throws(() =>
    checkLive({ ...lab, trace: { ...trace, ...change } }, fast), reason);
  assert.throws(() => checkLive({ ...lab, fw: { stock: false } }, fast), /missing image jobs/);
  assert.throws(() => checkLive({ ...lab, frames: { ...frames, image: { finished: trace.paints - 2 } },
    trace: { ...trace, paints: trace.paints - 2 } }, fast), /Grainy Film cadence/);
  reject({ video: trace.video.map(() => trace.video[0]) }, /Grainy Film cadence/);
  const changes = trace.video.flatMap((v, i) => v !== trace.video[i - 1] ? [i] : []);
  const displays = trace.displays.slice();
  displays[changes.at(-2)] -= 16;
  reject({ displays }, /Grainy Film interval/);
  const delay = 80 - (lab.e.labMs() - trace.displays[changes.at(-1)]);
  reject({ displays: trace.displays.map(t => t - delay) }, /stale stock Grainy Film/);
}

function commit(file, paired) {
  const lab = start({ file });
  checkLive(lab, true);
  checkWindow(lab, [1, 0, 0]);
  // Picture Mode sits beyond the first 64 KiB of MODE; variant and
  // aspect are in the first half. Stock uses its last aspect, 3:4.
  // Select RAW first. Live Control remembers its last row on reopening.
  const select = paired ? 'OK DOWN DOWN DOWN LEFT LEFT OK OK UP UP UP UP' : 'OK UP';
  for (const key of `${select} RIGHT RIGHT RIGHT RIGHT RIGHT RIGHT RIGHT RIGHT RIGHT OK OK DOWN DOWN DOWN LEFT OK`.split(' ')) {
    press(lab, key);
  }
  checkMode(lab.e);
  const saved = lab.e.flashStateDoc();
  for (const [key, address, size] of banks) {
    const data = Buffer.from(saved.ram[key], 'base64');
    assert.equal(data.length, size, key);
    assert.ok(data.equals(lab.e.rd(address, size)), key);
  }
  const writer = start({ file, flashState: saved });
  checkLive(writer, true);
  checkMode(writer.e);
  const { flash } = writer.e.flashStateDoc();
  assert.ok(flash.length);
  return flash;
}

function restart(file, origin, capture) {
  const flash = commit(file, Boolean(capture));
  const shots = [];
  for (const fast of [true, false]) {
    const lab = start({ file, flashState: { flash: structuredClone(flash) }, fast });
    checkLive(lab, fast);
    checkWindow(lab, origin);
    checkMode(lab.e);
    if (file === stock) rejectBadPreview(lab, fast);
    assert.ok(Buffer.from(lab.e.rd(0x7e128010, 0x7ff0)).equals(lab.fw.rom.subarray(0x26ff0, 0x2efe0)),
      'changed reset-copy region at live view');
    if (capture) shots.push(capture(lab));
  }
  if (capture) assert.deepEqual(shots[1], shots[0], 'different ORF/JPEG after ordinary restart');
}

test('E108: stock restores ART 5 and portrait framing from flash alone', () => restart(stock, [9, 140, 0]));
if (image) test('E108: restored ART 5 and 65:24 precede the first shot on both paths', async () => {
  const { restoredShot } = await import('./restored-shot.mjs');
  restart(image, [7, 0, 122], restoredShot);
});
