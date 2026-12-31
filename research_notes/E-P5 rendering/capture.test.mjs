import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync } from 'node:fs';
import test from 'node:test';
import { start, checkLive, checkWindow } from '../../build/lab/emulator/e108/live.mjs';
import { checkRun } from '../../build/lab/emulator/e108/boot.mjs';
import { press } from '../../build/lab/emulator/e108/menu.mjs';
import { attachStill } from '../../build/lab/emulator/e108/still.mjs';
import { attachRawEngine } from '../../build/lab/emulator/e108/raw-engine.mjs';
import { rawShot, checkFile } from '../../build/lab/emulator/e108/raw-capture.mjs';
import { checkRecording } from '../../build/lab/emulator/e108/recording.mjs';
import { listFat } from '../../build/lab/third_party/om-emu/emu/src/boot/e101card.mjs';
import { setProbes } from '../../build/lab/third_party/om-emu/emu/src/core/interp.mjs';

const file = process.env.E108_NEUTRAL;
const digest = bytes => createHash('sha256').update(bytes).digest('hex');
const modes = [2,100,101,102,103,104,105,106,107,108,109,119,120];
// ADC 4 feeds the dial's own debounce task. Don't force an ISP selector:
// the RAW preparation and finished JPEG can use different ones.
const dial = process.env.E108_DIAL ?? 'P';
const [adc,position,exposure] = {P:[512,8,3], A:[40,1,4], S:[8,0,5], M:[80,2,6]}[dial];
const reference = `build/natural-${dial}.json`;
const keys = (lab, path) => path.split(' ').forEach(k => press(lab, k));
const recipe = slot => 0x7e121000 + (slot-1)*576;
// Compare with the original, independently pinned recipe bytes from 1.W.
const bank = file && Buffer.from(JSON.parse(readFileSync('builds/e-p5-v27-bank.json'))
  .ops.find(o => o.note === 'Twelve recipes').new, 'hex');
const mist = slot => slot === 2 ? 2 : 0;

function blend(e,sp,output,slot) {
  assert.equal(slot,2,'unexpected Soft Focus');
  const input = e.r32(sp+16), type = e.r16(input);
  assert.ok(type === 1 || type === 2);
  assert.deepEqual([e.r16(input+6),e.r16(output+32),e.r16(output+34)],[69,218,38]);
  return type;
}

function preview({ e, cpu: { R, SP }, frames }, slot) {
  const { started, finished } = frames.image;
  const before = frames.frames, ticks = [], wb = [], commands = new Set();
  e.wHooks.set(0x9c000040, value => commands.add(value));
  let blends = 0;
  setProbes([0x7e39f9a4, 0x7e23f6e8, 0x7e402936, 0x7e23f767], pc => {
    if (pc === 0x7e402936) {
      assert.equal(blend(e,R[SP],R[6],slot),2);
      blends++;
    }
    if (pc === 0x7e23f767 && slot) assert.equal(R[4],recipe(slot)+540);
    if (pc === 0x7e39f9a4) ticks.push([e.r8(0xa087d195), R[3]]);
    if (pc === 0x7e23f6e8) wb.push([e.r16(R[4]+8), e.r16(R[4]+10), e.r8(R[4]+16)]);
  });
  try {
    checkRun(e, e.run({maxLabMs:260, maxMs:30000}));
  } finally {
    setProbes([], null);
    e.wHooks.delete(0x9c000040);
  }
  assert.equal(e.r8(0x605ea1e3), modes[slot]);
  assert.ok(ticks.length >= 14 && wb.length >= 14);
  for (const tick of ticks) assert.deepEqual(tick, [mist(slot) ? 69 : 2,0]);
  for (const tuple of wb) assert.deepEqual(tuple, [exposure,2,0]);
  const jobs = frames.image.started - started;
  if (file) assert.equal(e.r16(0x605e8c18+110),slot ? 0xb500+modes[slot] : 0);
  if (mist(slot)) assert.ok(blends >= 13, `only ${blends} blends`);
  assert.ok(Math.abs(jobs - (2 + mist(slot)) * (frames.frames - before)) <= 4);
  assert.ok(Math.abs(frames.image.finished - finished - jobs) <= 1);
  return [...commands].sort();
}

