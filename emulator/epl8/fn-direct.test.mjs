// Run the pinned E126 opcodes without a card or a stock firmware download.
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {R,S,PC,SP,MDR,D0,A0} from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import {run,setBreakpoints,RUN_BP} from '../../third_party/om-emu/emu/src/core/interp.mjs';
import {initMemory,addRegion,DRAM_OFF,K_RAM,dbgWrite,ld16,st16,st32,setWatchpoints} from '../../third_party/om-emu/emu/src/core/mem.mjs';

const base=0x7d971020, stack=0x6025f000, history=0x60726818, item=0x604a2408;
const tag=0x464e006f, down=0x02000004, up=0x02010004;
const spec=JSON.parse(readFileSync(new URL('../../builds/e-pl8-v27-crops-fn-2.json',import.meta.url)));
initMemory(32<<20);
addRegion({base,size:0x1000000,kind:K_RAM,off:DRAM_OFF,name:'MAIN'});
addRegion({base:0x60000000,size:0x800000,kind:K_RAM,off:DRAM_OFF+0x1000000,name:'fixture'});
for (const offset of ['0x37cec0','0x9da5e5','0xe9cf00']) {
  dbgWrite(base+Number(offset),Buffer.from(spec.ops.find(op=>op.offset===offset).new,'hex'));
}
function enter(offset) {
  R.fill(0);
  R[PC]=base+offset;
  R[SP]=stack-48;
  S.insns=0; S.fault=null; S.limit=500;
}
function stop(...targets) {
  setBreakpoints(targets);
  assert.equal(run(S.limit),RUN_BP,JSON.stringify(S.fault));
}

test('Fn Picture Mode tags one OK pair and returns through the shared epilogue',()=>{
  enter(0x37cf20);
  for (const event of [down,up]) {
    stop(base+0x210b5);
    assert.deepEqual([R[D0],R[D0+1],R[A0]],[event,tag,0]);
    R[PC]=R[MDR];
    R[SP]+=12;
  }
  stop(base+0x37cf58);
  assert.equal(R[SP],stack-48);
});

test('Only an available Picture Mode on a fresh Fn request bypasses the panel',()=>{
  const service=base+0x67be07, direct=base+0x9da6ed;
  const exits=[direct,base+0x9da601,base+0x9da5eb];
  function check(layout,expected,{index=99,event=up,param=tag,request=0,allowed=1}={}) {
    enter(0x9da5e5);
    R[D0+2]=request;
    st32(R[SP]+20,layout);
    st16(item,2000);
    if (index<100) {
      st32(history+12*index,event);
      st32(history+12*index+8,param);
    }
    st16(0x60726cc8,index);
    stop(service,...exits);
    if (R[PC]===service) {
      // Supply a one-method availability object, then check the query.
      R[A0]=stack+32;
      st32(stack+32,stack+36);
      st32(stack+36,stack+40);
      R[SP]+=4;
      R[PC]=R[MDR];
      stop(stack+40);
      assert.equal(R[D0],111);
      R[D0]=allowed;
      R[PC]=R[MDR];
      stop(...exits);
    }
    assert.equal(R[SP],stack-48);
    assert.equal(R[PC],expected ? direct : base+(layout===5 ? 0x9da601 : 0x9da5eb));
    assert.equal(ld16(item),expected ? 111 : 2000);
    if (expected) assert.deepEqual([R[A0+3],R[D0+3]],[4,7]);
    else assert.equal(R[D0],layout);
  }
  // The two-byte index follows the last record; reading it as a record
  // would also touch the adjacent halfword.
  setWatchpoints([{id:1,lo:0x60726cca,hi:0x60726cd4,kind:1}],
    {log:()=>assert.fail('input history overrun')});
  for (const layout of [2,5]) {
    check(layout,true);
    check(layout,true,{index:0,event:down});
    for (const control of [{param:0},{event:0x0201000b},{event:0x02010104},{request:2},{allowed:0},{index:100}])
      check(layout,false,control);
  }
  for (const layout of [0,1,3,6,7]) check(layout,false);
});
