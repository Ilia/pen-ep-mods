import {card,expected,image,lut,mode,pool,ram,slots} from './card.mjs';
import assert from 'node:assert/strict';
import test from 'node:test';
import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {openLab,checkStartup} from '../../build/lab/emulator/e108/boot.mjs';
import {attachFrames} from '../../build/lab/emulator/e108/frames.mjs';
import {setProbes} from '../../third_party/om-emu/emu/src/core/interp.mjs';

function boot(files,accepted,fast=true,delay=0,record=expected){
  card(files);
  const lab=openLab({file:image(),fast:true});
  const {e,cpu:{R,SP}}=lab;
  // Same recycled-command handling as frozen e108/still.mjs, needed
  // before startup on SDXC. Do not clear errors returned by the card.
  const issue=e.sdCmd;
  e.sdCmd=(record,...args)=>{
    if(e.r32(record+8)===0x7e29c6e3) e.w32(record+48,0);
    return issue(record,...args);
  };
  e.pins.set(0x22,1);
  if(!fast)e.pins.set(0x35,0);
  attachFrames(lab);
  const names=[],closed=[],reads=[];
  const post=e.post;
  let delayed=0;
  if(delay) e.post=(callback,...args)=>{
    if(callback!==0x7e29c6e3 || e.r32(pool)>>>26!==3) return post(callback,...args);
    delayed++;
    e.at(e.labMs()+delay,()=>{
      assert.equal(e.r32(pool)>>>26,3);
      post(callback,...args);
    });
  };
  let before,stack,writes,resumed=0;
  const str=p=>Buffer.from(e.rd(p,32)).toString().split('\0')[0];
  const probes=new Map([
    [0x7e1439cc,()=>e.pins.set(0x35,1)],
    [0x7e41ad07,()=>{
      before=e.r32(pool);
      stack=R[SP];
      writes=e.card.writes;
      assert.equal(str(R[4]),'C:\\IMGSHARE\\RESERVE');
    }],
    [0x7e291515,()=>{
      if(resumed || !stack) return;
      assert.equal(e.r32(pool)>>>26,3);
      assert.equal(str(R[5]),'r');
      names.push(str(R[4]));
    }],
    [0x7e2915ea,()=>{
      if(resumed || !stack) return;
      assert.deepEqual([R[4]>>>0,R[0],R[1],e.r32(R[5]+308)],[ram+0x2000,1,e.r32(R[5]+268),0]);
      reads.push(names.length);
    }],
    [0x7e291557,()=>{
      if(resumed || !stack) return;
      assert.equal(e.r32(pool)>>>26,3);
      closed.push(names.length);
    }],
    [0x7e41ad0e,()=>{
      assert.deepEqual([R[SP],e.card.writes,e.r32(pool)>>>26],[stack,writes,accepted.length?5:6]);
      if(!delay) assert.equal(e.r32(pool)&0x03ffffff,before);
      resumed++;
    }],
  ]);
  setProbes([...probes.keys()],pc=>probes.get(pc)());
  try {
    const stop=e.run({maxLabMs:3500,maxMs:120000});
    checkStartup(lab,stop);
  } finally { setProbes([],null); }
  assert.equal(resumed,1);
  if(delay) assert.ok(delayed>=12);
  assert.deepEqual(names,slots.map(i=>`C:\\LOOKS\\ART${i}.LUT`));
  assert.deepEqual(closed,slots.filter(i=>files[i-1]));
  assert.deepEqual(reads,closed.filter(i=>files[i-1].length>=528&&files[i-1].length<=1024));
  assert.equal(e.r32(pool)>>>27,accepted.length?2:3);
  if(accepted.length){
    assert.equal(e.r32(pool)>>>26,5);
    for(const i of slots) {
      assert.equal(e.r8(ram+0x1e00+mode(i)),Number(accepted.includes(i)),`slot ${i}`);
      if(accepted.includes(i)){
        for(const base of [ram,ram-0x40000000]){
          assert.deepEqual(Buffer.from(e.rd(base+576*(i-1),576)),record(i));
        }
      }
      else assert.equal(e.r16(ram+0x1b00+44*(i-1)+12),0);
    }
  }
  assert.deepEqual(Array.from({length:16},(_,i)=>e.r32(ram+0x4000+i*4)),Array(16).fill(0xdeb4001a));
  console.log(globalThis.sdxc?'exFAT':'FAT16',before.toString(16),reads.length,'reads',accepted.length,'accepted');
  return e;
}
test('twelve buffered files',()=>boot(slots.map(lut),slots));
test('deferred block completions',()=>boot(slots.map(lut),slots,true,5));
test('ordinary start, bad neighbours, valid last slot',()=>{
  const files=slots.map(lut);
  files[1]=null;
  files[2][0]=0;
  files[3].writeUInt16LE(0,526);
  files[4]=files[4].subarray(0,527);
  files[5]=Buffer.concat([files[5],Buffer.alloc(303)]);
  files[6][706]=0;
  files[7].writeUInt16LE(1024,552);
  files[8].writeUInt16LE(63,570);
  files[9].writeUInt16LE(128,528);
  boot(files,[1,11,12],false);
});
test('no files',()=>boot([],[]));
test('only an invalid file',()=>boot([Buffer.alloc(722)],[]));
test('camera check files: colour in ART 1 and monochrome in ART 2 and 12',()=>{
  const manifest=JSON.parse(readFileSync('builds/e-p5-v27-bank-pasm.json'));
  const bank=Buffer.from(manifest.ops.find(o=>o.note==='Twelve recipes').new,'hex');
  const files=[], records=[];
  for(const [slot,source,name] of [[1,8,'SD Gold'],[2,1,'SD Leica M'],[12,5,'SD TRI-X']]){
    const r=bank.subarray((source-1)*576,source*576);
    const b=Buffer.alloc(722);
    b.write('LUT1'); b[6]=39;
    r.copy(b,16,0,536);
    r.copy(b,552,544,562);
    r.copy(b,570,540,544);
    b.write(name,706);
    files[slot-1]=b;
    records[slot]=r;
  }
  const e=boot(files,[1,2,12],true,0,i=>records[i]);
  files.forEach((b,i)=>{
    const name=Buffer.from(e.rd(ram+0x1b0c+44*i,32)).toString('utf16le').split('\0')[0];
    assert.equal(name,b.subarray(706).toString().split('\0')[0]);
  });
  if(process.env.E108_SAMPLES==='1'){
    const out='build/e-p5-v27-sd/samples/LOOKS';
    mkdirSync(out,{recursive:true});
    files.forEach((b,i)=>writeFileSync(`${out}/ART${i+1}.LUT`,b));
  }
});