function capture(lab, slot) {
  const { e, cpu: { R, SP }, frames } = lab;
  const errors = new Map(e.errSeen), events = [], jobs = [];
  const { starts, stops } = frames;
  assert.deepEqual([e.r8(0x6041d9a1), e.r8(0x6041d9c0)], [1,1]);
  const video = preview(lab, slot);
  const at = recipe(slot), inputs = new Set();
  let stillBlends = 0;
  const probes = new Map([
    [0x7e232c1c, () => events.push(['Y', e.r8(R[SP]+8), R[4], digest(e.rd(R[4],512))])],
    [0x7e22f5d4, () => events.push(['RGB', R[3]])],
    [0x7e2305af, () => {
      const entry = ['matrix', e.r8(R[7]+87), e.r32(R[7]+20),
        Buffer.from(e.rd(R[2],18)).toString('hex')];
      // The number of video frames around the review pause can vary.
      if (R[7] === 0x605e8c18) {
        assert.equal(slot,2);
        assert.deepEqual(entry,['matrix',69,0,'800000000000000080000000000000008000']);
      } else events.push(entry);
    }],
    [0x7e402936, () => { if (blend(e,R[SP],R[6],slot) === 1) stillBlends++; }],
    [0x7e5c39af, () => events.push('RAW')],
    [0x7e5c3cb8, () => events.push('lengths')],
    [0x7e3e6e29, () => events.push(['TIFF', e.r16(R[4]+17376)])],
  ]);
  if (slot) {
    assert.deepEqual(Buffer.from(e.rd(at,576)),bank.subarray((slot-1)*576,slot*576));
    for (const [pc,reg,offset] of [[0x7e2305a8,5,544],[0x7e23171c,7,512],
      [0x7e231bbd,7,536],[0x7e23f767,4,540]]) {
      probes.set(pc,() => {
        assert.equal(R[reg],at+offset,`slot ${slot}, input ${offset}`);
        inputs.add(offset);
        if (offset === 512) assert.equal(R[6],at+524);
      });
    }
  }
  e.wHooks.set(0x9c000040, v => { if (v && v !== 0x1000000 && v !== 0x4000000) jobs.push(v); });
  const { trace, records } = rawShot(lab, 2, false, probes);
  e.wHooks.delete(0x9c000040);
  checkWindow({trace}, [1,0,0]);
  checkRecording(trace, mist(slot), e.labMs(), true);
  assert.deepEqual([frames.starts - starts, frames.stops - stops], [1,1]);
  assert.equal(e.card.unknown.size, 0);
  assert.deepEqual(e.errSeen, errors);
  assert.equal(e.r8(0x6042e294), modes[slot]);
  const files = listFat(e.card.img).slice(-2);
  assert.deepEqual(files.map(f => f.path.slice(-3)), ['ORF','JPG']);
  files.forEach((f,i) => checkFile(f, records[i], mist(slot), false));
  if (slot) {
    assert.deepEqual(inputs,new Set([512,536,540,544]));
    assert.equal(stillBlends,Number(slot===2));
    for (const record of records) {
      assert.equal(record.readUInt16LE(18145),0xb500+modes[slot]);
      assert.deepEqual([...record.subarray(18139,18145)],Array(6).fill(0));
    }
    const curves = events.filter(v => v[0]==='Y');
    assert.ok(curves.length >= 2);
    const writers = events.flatMap((v,i) => v[0] === 'TIFF' ? [i] : []);
    assert.deepEqual(writers.map(i => events[i][1]),[2,0]);
    const jpeg = events.slice(writers[0]+1,writers[1]);
    if (slot !== 2) {
      assert.ok(jpeg.some(v => v[0]==='matrix' && v[1]===exposure),`${dial} JPEG selector`);
      assert.ok(jpeg.some(v => v[0]==='Y' && v[1]===exposure && v[2]===at),
        `${dial} ART ${slot} missing recipe between ORF and JPEG writers: ${JSON.stringify(jpeg)}`);
    }
    for (const [,mode,ptr,hash] of curves) {
      assert.ok(mode===3 || mode===exposure || (mode===69 && slot===2));
      assert.equal(ptr,at);
      assert.equal(hash,digest(bank.subarray((slot-1)*576,(slot-1)*576+512)));
    }
  }
  const colour = records.map(r => [44,898,1324,1684].map((off,i) =>
    digest(r.subarray(11412+off, 11412+off+[20,36,120,20][i]))));
  return { video, jobs, events, colour };
}

