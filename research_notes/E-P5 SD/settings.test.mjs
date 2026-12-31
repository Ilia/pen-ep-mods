// 1.X versus 1.Y with a full in-memory card. Run from the code directory.
import {card,image,lut,mode as film,pool,ram,expected} from './card.mjs';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { callBytes } from '../../build/lab/emulator/e085/frames.mjs';
import { start, checkWindow, checkLive } from '../../build/lab/emulator/e108/live.mjs';
import { press } from '../../build/lab/emulator/e108/menu.mjs';
import { attachStill } from '../../build/lab/emulator/e108/still.mjs';

const output = fileURLToPath(new URL('../../build/reports/', import.meta.url));
const reader = (...args) => execFileSync('python3', ['-I','firmware/camera/pen_camera.py',...args]);
const candidate = !process.argv.includes('--baseline');
const file = image(candidate ? 'sd' : 'bank-pasm');
const prefix = output + (candidate ? 'candidate-' : 'baseline-');
const modes = [2,100,101,102,103,104,105,106,107,108,109,119,120];
const variants = [0,1,0,1,0,1,1,0,1,0,1,1,1];

// Reviewed against stock. Diorama also changes only the current field
// of row 102. Only the fast startup restores column three here.
function expectations(slot, aspect, fast) {
  const rows = [];
  function change(id, before, after, name = null, restore = false) {
    rows.push({id, name, before:[before,before,before,before,0],
      after:[after,after,restore ? after : before,before,0]});
  }
  if (slot === 7) rows.push({id:102,name:null,before:[1,1,1,1,0],after:[0,1,1,1,0]});
  change(111,2,modes[slot],'Picture Mode',fast);
  change(262,6,111);
  if (aspect !== 1) change(271,1,aspect,'Image Aspect',fast);
  change(295,9,111);
  if (variants[slot]) change(363,0,1);
  return rows;
}

function report({ e, cpu: { R, SP, PC, PSW } }) {
  e.onIdle = () => 'stop';
  try {
    assert.equal(e.run({maxLabMs:200, maxMs:60000}).why, 'hook:idle');
  } finally {
    e.onIdle = null;
  }
  const base = 0x30000, stack = 0x3f000;
  const saved = R.slice(), ram = Buffer.from(e.rd(base, stack - base + 64));
  const pos = e.console.length, writes = e.card.writes;
  assert.equal(Buffer.from(e.rd(0x7e34ce45,16)).toString('hex'), '8078dda0aa000080084320fcdc125a4b');
  e.hook(base+7, 'report', () => 'stop');
  try {
    e.wr(base, callBytes(base,0x7e34ce45,0xf0,64));
    R[PC] = base;
    R[SP] = stack;
    R[PSW] &= ~0x800;
    assert.equal(e.run({maxInsns:10e6,maxMs:60000}).why, 'hook:report');
    assert.equal(R[SP], stack);
    assert.equal(e.card.writes, writes);
    return e.console.slice(pos);
  } finally {
    e.unhook(base+7);
    R.set(saved);
    e.wr(base,ram);
  }
}

function snapshot(lab, name, slot, aspect = 1, manual = false) {
  const variant = variants[slot];
  const { e } = lab, mode = [modes[slot],variant];
  assert.deepEqual([e.r8(0x6042e294),e.r8(0x6041d7df),e.r8(0x605ea1e3),e.r8(0x605ea1e5),
    e.r8(e.r32(0x603b9f2c+8*0x308)),e.r8(0xa087d195)],
    [...mode,...mode,aspect,!candidate && slot === 2 ? 69 : 2], name);
  if (slot && candidate) {
    const removed = name === 'removed';
    if (removed) assert.equal(e.r32(pool)>>>27,3);
    else assert.equal(e.r8(ram+0x1e00+film(slot)),1);
    assert.equal(e.r16(0x605e8c18+110),(removed?0xb500:0xb600)+film(slot));
    if (name === 'replaced') assert.deepEqual(Buffer.from(e.rd(ram+4*576,576)),expected(3));
  }
  const stem = prefix + name;
  writeFileSync(stem+'.txt', report(lab));
  writeFileSync(stem+'.json', reader('snapshot','e-p5',stem+'.txt'));
  if (slot) {
    writeFileSync(stem+'.expect',JSON.stringify(expectations(slot,aspect,['fast','replaced'].includes(name))));
    reader('check',prefix+(manual?'manual':'idle')+'.json',stem+'.json','--expect',stem+'.expect');
  }
  if (candidate) reader('check',output+'baseline-'+name+'.json',stem+'.json');
  console.log(name,...mode,aspect);
}

function restart(state) {
  const writer = start({file,flashState:state});
  checkLive(writer,true);
  const {flash} = writer.e.flashStateDoc();
  assert.ok(flash.length);
  for (const [name,fast] of [['fast',true],['ordinary',false],['replaced',true],['removed',false]]) {
    if (name==='replaced') card([null,null,null,null,lut(3)]);
    if (name==='removed') card([]);
    const boot = start({file,fast,flashState:{flash:structuredClone(flash)}});
    checkWindow(boot,[9,140,0]);
    checkLive(boot,fast);
    snapshot(boot,name,5,9);
  }
}

function manual() {
  const lab=start({file});
  checkLive(lab,true);
  attachStill(lab);
  const {e}=lab;
  const keys = path => path.split(' ').forEach(k => press(lab,k));
  e.adc[4]=80;
  e.post(0x7e1cde3b,0x7e4236b4);
  // Let the mode dial overlay expire before opening the picker.
  assert.equal(e.run({maxLabMs:5000,maxMs:60000}).why,'labtime');
  function observe(name,slot) {
    assert.deepEqual([e.r8(0x60523a54),e.r8(0x605ea1e2)], [2,6]);
    snapshot(lab,name,slot,1,true);
  }
  observe('manual',0);
  for (let slot=1;slot<=12;slot++) {
    keys(slot===1 ? 'OK UP RIGHT RIGHT RIGHT RIGHT RIGHT OK' : 'OK RIGHT OK');
    observe('manual'+slot,slot);
  }
  keys('OK '+'LEFT '.repeat(16)+'OK');
  observe('manualReturn',0);
}

function defaults() {
  const lab = start({file});
  checkLive(lab,true);
  attachStill(lab);
  const keys = path => path.split(' ').forEach(k => press(lab,k));
  snapshot(lab,'idle',0);
  keys('OK UP RIGHT RIGHT RIGHT RIGHT RIGHT OK');
  let saved;
  for (let slot = 1; slot <= 12; slot++) {
    if (slot > 1) keys('OK RIGHT OK');
    snapshot(lab,'art'+slot,slot);
    if (slot === 5) {
      keys('MENU RIGHT DOWN DOWN RIGHT DOWN MENU MENU');
      snapshot(lab,'cancel',5);
      reader('check',prefix+'art5.json',prefix+'cancel.json');
      keys('MENU RIGHT UP UP RIGHT UP OK MENU');
      snapshot(lab,'portrait',5,9);
      saved = lab.e.flashStateDoc();
      keys('MENU RIGHT UP UP RIGHT DOWN OK MENU');
      snapshot(lab,'return',5);
      reader('check',prefix+'art5.json',prefix+'return.json');
    }
  }
  restart(saved);
}

mkdirSync(output,{recursive:true});
if (process.argv.includes('--manual')) manual();
else defaults();
