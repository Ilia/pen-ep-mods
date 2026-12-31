// Run from the code directory. Stock and candidate must give identical
// reports, including unknown rows. Both use the same settings reader.
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { callBytes } from '../../build/lab/emulator/e085/frames.mjs';
import { start, checkWindow, checkLive } from '../../build/lab/emulator/e108/live.mjs';
import { press } from '../../build/lab/emulator/e108/menu.mjs';
import { attachStill } from '../../build/lab/emulator/e108/still.mjs';
import { shutter } from '../../build/lab/emulator/e108/shutter.mjs';
import { stockJobs } from './stock-jobs.mjs';

const output = fileURLToPath(new URL('../../build/reports/', import.meta.url));
const reader = (...args) => execFileSync('python3', ['-I','firmware/camera/pen_camera.py',...args]);
const file = process.env.E108_NEUTRAL;
const prefix = output + (file ? 'candidate-' : 'stock-');
const modes = [2,100,101,102,103,104,105,106,107,108,109,119,120];
const variants = [0,1,0,1,0,1,1,0,1,0,1,1,1];
const selectors = [2,70,69,71,72,74,73,86,85,91,96,163,181];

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

function snapshot(lab, name, slot, aspect = 1, variant = variants[slot], drive = false) {
  const { e } = lab, mode = [modes[slot],variant];
  assert.deepEqual([e.r8(0x6042e294),e.r8(0x6041d7df),e.r8(0x605ea1e3),e.r8(0x605ea1e5),
    e.r8(e.r32(0x603b9f2c+8*0x308)),e.r8(0xa087d195)],
    [...mode,...mode,aspect,file && slot !== 2 ? 2 : selectors[slot]], name);
  const stem = prefix + name;
  writeFileSync(stem+'.txt', report(lab));
  writeFileSync(stem+'.json', reader('snapshot','e-p5',stem+'.txt'));
  if (drive) return;
  if (slot && variant === variants[slot]) {
    writeFileSync(stem+'.expect',JSON.stringify(expectations(slot,aspect,name === 'fast')));
    reader('check',prefix+'idle.json',stem+'.json','--expect',stem+'.expect');
  }
  if (file) reader('check',output+'stock-'+name+'.json',stem+'.json');
  console.log(name,...mode,aspect);
}

function driveChanges(name) {
  const timer = name === 'timer1';
  if (!['high1','low1','timer1'].includes(name)) return [];
  const rows = [{id:35,name:null,before:[0,16,16,16,0],after:[16,16,16,16,0]}];
  function pair(id,old,value,initial=0) {
    // A restriction changes the effective field only.
    rows.push({id,name:null,before:[old,old,initial,initial,0],after:[value,timer?value:old,initial,initial,0]});
  }
  if (timer) {
    pair(0,0,1);
    pair(87,2,12,2);
    rows.push({id:684,name:null,before:[1,1,1,1,0],after:[0,1,1,1,0]});
  }
  pair(644,1,0);
  if (name!=='low1') pair(650,2,0);
  pair(717,1,0);
  return rows.sort((a,b)=>a.id-b.id);
}

function drives() {
  for (const name of ['high','low','timer']) {
    const lab = start({file});
    checkLive(lab,true);
    let step = 0;
    const done = () => {
      const slot = name !== 'timer' && step !== 1 ? 0 : 2;
      const point = name + step++;
      snapshot(lab,point,slot,1,0,true);
      if (file) {
        const stem = prefix+point;
        // Verify the timer against an independent stock selection of
        // the same timer, including any native dependent settings.
        if (point === 'timer1') {
          reader('check',output+'stock-explicit.json',stem+'.json');
        }
        writeFileSync(stem+'.expect',JSON.stringify(driveChanges(point)));
        reader('check',output+'stock-'+point+'.json',stem+'.json','--expect',stem+'.expect');
      }
      console.log(point);
    };
    // The same keys as the frozen Drive fixture, stopping after every OK.
    const path = name === 'timer'
      ? ['OK UP RIGHT RIGHT RIGHT RIGHT RIGHT RIGHT OK','OK DOWN DOWN RIGHT OK','OK LEFT OK']
      : [name === 'high' ? 'OK DOWN RIGHT OK' : 'OK DOWN RIGHT RIGHT OK',
         'OK UP UP RIGHT RIGHT RIGHT RIGHT RIGHT RIGHT OK','OK LEFT LEFT LEFT LEFT LEFT LEFT OK'];
    for (const group of path) {
      for (const key of group.split(' ')) press(lab,key);
      done();
    }
  }
}

