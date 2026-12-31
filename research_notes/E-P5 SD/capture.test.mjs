import {card, expected, image, lut, mode, pool, ram, slots} from './card.mjs';
import assert from 'node:assert/strict';
import test from 'node:test';
import {readFileSync} from 'node:fs';
import {start, checkLive} from '../../build/lab/emulator/e108/live.mjs';
import {checkRun} from '../../build/lab/emulator/e108/boot.mjs';
import {press} from '../../build/lab/emulator/e108/menu.mjs';
import {attachStill} from '../../build/lab/emulator/e108/still.mjs';
import {attachRawEngine} from '../../build/lab/emulator/e108/raw-engine.mjs';
import {rawShot, checkFile} from '../../build/lab/emulator/e108/raw-capture.mjs';
import {checkRecording} from '../../build/lab/emulator/e108/recording.mjs';
import {listFat} from '../../build/lab/third_party/om-emu/emu/src/boot/e101card.mjs';

const keys=(lab,path)=>path.split(' ').forEach(k=>press(lab,k));
test('E-P1 MONO in ART 2 across PASM, then Natural',()=>{
  const mono=readFileSync(new URL('../E-P1 SD loader/stage5/MONO-ART3.LUT',import.meta.url));
  card([null,mono]);
  const lab=start({file:image(),sizeMiB:240});
  const {e,cpu:{R,SP}}=lab;
  checkLive(lab,true);
  attachStill(lab);
  attachRawEngine(e);
  keys(lab,'OK DOWN DOWN DOWN LEFT LEFT LEFT LEFT LEFT OK OK UP UP UP UP OK');
  for(const [sample,programme,film] of [[80,6,false],[80,6,true],[40,4,true],[8,5,true],[512,3,true],[80,6,false]]){
    e.adc[4]=sample;
    e.post(0x7e1cde3b,0x7e4236b4);
    checkRun(e,e.run({maxLabMs:5000,maxMs:60000}));
    if(film && programme===6) keys(lab,'OK '+'RIGHT '.repeat(6)+'OK');
    if(!film && e.r8(0x605ea1e3)===101) keys(lab,'OK '+'LEFT '.repeat(6)+'OK');
    assert.deepEqual([e.r8(0x605ea1e2),e.r8(0x605ea1e3)],[programme,film?101:2]);
    const writers=[],gains=[];
    const {records}=rawShot(lab,2,false,new Map([
      [0x7e3e6e29,()=>writers.push(e.r16(R[4]+17376))],
      [0x7e402936,()=>assert.fail('inherited Soft Focus')],
      [0x7e231d62,()=>{
        if(writers.length<2) gains.push([writers.length,e.r8(R[SP]+30),R[1]>>>0]);
      }],
    ]));
    assert.deepEqual(writers,[2,0]);
    assert.equal(records[1].readUInt16LE(17448),programme);
    assert.equal(records[1].readUInt16LE(18145),film?0xb665:0);
    assert.deepEqual(gains.at(-1),[film?1:0,programme,film?0:0x00c8009e]);
    console.log('JPEG chroma',programme,film,gains);
  }
});
function shoot(lab,slot,sd){
  const {e,cpu:{R,SP}}=lab;
  const address=(sd?ram:0x7e121000)+576*(slot-1);
  const mist=!sd && slot===2;
  const inputs=new Set(), writers=[], jpeg=[];
  const probes=new Map([
    [0x7e3e6e29,()=>writers.push(e.r16(R[4]+17376))],
    [0x7e232c1c,()=>{
      assert.equal(R[4]>>>0,address);
      if(writers.length===1) jpeg.push(e.r8(R[SP]+8));
    }],
  ]);
  for (const [pc,reg,offset] of [[0x7e2305a8,5,544],[0x7e23171c,7,512],
    [0x7e231bbd,7,536],[0x7e23f767,4,540]]) {
    probes.set(pc,()=>{
      assert.equal(R[reg]>>>0,address+offset,`ART ${slot} offset ${offset}`);
      inputs.add(offset);
    });
  }
  const {trace,records}=rawShot(lab,2,false,probes);
  checkRecording(trace,mist?2:0,e.labMs(),true);
  assert.deepEqual(inputs,new Set([512,536,540,544]));
  assert.deepEqual(writers,[2,0]);
  if(!mist) assert.ok(jpeg.includes(6));
  assert.equal(e.r8(0x6042e294),mode(slot));
  const files=listFat(e.card.img).filter(f=>/\.(JPG|ORF)$/.test(f.path)).slice(-2);
  assert.deepEqual(files.map(f=>f.path.slice(-3)),['ORF','JPG']);
  records.forEach((record,i)=>{
    assert.equal(record.readUInt16LE(18145),(sd?0xb600:0xb500)+mode(slot));
    assert.equal(record[17471],mist?101:2);
    checkFile(files[i],record,mist?2:0,false);
  });
  if(sd) assert.deepEqual(Buffer.from(e.rd(address,576)),expected(slot));
  assert.equal(e.r32(pool)>>>26,5);
  console.log('M pair',slot,sd?'SD':'built-in');
}

test('Manual paired exposures use their own tables, including ART 2 and the two-digit paths',()=>{
  for(const first of [1,5,9,0]){
    card(slots.map(i=>first || i>2 ? lut(i) : null));
    const lab=start({file:image(),sizeMiB:240});
    checkLive(lab,true);
    attachStill(lab);
    attachRawEngine(lab.e);
    keys(lab,'OK DOWN DOWN DOWN LEFT LEFT LEFT LEFT LEFT OK OK UP UP UP UP OK');
    const {e}=lab;
    e.adc[4]=80;
    e.post(0x7e1cde3b,0x7e4236b4);
    checkRun(e,e.run({maxLabMs:5000,maxMs:60000}));
    let current=0;
    for(const slot of first ? slots.slice(first-1,first+3) : [1,2,3]){
      keys(lab,'OK '+'RIGHT '.repeat(current?1:slot+4)+'OK');
      current=slot;
      shoot(lab,slot,Boolean(first)||slot>2);
    }
  }
});
