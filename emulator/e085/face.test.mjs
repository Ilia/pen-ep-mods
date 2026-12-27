// Compare the two E085 face predicates and the 410-record menu rule
// reader. The camera's setting store stays live throughout the sequence.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { STOCK } from '../check_e085_lv.mjs';
import { A, CALL, callAt, openLab, runStart, startupChecks, stopAtIdle } from './lv.mjs';

const image = process.env.E085_FACE_IMAGE || process.env.E085_EXIF_IMAGE;
const probe = process.env.E085_FACE_OPS;
const ctx = 0x30200;

function install({ e, fw }) {
  const edits = JSON.parse(readFileSync(probe));
  assert.equal(edits.length, 5);
  assert.equal(Buffer.from(fw.rom.subarray(0x2790f8, 0x2790fd)).toString('hex'), 'cbcbcbcbcb');
  for (const edit of edits) {
    assert.equal(edit.block, 0);
    const at = Number(edit.offset), data = Buffer.from(edit.new, 'hex');
    const old = Buffer.from(fw.rom.subarray(at, at + data.length));
    if (edit.expect) assert.equal(old.toString('hex'), edit.expect);
    else assert.equal(createHash('sha256').update(old).digest('hex'), edit.expect_sha256);
    e.flash.write(fw.blocks[0].block.load + 32 + at, data);
  }
}

function invoke(lab, pc, form, args) {
  const result = callAt(lab, pc, form, args);
  assert.ok(result.ok, `${pc.toString(16)}: ${result.why}`);
  return result.d0;
}

function setting(lab, id, tag, value) {
  if (value !== undefined) invoke(lab, 0x6e85e22a, [0xe0, 20], { 0: id, 1: value });
  const saved = invoke(lab, A.getter, CALL.getter, { 0: tag, 1: 0, 4: 0 });
  assert.equal(invoke(lab, A.info, CALL.info, { 0: id }), saved, `setting ${id}`);
  if (value !== undefined) assert.equal(saved, value, `write ${id}`);
  return saved;
}

function checkRules(lab, modified, mode) {
  const checks = [];
  const { e, cpu } = lab;
  e.hook(0x6ec0adb4, 'face rule', () => { checks.push(cpu.R[2]); });
  try {
    const grey = invoke(lab, 0x6ec0ad50, [0xf0, 48], { 0: 358, 1: 1, 4: 1, 5: 1 });
    assert.deepEqual(checks, [2, 16, 17, 20, 24, 25, modified ? 57 : 79]);
    assert.equal(grey, Number(modified && mode === 1), 'Face Priority availability');
  } finally {
    e.unhook(0x6ec0adb4);
  }
}

function predicates(lab, modified, mode, face, continuous) {
  const { e } = lab;
  const on = face === 1 && !(modified && mode === 1);
  for (const block of [0, 1, 2]) {
    e.w16(ctx + 6, block);
    const first = invoke(lab, 0x6e78862f, [0x20, 8], { 4: ctx });
    const second = invoke(lab, 0x6e788653, [0x20, 8], { 4: ctx });
    assert.equal(first, Number(block !== 1 && on));
    assert.equal(second, Number(block !== 1 && (on || (mode === 2 && continuous === 1))));
  }
  assert.equal(setting(lab, 358, 0x9121), face);
  assert.equal(setting(lab, 441, 0x6761), continuous);
}

// With all aids off in MF, every read is needed. A misdirected call
// can return the right value by accident (for example, a nearby tag).
function checkFrameReads({ e, cpu }, select) {
  const reads = [];
  const { R, MDR } = cpu;
  const info = e.hooks.get(A.info), getter = e.hooks.get(A.getter);
  const onInfo = info.fn, onGetter = getter.fn;
  const direct = () => R[MDR] >= 0x6ea6cc00 && R[MDR] < 0x6ea6cc87;
  // Entering one byte early clears d2 and falls through to the real
  // getter. Check the branch destination as well as its arguments.
  const target = () => (R[MDR] - 7 + e.r32(R[MDR] - 6)) >>> 0;
  try {
    info.fn = () => {
      if (direct()) reads.push([target(), R[0]]);
      onInfo();
    };
    getter.fn = () => {
      if (direct()) reads.push([target(), R[0], R[1], R[4]]);
      onGetter();
    };
    assert.equal(select(), 0);
    assert.deepEqual(reads, [[A.info, 7040], [A.info, 7042], [A.info, 7045],
      [A.getter, 0xc021, 0, 0], [A.info, 7041], [A.info, 7043]]);
  } finally {
    info.fn = onInfo;
    getter.fn = onGetter;
  }
}