test('stock Natural and independent live and paired recording jobs', () => {
  const control = file && JSON.parse(readFileSync(reference));
  const runs = [];
  for (const first of file ? [1,4,7,10] : [1]) {
    const lab = start({file, sizeMiB:240});
    checkLive(lab, true);
    attachStill(lab);
    attachRawEngine(lab.e);
    keys(lab, 'OK DOWN DOWN DOWN LEFT LEFT LEFT LEFT LEFT OK OK UP UP UP UP OK');
    const {e} = lab;
    if (dial !== 'P') {
      e.adc[4] = adc;
      e.post(0x7e1cde3b,0x7e4236b4);
      checkRun(e,e.run({maxLabMs:1500,maxMs:30000}));
    }
    assert.deepEqual([e.r8(0x60523a54),e.r8(0x605ea1e2),e.r8(0x605e8c18+87)],
      [position,exposure,exposure],dial);
    for (const slot of [0, ...(file ? [first,first+1,first+2] : [0])]) {
      if (slot) keys(lab, 'OK ' + 'RIGHT '.repeat(slot === first ? first+4 : 1) + 'OK');
      const run = capture(lab, slot);
      console.log('slot', slot, 'processing', digest(JSON.stringify(run)));
      if (file && !slot) assert.deepEqual(run, control[0]);
      else if (file && slot!==2) {
        assert.deepEqual(run.jobs,control[1].jobs);
        assert.deepEqual(run.video,control[1].video);
      }
      else runs.push(run);
      if (slot) {
        const repeated = capture(lab,slot);
        assert.deepEqual(repeated.colour,run.colour);
        assert.deepEqual(repeated.events,run.events);
      }
    }
    if (file) {
      keys(lab,'OK ' + 'LEFT '.repeat(first+6) + 'OK');
      const natural = capture(lab,0);
      // The invalid cache key requires a fresh Natural curve load.
      assert.deepEqual(natural, control[0]);
    }
  }
  if (!file) writeFileSync(reference, JSON.stringify(runs, null, 2));
});

// Check the combined Cb/Cr value after native scaling and clamping, not
// just the source pointer. Natural may reuse the preceding pass.
test('monochrome JPEG chroma after a dial change', {skip:!file}, () => {
  const lab=start({file,sizeMiB:240});
  const {e,cpu:{R,SP}}=lab;
  checkLive(lab,true);
  attachStill(lab);
  attachRawEngine(e);
  keys(lab,'OK DOWN DOWN DOWN LEFT LEFT LEFT LEFT LEFT OK OK UP UP UP UP OK');
  for (const [sample,programme,slot] of [[80,6,0],[80,6,1],[40,4,1],[8,5,5],[512,3,5],[80,6,5],[80,6,0]]) {
    e.adc[4]=sample;
    e.post(0x7e1cde3b,0x7e4236b4);
    checkRun(e,e.run({maxLabMs:5000,maxMs:60000}));
    if (slot===1 && programme===6) keys(lab,'OK RIGHT RIGHT RIGHT RIGHT RIGHT OK');
    if (slot===5 && programme===5) keys(lab,'OK RIGHT RIGHT RIGHT RIGHT OK');
    if (!slot && e.r8(0x605ea1e3)===104) keys(lab,'OK '+'LEFT '.repeat(9)+'OK');
    assert.deepEqual([e.r8(0x605ea1e2),e.r8(0x605ea1e3)],[programme,modes[slot]]);
    const writers=[],gains=[];
    const {records}=rawShot(lab,2,false,new Map([
      [0x7e3e6e29,()=>writers.push(e.r16(R[4]+17376))],
      [0x7e231d62,()=>{
        if (writers.length<2) gains.push([writers.length,e.r8(R[SP]+30),R[1]>>>0]);
      }],
    ]));
    assert.deepEqual(writers,[2,0]);
    assert.equal(records[1].readUInt16LE(17448),programme);
    assert.equal(records[1].readUInt16LE(18145),slot ? 0xb500+modes[slot] : 0);
    console.log('JPEG chroma',programme,slot,gains);
    // Stock Natural uses 282/256 of the native 144 and 182 base gains.
    assert.deepEqual(gains.at(-1),[slot ? 1 : 0,programme,slot ? 0 : 0x00c8009e]);
  }
});
