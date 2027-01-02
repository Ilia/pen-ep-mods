import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {R,S,PC,SP,A0} from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import {run,setBreakpoints,RUN_BP} from '../../third_party/om-emu/emu/src/core/interp.mjs';
import {initMemory,addRegion,DRAM_OFF,K_RAM,dbgRead,dbgWrite,st8,st16,st32,setWatchpoints} from '../../third_party/om-emu/emu/src/core/mem.mjs';

test('ART7–14 do not read past the six EXIF family IDs or labels',()=>{
  const spec=JSON.parse(readFileSync(new URL('../../builds/e-pl8-v27-crops-exif-2.json',import.meta.url)));
  const base=0x7d971020, ctx=0x60200000, out=ctx+0x8000, stack=ctx+0xf000;
  const code=Buffer.from(spec.ops.at(-1).new,'hex');
  assert.deepEqual([...code.subarray(-6)],[2,1,3,4,6,5]);
  initMemory(32<<20);
  addRegion({base,size:0x600000,kind:K_RAM,off:DRAM_OFF,name:'MAIN'});
  addRegion({base:ctx,size:0x10000,kind:K_RAM,off:DRAM_OFF+0x600000,name:'shot'});
  dbgWrite(base+0x3d600,code);
  const end=base+0x3d600+code.length;
  setWatchpoints([{id:1,lo:end,hi:end+8,kind:1},
    {id:2,lo:base+0x3d400,hi:base+0x3d600,kind:1}],
    {log:()=>assert.fail('unselected ART family accessed a name or out-of-bounds ID')});
  setBreakpoints([base+0x4c492a]);
  const original=Buffer.from('OLYMPUS DIGITAL CAMERA'.padEnd(31)+'\0');
  for (let slot=6;slot<14;slot++) {
    R.fill(0);
    R[PC]=base+0x3d600;
    R[SP]=stack;
    R[A0+3]=out;
    S.insns=0; S.limit=2000; S.fault=null;
    st32(stack+12,ctx);
    st32(stack+20,0);
    st16(ctx+18084,2);
    st8(ctx+18187,100+slot);
    st8(ctx+18889,1);
    dbgWrite(out+1448,original);
    assert.equal(run(2000),RUN_BP,JSON.stringify(S.fault));
    assert.equal(R[SP],stack);
    assert.deepEqual(Buffer.from(dbgRead(out+1448,32)),original);
  }
});
