// Exercise the diagnostic's actual calls and register frames, with short
// file-service replies. The continuous lab separately runs the real services.
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {R,S,PC,SP,D0,A0} from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import {run,setBreakpoints,RUN_BP} from '../../third_party/om-emu/emu/src/core/interp.mjs';
import {initMemory,addRegion,DRAM_OFF,K_RAM,dbgRead,dbgWrite,setWatchpoints} from '../../third_party/om-emu/emu/src/core/mem.mjs';

const spec=JSON.parse(readFileSync(new URL('../../builds/e-pl8-v27-crops-sd-probe.json',import.meta.url)));
const base=0x7d971020, stack=0x605c15a4, site=base+0xe0bdc8;
const open=base+0x510c65, read=base+0x510df7, close=base+0x510c6e;
const album=0x60960c7c, mode=0x7e7f4f76, handle=0x60200000;
initMemory(32<<20);
addRegion({base,size:0x1000000,kind:K_RAM,off:DRAM_OFF,name:'MAIN'});
addRegion({base:stack-1024,size:2048,kind:K_RAM,off:DRAM_OFF+0x1000000,name:'album'});
dbgWrite(site,Buffer.from('dd9d4e70ff0004','hex'));
for (const op of spec.ops.slice(194)) dbgWrite(base+Number(op.offset),Buffer.from(op.new,'hex'));
for (const [address,mask,size] of [[open,0,4],[read,0xf0,24],[close,0xb0,16]]) {
  dbgWrite(address+1,Buffer.from([0xdf,mask,size]));
}
setWatchpoints([{id:1,lo:base,hi:base+0x1000000,kind:2}],{log:()=>assert.fail('wrote MAIN')});

function stop(address) {
  setBreakpoints([open,read,close,site+7]);
  assert.equal(run(500),RUN_BP,JSON.stringify(S.fault));
  assert.equal(R[PC],address);
  R[PC]++; // Resume on the return instruction, past the service breakpoint.
}

for (const length of [null,0,63,64,722,1024,2048]) {
  test(`Existing album: discard ART5 (${length ?? 'missing'}) and open album once`,()=>{
    R.fill(0);
    S.insns=0; S.fault=null; S.limit=5000;
    R[PC]=site;
    R[SP]=stack;
    R[A0]=album;
    R[A0+1]=mode;
    R[D0+2]=43;
    R[A0+2]=album;
    stop(open);
    assert.deepEqual(Buffer.from(dbgRead(R[A0],18)),Buffer.from('C:\\LOOKS\\ART5.LUT\0'));
    assert.deepEqual(Buffer.from(dbgRead(R[A0+1],3)),Buffer.from('rd\0'));
    R[A0]=length===null ? 0 : handle;
    if (length!==null) {
      for (let pos=0;pos<=length && pos<1024;pos+=64) {
        stop(read);
        assert.deepEqual([R[A0+1],R[D0],R[D0+1]],[handle,1,64]);
        assert.ok(R[A0]>=R[SP]+24+12 && R[A0]+64<=stack-32);
        R[D0]=Math.min(64,length-pos);
        dbgWrite(R[A0],Buffer.alloc(R[D0],0xa5));
      }
      stop(close);
      assert.equal(R[A0],handle);
      R[D0]=0;
    }
    stop(open);
    assert.deepEqual([R[A0],R[A0+1],R[D0+2],R[A0+2],R[SP]],[album,mode,43,album,stack-4]);
    R[A0]=handle+4;
    stop(site+7);
    assert.deepEqual([R[SP],R[A0]],[stack,handle+4]);
  });
}