// Frame mode 1 takes its wake from face results, mode 2 from MOV.
// Run the whole native selector, including the two stock vetoes after
// the predicate. Changing the wake source must not enable face detection.
function frameModes(lab, combined) {
  const { e } = lab;
  const select = (block = 0, flags = 0x200000, hold = 0) => {
    e.wr(ctx, Buffer.alloc(88));
    e.w32(ctx, flags);
    e.w16(ctx + 6, block);
    e.w32(ctx + 76, hold);
    return invoke(lab, 0x6e7886d2, [0x30, 12], { 4: ctx });
  };
  const set = (id, value) => {
    invoke(lab, 0x6e85e22a, [0xe0, 20], { 0: id, 1: value });
    assert.equal(invoke(lab, A.info, CALL.info, { 0: id }), value);
  };
  set(35, 0);
  set(358, 1);
  assert.equal(select(), 1);
  set(358, 0);
  assert.equal(select(), 0);
  if (!combined) return;
  for (const [id, value, auto] of [[7040, 1, 2], [7041, 1, 0], [7042, 1, 2],
    [7043, 3, 0], [7044, 2, 0], [7045, 3, 2]]) {
    set(id, value);
    for (const mode of [0, 2, 1]) {
      set(35, mode);
      set(358, 0);
      const wanted = mode === 1 && id !== 7044 ? 2 : auto;
      assert.equal(select(), wanted, `Face OFF, mode ${mode}, aid ${id}`);
      // The real shooting context also carries unrelated bits. Only
      // 0x8000 and 0x20 in their respective words veto the selector.
      assert.equal(select(0, 0x3e1012b, 0x301), wanted);
      set(358, 1);
      assert.equal(select(), mode === 1 ? wanted : 1, `Face ON, mode ${mode}, aid ${id}`);
      assert.deepEqual([select(1), select(2), select(0, 0), select(0, 0x208000), select(0, 0x200000, 32)],
        [0, 0, 0, 0, 0]);
    }
    set(id, 0);
    assert.equal(select(), 0);
  }
  checkFrameReads(lab, select);
}

async function replay(file, modified) {
  const lab = await openLab(file);
  if (modified && probe) install(lab);
  const failed = startupChecks(runStart(lab)).filter(([, ok]) => !ok);
  assert.deepEqual(failed, []);
  assert.ok(stopAtIdle(lab));
  const { e } = lab;
  assert.equal(e.r32(0x6ee88388), modified ? 0x6e87a923 : 0x6ec0b874);
  if (modified) assert.equal(createHash('sha256').update(e.rd(0x6e87a900, 73)).digest('hex'),
    '5096f5ef70d3f4c248c3d6b29f24ccb124e17dd17cef2849da8330568677b8a1');
  for (const [face, continuous, assist] of [[1, 0, 0], [0, 1, 0], [0, 0, 0], [1, 0, 1]]) {
    setting(lab, 111, 0x8de1, assist);
    setting(lab, 358, 0x9121, face);
    setting(lab, 441, 0x6761, continuous);
    for (const mode of [0, 1, 2, 1, 0]) {
      setting(lab, 35, 0xc021, mode);
      checkRules(lab, modified, mode);
      predicates(lab, modified, mode, face, continuous);
      assert.equal(setting(lab, 111, 0x8de1), assist, 'S-AF+MF');
    }
  }
  frameModes(lab, modified && !probe);
  assert.deepEqual(e.denied, []);
  assert.ok(e.errLog.every(line => line.includes('0x2a001001')));
}

if (image) test('E085: MF suppresses both face predicates and greys Face Priority without changing AF', async () => {
  await replay(STOCK, false);
  await replay(image, true);
});
