// Run the verified E068 release hook, picker key function and stock
// stepper. Model the user settings, UI eligibility and setter boundary.
import assert from 'node:assert/strict';

const base = 0x6f191420, ctx = 0x60244248, sp = 0x60380000;
const release = 0x6f3b7a67, tail = 0x6f3b7a9c, stock = 0x6f3b7a6c;
const call = 0x60300000, flag = 0xaf1b4aa0;
const order = [1,3,2,4,5,6,8,9];

function setup({mem, cpu, it}, main) {
  mem.initMemory(12 << 20);
  it.resetInterp();
  for (const [addr,size,off] of [
    [0x60000000,0x400000,0], [0x6f190000,0x540000,0x400000],
    [0xaf1b0000,0x10000,0xa00000],
  ]) mem.addRegion({base:addr,size,kind:mem.K_RAM,off:mem.DRAM_OFF+off,name:'fnar'});
  mem.dbgWrite(base,main);
  mem.dbgWrite(call,Buffer.from('f0f1','hex')); // calls (a1), as in op-52
  // Populate the native value-record lookup bucket for setting 396.
  mem.st32(0x60242ab4 + 4*(396 & 127),call+32);
  mem.st32(call+32,0x6f4a5408);
  mem.st32(call+36,0);
  it.setBreakpoints([tail,stock,call+2]);
  const {R,D0,A0,PC,SP} = cpu;
  let state;
  const services = new Map([
    [0x6f34ca1e,['dfc00c', () => {
      assert.ok([71,396].includes(R[D0]));
      return R[D0] === 71 ? state.fn : state.current;
    }]],
    [0x6f394668,['dff014', () => {
      assert.ok([65,168].includes(R[D0]));
      return Number(R[D0] === state.busy);
    }]],
    [0x6f35d71f,['dff018', () => {
      assert.deepEqual([R[D0],R[1],R[A0],R[A0+1]],[state.fn & 0xffff,1,1,1]);
      return state.grey ? 1 : 0;
    }]],
    [0x6f3ba35a,['df0004', () => {
      R[A0] = state.otherTable ? 0 : 0x6f4b1988;
      return 0;
    }]],
    [0x6f396d4d,['dfe010', () => {
      assert.equal(R[D0],396);
      if (R[1] === 2) return state.block ? 1 : 0;
      assert.equal(R[1],0);
      return R[A0] === state.skip ? 256 : 0;
    }]],
    [0x6f39524f,['dff014', () => {
      state.writes.push([R[D0],R[1]]);
      return 0;
    }]],
    [0x6f32e35d,['df8008', () => {
      state.posts.push(R[D0]);
      return 0;
    }]],
  ]);
  for (const [pc,[ret]] of services) mem.dbgWrite(pc,Buffer.from(ret,'hex'));
  return (opts, key=false) => {
    state = {fn:396,current:1,posts:[],writes:[],...opts};
    cpu.resetCpu(50000);
    // Reset the interpreter's (PC, instruction count) probe de-duplication
    // too: every key lookup reaches the same getter at the same count.
    it.setProbes([...services.keys()], pc => { R[D0] = services.get(pc)[1](); });
    R[PC] = key ? call : release;
    R[SP] = sp;
    R[D0] = opts.code ?? 0;
    R[A0+1] = mem.ld32(0x6f460fcc);
    R[2] = 22; R[3] = 33; R[6] = 66; R[7] = 77;
    mem.st8(flag,255);
    mem.st32(sp+12,opts.ctx ?? ctx);
    mem.st16(ctx+6,opts.level ?? 1);
    mem.st32(ctx+8,opts.top ?? 0x6f4b18a0);
    mem.st32(0x6018dd3c,opts.depth ?? 0);
    assert.equal(it.run(cpu.S.limit),it.RUN_BP,`Fn stopped at ${R[PC].toString(16)}`);
    assert.equal(R[PC],key ? call+2 : opts.code ? stock : tail);
    assert.deepEqual([R[SP],R[2],R[3],R[6],R[7]],[sp,key ? 22 : opts.code ?? 0,33,66,77]);
    return {writes:state.writes, posts:state.posts, flag:mem.ld8(flag), result:R[D0]};
  };
}

function checkPicker(mem, list) {
  const words = (at,n) => Array.from({length:n},(_,i)=>mem.ld16(at+2*i));
  assert.equal(mem.ld16(0x6f4a480c),24);
  assert.deepEqual(words(mem.ld32(0x6f4a4804),12),list);
  assert.deepEqual([...mem.dbgRead(0x6f33b000,8)],order);
  for (const [field,n,id,gui,x] of [[0x6f429ad0,12,600,1389,58],[0x6f429ae8,17,601,452,178]]) {
    assert.equal(mem.ld16(field),n);
    const pair = mem.ld32(field+8) + 4*(n-1);
    assert.deepEqual(words(pair,2),[396,id]);
    const element = mem.ld32(0x6f45aa0c+4*id);
    assert.deepEqual(words(element,4),[3,gui,x,71]);
    assert.equal(mem.ld16(element+24),0);
  }
  const row = mem.ld32(0x6f45aa0c+4*712);
  assert.deepEqual(words(row,8),[8,45,220,16,1389,0xff00,71,1]);
}

export function replayFnAspect(core, main, selfTest = true) {
  const run = setup(core,main);
  const list = [362,162,121,2123,129,33,2097,178,418,174,396,2000];
  checkPicker(core.mem,list);
  for (const fn of list) {
    assert.equal(run({fn},true).result,fn === 174 ? 35 : fn === 396 ? 150 : 65535);
  }
  const picture = run({fn:174});
  assert.deepEqual(picture.posts,[0x02000004]);
  assert.equal(picture.flag,0x5a);
  assert.deepEqual(picture.writes,[]);
  // The original exthu is part of the ABI: ignore upper getter bits.
  assert.equal(run({fn:0x55550000|396},true).result,150);
  assert.equal(run({fn:0x55550000|174}).flag,0x5a);
  checkStep(run({fn:0x55550000|396,current:1}),[[396,3]],{highBits:true});
  const blocked = [{fn:0},{fn:362},{fn:2000},{code:1},{depth:1},{ctx:0},{top:0},
    {level:0},{level:41},{busy:65},{busy:168},{grey:true},{fn:174,grey:true},
    {otherTable:true},{block:true}];
  assert.equal(blocked.length,15);
  for (const opts of blocked) checkStep(run(opts),[],opts);
  for (const [i,current] of order.entries()) {
    checkStep(run({current}),[[396,order[(i+1)%order.length]]],{current});
  }
  checkStep(run({current:5,skip:6}),[[396,8]],{skip:6});
  if (selfTest) {
    // A green run on valid bytes is not enough: prove the table and native
    // kind checks notice if a builder regression supplies the old data.
    for (const [at,bytes] of [
      [0x6f4a480c,'1600'],
      [0x6f45b36c,'38ea3f6f'],
      [0x6f4a5419,'06'],
    ]) {
      const bad = Buffer.from(main);
      Buffer.from(bytes,'hex').copy(bad,at-base);
      assert.throws(() => replayFnAspect(core,bad,false));
    }
  }
  return {order,blocked:blocked.length,keys:list.length,rejected:selfTest ? 3 : 0};
}

function checkStep({writes, posts, flag}, expected, opts) {
  assert.deepEqual(writes,expected,JSON.stringify(opts));
  assert.deepEqual(posts,[]);
  assert.equal(flag,255);
}
