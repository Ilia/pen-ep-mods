// Candidate-byte replay of the E068 INFO/key diagnostic probe.
// The GNU simulator checks every glyph; this checks the shipped hook and state.
import assert from 'node:assert/strict';

const base=0x6f191420, sp=0x60380000, after=0x60300000;
const key=0x6f1c201f, zero=0x6f1c2024, next=0x6f1c2027;
const data=0xaf339e00, plane=0xaee20000, shown=0x6025b909;
const words=[0x1234,8,1,2,3];

function setup({mem,cpu,it},main) {
  mem.initMemory(16<<20);
  it.resetInterp();
  for(const [addr,size,off] of [
    [0x60000000,0x400000,0],[0x6f190000,0x540000,0x400000],
    [0xaee20000,0x20000,0xa00000],[0xaf1b0000,0x10000,0xb00000],
    [0xaf330000,0x10000,0xc00000],[0xaf360000,0x20000,0xd00000],
  ])mem.addRegion({base:addr,size,kind:mem.K_RAM,off:mem.DRAM_OFF+off,name:'clean'});
  mem.dbgWrite(base,main);
  mem.dbgWrite(data,main.subarray(0x6f339e00-base,0x6f339e00-base+0x200));
  mem.st8(plane+76800,123);
  const state={gate:0,lcd:0,peaking:0,bias:0,infos:{154:2,40:1,4:1280,11:0},clears:0,shows:0,infoCalls:0};
  const services=new Map([
    [0x6f52f2c5,['dff044',()=>{state.clears++;mem.dbgWrite(plane,new Uint8Array(76800));return 0;}]],
    [0x6f520f17,['dfe010',()=>{state.shows++;mem.st8(shown,cpu.R[cpu.D0]);return 0;}]],
    [0x6f5220cb,['df8008',()=>state.gate]],
    [0x6f5342ad,['de0000',()=>state.lcd]],
    [0x6f1c0401,['dfc00c',()=>{assert.equal(cpu.R[cpu.D0],0x9a21);return state.peaking;}]],
    [0x6f34ca1e,['dfc00c',()=>{
      const id=cpu.R[cpu.D0];assert.ok([154,40,4,11].includes(id));state.infoCalls++;
      return state.infos[id]+state.bias;
    }]],
  ]);
  for(const [pc,[ret]] of services)mem.dbgWrite(pc,Buffer.from(ret,'hex'));
  it.setBreakpoints([after,zero,next]);
  const tick=0x6f334207+main.readInt32LE(0x6f334207-base+1);
  assert.equal(main[0x6f334207-base],0xdd);
  assert.ok(tick>0x6f334207&&tick<0x6f339e00);

  function reset(pc,event=0) {
    cpu.resetCpu(500000);
    it.setProbes([...services.keys()],pc=>{cpu.R[cpu.D0]=services.get(pc)[1]();});
    cpu.R[cpu.PC]=pc;cpu.R[cpu.SP]=sp;cpu.R[cpu.D0]=event;
    cpu.R[cpu.D0+2]=0x11111111;cpu.R[cpu.D0+3]=0x22222222;
    cpu.R[cpu.A0+2]=0x33333333;cpu.R[cpu.A0+3]=0x44444444;
    mem.st32(sp,after);
  }
  return {state,tick,
    key(event) {
      reset(key,event);
      assert.equal(it.run(cpu.S.limit),it.RUN_BP);
      assert.equal(cpu.R[cpu.PC],event===0?zero:next);
      assert.equal(cpu.R[cpu.D0]>>>0,event>>>0);
      assert.equal(cpu.R[cpu.D0+2]>>>0,event>>>0);
      assert.equal(mem.ld32(data+4)>>>0,event>>>0);
      assert.equal(cpu.R[cpu.SP],sp);assert.equal(mem.ld32(sp),after);
      assert.deepEqual([cpu.R[cpu.D0+3],cpu.R[cpu.A0+2],cpu.R[cpu.A0+3]],[0x22222222,0x33333333,0x44444444]);
    },
    pass() {
      reset(tick);
      const result=it.run(cpu.S.limit);
      assert.equal(result,it.RUN_BP,`tick ${cpu.S.fault} at ${cpu.R[cpu.PC].toString(16)}`);
      assert.equal(cpu.R[cpu.PC],after);assert.equal(cpu.R[cpu.SP],sp);
      assert.deepEqual([cpu.R[cpu.D0+2],cpu.R[cpu.D0+3],cpu.R[cpu.A0+2],cpu.R[cpu.A0+3]],
        [0x11111111,0x22222222,0x33333333,0x44444444]);
      assert.equal(mem.ld8(plane+76800),123);
      return cpu.R[cpu.D0];
    },
  };
}

export function replayClean(core,main) {
  const run=setup(core,main), {state}=run;
  assert.deepEqual([...core.mem.dbgRead(data,28)],[0,0xa5,0,0,...new Array(24).fill(0)]);
  for(const [i,a] of [0x602435f2,0x60240464,0x60243e4c,0x60243e48,0x60243e4a].entries())
    core.mem.st16(a,words[i]);
  core.mem.st32(0x6025d328,60);core.mem.st8(0x601f79ad,1);core.mem.st8(0x60266769,1);
  for(const event of [0,0x0200000d,0xdeadbeef])run.key(event);
  assert.equal(state.clears,0);assert.equal(state.shows,0);

  assert.equal(run.pass(),1);
  assert.deepEqual([state.clears,state.shows,state.infoCalls],[1,1,4]);
  const expected=[0xbeef,...words,2,1,1280,0];
  assert.deepEqual([...core.mem.dbgRead(data+8,20)].filter((_,i)=>!(i&1)).map((v,i)=>v+256*core.mem.ld8(data+9+2*i)),expected);
  const pixels=core.mem.dbgRead(plane,76800);
  for(let row=0;row<10;row++) {
    assert.ok(pixels.subarray((40+8*row)*320+8,(40+8*row)*320+38).some(v=>v===1),`empty row ${row}`);
    assert.ok(pixels.subarray((47+8*row)*320+8,(47+8*row)*320+38).every(v=>v===0));
  }
  assert.equal(run.pass(),1);assert.deepEqual([state.clears,state.shows,state.infoCalls],[1,1,8]);
  core.mem.st16(0x602435f2,0x4321);
  assert.equal(run.pass(),1);assert.equal(state.clears,2);
  run.key(0x02010013);
  assert.equal(run.pass(),1);assert.equal(state.clears,3);assert.equal(core.mem.ld16(data+8),0x13);
  state.bias=0x10000;
  assert.equal(run.pass(),1);assert.equal(state.clears,3);
  state.bias=7;
  assert.equal(run.pass(),1);assert.equal(state.clears,4);assert.equal(core.mem.ld16(data+8+12),9);
  state.gate=1;assert.equal(run.pass(),0);
  state.gate=0;assert.equal(run.pass(),1);assert.equal(state.clears,5);
  return {keys:3,rows:10,redraws:state.clears,infoCalls:state.infoCalls};
}
