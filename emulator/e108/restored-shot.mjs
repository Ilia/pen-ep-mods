// First exposure after a flash-only restart. Check the running ISP
// selector as well as the settings the two writers actually receive.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { listFat } from '../../third_party/om-emu/emu/src/boot/e101card.mjs';
import { checkWindow } from './live.mjs';
import { checkFile, rawShot } from './raw-capture.mjs';
import { attachRawEngine } from './raw-engine.mjs';
import { checkRecording } from './recording.mjs';
import { attachStill } from './still.mjs';

const digest = bytes => createHash('sha256').update(bytes).digest('hex');
const natural = [3, 0x7e448ac0, '76f69fe0a6600ea815a48595f8f970a08ea06a1933cc63870c0ed2e4b7d8a8e7'];
const triX = [74, 0x7e12dc00, 'ebaef70b61490c66117cdfc2117ac4bbc80f55637c4c813d26d399a4b080d158'];

function checkColour(record) {
  const cmio = record.subarray(11412, 17176);
  const words = (at, n) => Array.from({ length: n }, (_, i) => cmio.readUInt16LE(at + 2 * i));
  assert.deepEqual(words(44, 4), [276, 238, 232, 284], 'film WB');
  assert.deepEqual(words(898, 9), [102, 128, 26, 102, 128, 26, 102, 128, 26], 'mono matrix');
  // Five pairs of 12-byte E-P1 wheel tables; Grainy Film is neutral.
  assert.equal(digest(cmio.subarray(1324, 1444)),
    'b7ae8f848d934ef22f3cfcad096ed44861c600365a8794323aef123b616a737d', 'film wheels');
  assert.deepEqual(words(1684, 10), [256, 256, 0, 0, 256, 256, 256, 256, 256, 256], 'film gains');
}

export function restoredShot(lab) {
  const { e, cpu: { R, SP }, frames } = lab;
  assert.deepEqual([e.r8(0x6041d9a1), e.r8(0x6041d9c0)], [1, 1], 'paired RAW');
  const errors = new Map(e.errSeen), processing = [];
  attachStill(lab);
  attachRawEngine(e);
  const { trace, records } = rawShot(lab, 2, false, new Map([
    [0x7e232c1c, () => processing.push([e.r8(R[SP] + 8), R[4], digest(e.rd(R[4], 512))])],
    [0x7e5c39af, () => processing.push('RAW')],
    [0x7e5c3cb8, () => processing.push('lengths')],
    [0x7e3e6e29, () => processing.push(['TIFF', e.r16(R[4] + 17376)])],
  ]));
  // Stock selects Natural on both sides of RAW start. Only the pass
  // between the two writers selects Grainy Film, now mapped to TRI-X.
  assert.deepEqual(processing, [natural, 'RAW', natural, 'lengths', ['TIFF', 2], triX, ['TIFF', 0]],
    'paired RAW and TRI-X processing order');
  checkRecording(trace, 5, e.labMs(), true);
  checkWindow({ trace }, [7, 0, 122]);
  assert.deepEqual(trace.review, [[0x7e73900e, 720, 265], [0x7e73900e, 720, 265], [0x7e7390b0, 720, 130]]);
  assert.deepEqual([frames.starts, frames.stops], [2, 1]);
  assert.ok(e.labMs() - trace.wakes.at(-1) < 100, 'stale MOV after review');
  assert.deepEqual(e.errSeen, errors);
  assert.equal(e.card.unknown.size, 0);
  assert.equal(e.store.get(0x9a900030) & 0x21, 0x21);
  assert.doesNotMatch(e.console, /Damage ON/);
  const files = listFat(e.card.img);
  assert.deepEqual(files.map(f => f.path), ['/DCIM/100OLYMP/PB140001.ORF', '/DCIM/100OLYMP/PB140001.JPG']);
  return files.map((file, i) => {
    checkColour(records[i]);
    return checkFile(file, records[i], 5, true, [7, 4608, 1704]);
  });
}