function stockTimer() {
  assert.ok(!file);
  const lab=start({});
  checkLive(lab,true);
  for (const key of 'OK UP RIGHT RIGHT RIGHT RIGHT RIGHT RIGHT OK OK DOWN DOWN RIGHT RIGHT RIGHT OK'.split(' ')) {
    press(lab,key);
  }
  snapshot(lab,'explicit',2,1,0,true);
}

function softFocus() {
  const lab = start({file});
  const {e,cpu:{R,SP}} = lab;
  checkLive(lab,true);
  attachStill(lab);
  // Pop Art II, then Add Effects -> Soft Focus. Confirm both submenus.
  const path = 'MENU RIGHT DOWN DOWN RIGHT DOWN DOWN DOWN DOWN DOWN RIGHT ' +
    'RIGHT DOWN OK DOWN RIGHT DOWN OK OK OK MENU';
  for (const key of path.split(' ')) press(lab,key);
  snapshot(lab,'soft',1,1,2);
  const tag = id => e.r8(e.r32(0x603b9f2c + 8*(id >>> 4)));
  assert.deepEqual([tag(0x6201),tag(0x61c1)], [1,1]);
  const curves = [], records = [];
  let blends = 0;
  const trace = shutter(lab,new Map([
    [0x7e402936, () => blends++],
    [0x7e232c1c, () => curves.push([e.r8(R[SP]+8),R[4]])],
    [0x7e3e6e29, () => records.push([17471,18147,18139,18140].map(i => e.r8(R[4]+i)))],
  ]));
  assert.deepEqual(records, file ? [[2,0,0,0]] : [[100,2,1,1]]);
  assert.deepEqual(curves, file ? Array(3).fill([3,0x7e121000]) : [[3,0x7e448ac0],[102,0x7e44ccc0]]);
  assert.equal(blends === 0, Boolean(file));
  assert.deepEqual(trace.recording.at(-1), [file ? '88/13' : '88/10',0]);
  assert.deepEqual([tag(0x6201),tag(0x61c1),tag(0x44c1),tag(0x9481)], [1,1,2,100]);
  console.log('Soft Focus blends',blends);
}

function restart(state) {
  const writer = start({file,flashState:state});
  checkLive(writer,true);
  const {flash} = writer.e.flashStateDoc();
  assert.ok(flash.length);
  for (const fast of [true,false]) {
    const boot = start({file,fast,flashState:{flash:structuredClone(flash)}});
    checkWindow(boot,[9,140,0]);
    checkLive(boot,fast);
    snapshot(boot, fast ? 'fast' : 'ordinary',5,9);
  }
}

function manual() {
  const lab=start({file});
  checkLive(lab,true);
  attachStill(lab);
  if (!file) stockJobs(lab);
  const {e}=lab;
  const keys = path => path.split(' ').forEach(k => press(lab,k));
  e.adc[4]=80;
  e.post(0x7e1cde3b,0x7e4236b4);
  // Let the mode dial overlay expire before opening the picker.
  assert.equal(e.run({maxLabMs:5000,maxMs:60000}).why,'labtime');
  function observe(name,slot) {
    assert.deepEqual([e.r8(0x60523a54),e.r8(0x605ea1e2)], [2,6]);
    snapshot(lab,name,slot,1,variants[slot],true);
    if (slot) {
      writeFileSync(prefix+name+'.expect',JSON.stringify(expectations(slot,1,false)));
      reader('check',prefix+'manual.json',prefix+name+'.json','--expect',prefix+name+'.expect');
    }
    if (file) reader('check',output+'stock-'+name+'.json',prefix+name+'.json');
    console.log(name,modes[slot],variants[slot]);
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
  if (!file) stockJobs(lab);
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
if (process.argv.includes('--soft')) softFocus();
else if (process.argv.includes('--manual')) manual();
else if (process.argv.includes('--explicit')) stockTimer();
else if (process.argv.includes('--drive')) drives();
else defaults();
