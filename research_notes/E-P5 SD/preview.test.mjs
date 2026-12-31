// Exercise the MOV processing route separately from the normal no-lens
// replay. Request a populated sensor job; leave its ISP arguments alone.
import {card, image, lut, mode, ram, slots, title} from './card.mjs';
import assert from 'node:assert/strict';
import test from 'node:test';
import { start, checkLive } from '../../build/lab/emulator/e108/live.mjs';
import { checkRun } from '../../build/lab/emulator/e108/boot.mjs';
import { press } from '../../build/lab/emulator/e108/menu.mjs';
import { setProbes } from '../../build/lab/third_party/om-emu/emu/src/core/interp.mjs';
import { setWatchpoints } from '../../build/lab/third_party/om-emu/emu/src/core/mem.mjs';

const names = ['Leica M','Pro-Mist','Orange & Teal','Everything','TRI-X 400','Cine 800',
  'Portra 400','Gold 200','PRO 400H','Kodachrome 64','Velvia 50','Metropolis'];
const plain = [67,68,66,65,64,69,61,60,63,62,1452,1717];
const icon = [597,598,599,600,601,602,603,582,650,583,1453,1718];
const glyph = ['03F','041','042','043','044','045','046','047','048','040','072','077'];
const directory = 0xbff44784;
const file = image();
const keys = (lab,path) => path.split(' ').forEach(k=>press(lab,k));

function labels(e) {
  for (const [i,name] of names.entries()) {
    for (const [id,prefix] of [[plain[i],''],[icon[i],`@A${glyph[i]}@`]]) {
      const bytes = Buffer.from(prefix+name+'\0','utf16le');
      assert.deepEqual(Buffer.from(e.rd(e.r32(directory+4*id),bytes.length)),bytes);
    }
  }
}
function render(lab,key) {
  const seen = new Set();
  const ranges = slots.map(i=>({lo:ram+0x1b00+44*(i-1),hi:ram+0x1b00+44*i,kind:1,id:i}));
  setWatchpoints(ranges,{log({id,pc,addr}) {
    if (pc>=0x7e120100 && pc<0x7e121000) return;
    seen.add(id);
  }});
  try {
    press(lab,key);
    return seen;
  } finally { setWatchpoints([],null); }
}
test('English live picker and scrolling Picture Mode list',()=>{
  card();
  const lab=start({file});
  checkLive(lab,true);
  keys(lab,'MENU UP RIGHT DOWN RIGHT DOWN OK MENU OK UP RIGHT RIGHT RIGHT RIGHT');
  labels(lab.e);
  for (const i of slots) {
    const ptr=ram+0x1b00+44*(i-1);
    const text=`@A${glyph[i-1]}@${title(i)}\0`;
    assert.equal(Buffer.from(lab.e.rd(ptr,text.length*2)).toString('utf16le'),text);
    assert.deepEqual(render(lab,'RIGHT'),new Set([i]));
  }
  const list=start({file});
  checkLive(list,true);
  keys(list,'MENU UP RIGHT DOWN RIGHT DOWN OK MENU MENU RIGHT DOWN DOWN RIGHT');
  const rows = new Set();
  for (let i=0;i<20 && rows.size<12;i++) {
    for (const id of render(list,'DOWN')) rows.add(id);
  }
  assert.deepEqual(rows,new Set(slots));
});

function dispatch({e,cpu:{R,SP}},slot,custom) {
  const at=(custom?ram:0x7e121000)+(slot-1)*576;
  const mist=slot===2 && !custom;
  const seen=new Set();
  const jobs = new Map([
    [0x7e3a4586,()=>{
      // The frozen no-lens fixture normally reports no sensor payload.
      assert.equal(e.r32(R[7]+96),0x605e8c18);
      e.w16(0x602adcc0,0);
    }],
    [0x7e2305a8,()=>assert.equal(R[5]>>>0,at+544)],
    [0x7e23171c,()=>assert.deepEqual([R[7]>>>0,R[6]>>>0],[at+512,at+524])],
    [0x7e231bbd,()=>assert.equal(R[7]>>>0,at+536)],
    [0x7e232c1c,()=>{
      assert.equal(e.r32(R[SP]+44),mist ? 0x605e8c18 : 0xa087ac8c);
      assert.equal(R[4]>>>0,at);
    }],
    [0x7e22e3d1,()=>assert.equal(e.r8(R[7]+170),255)],
  ]);
  // Stop at CPU 1 submission or, for the local PRO-MIST job, the
  // following blend. Discard the machine after each observation.
  const submitted = new Error('sensor processing boundary');
  if (mist) jobs.set(0x7e402936,()=>{
    assert.deepEqual([e.r16(R[6]+32),e.r16(R[6]+34)],[218,38]);
    // The picker can return halfway through a previous video frame.
    // Wait for the blend following the requested sensor job.
    if (!seen.has(0x7e3a4586)) return;
    throw submitted;
  });
  e.block(0x9e000000,'sensor job boundary',{
    write(a,v,w) {
      if (a !== 0x9e000040 || !v) return false;
      assert.ok(!mist);
      assert.deepEqual([v,w],[0x04000000,4]);
      throw submitted;
    },
  });
  setProbes([...jobs.keys()],pc=>{
    seen.add(pc);
    jobs.get(pc)();
  });
  try {
    assert.throws(()=>e.run({maxLabMs:120,maxMs:30000}),err=>{
      if (err!==submitted) throw err;
      return true;
    });
  } finally { setProbes([],null); }
  assert.deepEqual(seen,new Set(jobs.keys()),`sensor slot ${slot}`);
  console.log('sensor slot',slot);
}
test('supplementary sensor jobs on CPU 1 and local PRO-MIST pass',()=>{
  for (const [adc,exposure,slot,custom] of [
    ...slots.map(i=>[80,6,i,true]),
    [40,4,1,false],[8,5,2,false],[512,3,12,false],
  ]) {
    card(slots.map(i=>custom || i!==slot ? lut(i) : null));
    const lab=start({file});
    checkLive(lab,true);
    const {e}=lab;
    e.adc[4]=adc;
    e.post(0x7e1cde3b,0x7e4236b4);
    checkRun(e,e.run({maxLabMs:5000,maxMs:60000}));
    keys(lab,'OK UP '+'RIGHT '.repeat(slot+4)+'OK');
    assert.equal(e.r8(0x605ea1e2),exposure);
    assert.equal(e.r8(0x605ea1e3),slot<=10 ? slot+99 : slot+108);
    assert.equal(e.r8(0x605e8c18+87),slot===2 && !custom ? 69 : exposure);
    assert.equal(e.r16(0x605e8c18+110),(custom?0xb600:0xb500)+mode(slot));
    dispatch(lab,slot,custom);
  }
});
