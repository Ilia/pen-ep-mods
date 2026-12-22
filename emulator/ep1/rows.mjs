// #50 overlay rows: run the candidate's own menu code on the two new rows, next to a stock OFF / ON row (BULB FOCUSING).
// Real: value-record hash builder, value and index lookups, selection, next / previous, info getter and setter, the hooks, and the OSD
// text routine for the labels. Modelled: the saved array itself (prm get / set), the "allowed" test (yes) and the redraw request.
import assert from 'node:assert/strict';

const base = 0x6f191420, sp = 0x60380000, call = 0x60300000, value = 0x60300100;
const store = 0x85d4, model = 267;
export const rows = [{item:7041, slot:4929}, {item:7042, slot:4930}];
// entry, saved registers and frame of the stock functions (from their ret)
const fn = {
  link:[0x6f39bb98,0xb0,12], find:[0x6f39c268,0,0], kind:[0x6f39c041,0,4], shown:[0x6f394668,0xf0,20], select:[0x6f3946e0,0xe0,16],
  next:[0x6f39bc2a,0xa0,24], previous:[0x6f39bbef,0xa0,24], get:[0x6f34ca1e,0xc0,12], set:[0x6f34ca65,0xe0,16],
};

function menu({mem, cpu, it}, main) {
  mem.initMemory(24 << 20);
  it.resetInterp();
  // The camera has one RAM behind the cached 0x6f and the uncached 0xaf name; so has this map.
  for (const [addr,size,off] of [[0x60000000,0x400000,0], [0x6f190000,0x540000,0x400000], [0xaf190000,0x540000,0x400000]]) {
    mem.addRegion({base:addr, size, kind:mem.K_RAM, off:mem.DRAM_OFF+off, name:'rows'});
  }
  mem.dbgWrite(base, main);
  const {R,D0,A0,PC,SP} = cpu, saved = new Map(), log = [];
  const services = new Map([
    [0x6f1c0401, ['dfc00c', () => {
      const k = `${(R[D0] & 0xffff).toString(16)}:${R[1] & 0xffff}`;
      log.push(['get',k,R[A0]]); return saved.get(k) ?? 0;
    }]],
    [0x6f1c044e, ['dfe010', () => {
      const k = `${(R[D0] & 0xffff).toString(16)}:${R[1] & 0xffff}`;
      log.push(['set',k,R[A0],R[A0+1]>>>0]); saved.set(k,R[A0+1]>>>0); return 0;
    }]],
    [0x6f1bc9b0, ['de0000', () => R[D0]+1]], [0x6f1bc9b4, ['de0000', () => R[D0]+2]],    // stands for ISO's own conversion (id 9)
    [0x6f396d4d, ['dfe010', () => 0]],
    [0x6f3a01bf, ['df0004', () => { log.push(['redraw',R[D0]]); return 0; }]],
  ]);
  for (const [pc,[ret]] of services) mem.dbgWrite(pc, Buffer.from(ret,'hex'));
  it.setBreakpoints([call+7]);
  const run = (name, d0=0, d1=0, a0=0) => {
    const [entry,mask,frame] = fn[name], code = Buffer.from([0xdd,0,0,0,0,mask,frame]);
    code.writeInt32LE(entry-call,1);
    mem.dbgWrite(call,code);
    cpu.resetCpu(100_000);
    it.resetInterp();
    it.setBreakpoints([call+7]);
    it.setProbes([...services.keys()], pc => { R[D0] = services.get(pc)[1](); });
    Object.assign(R,{[PC]:call,[SP]:sp,[D0]:d0,1:d1,2:22,3:33,[A0]:a0,[A0+2]:66,[A0+3]:77});
    assert.equal(it.run(cpu.S.limit), it.RUN_BP, `${name}(${d0}) stopped at 0x${(R[PC]>>>0).toString(16)}: ${cpu.S.fault}`);
    const kept = [[0x80,2,22],[0x40,3,33],[0x20,A0+2,66],[0x10,A0+3,77]].filter(([bit]) => mask & bit);
    assert.deepEqual([R[SP],...kept.map(([,r]) => R[r])], [sp,...kept.map(([,,v]) => v)], `${name}: registers`);
    return {d0:R[D0]>>>0, a0:R[A0]>>>0};
  };
  const step = (dir, item, from) => { mem.st32(value,from); return run(dir,item,0,value).d0; };
  return {run, step, mem, saved, log};
}

export function replayRows(core, stock, blocks) {
  // The reference is the same image with stock's bytes back at the three hooks.
  const plain = Buffer.from(blocks[0]);
  for (const [at,n] of [[0x6f34ca1e,5], [0x6f34ca65,5], [0x6f39bbe6,6]]) {
    assert.ok(!stock.subarray(at-base,at-base+n).equals(plain.subarray(at-base,at-base+n)), `no hook at 0x${at.toString(16)}`);
    stock.copy(plain,at-base,at-base,at-base+n);
  }
  let m = menu(core, plain);
  const count = 275, table = 0x6f4a40a8, ids = Array.from({length:count}, (_,i) => m.mem.ld16(table+20*i));
  const probe = [...Array(1100).keys(), ...Array.from({length:60},(_,i)=>5970+i), ...Array.from({length:300},(_,i)=>6900+i), 0xfff8, 0xffff,
    0x10000+7041, 0x70000+7042, 0x10000+264];                                   // callers may leave the upper half of d0 dirty
  const cell = 0x6023de5c, after = 0x60242cb4+8*count;                          // id 6000 lives in RAM; the first word behind stock's nodes
  const answers = m => probe.map(id => { m.mem.st16(cell,0x1234); m.log.length = 0; const {d0} = m.run('get',id,0x99,0x55); return [id,d0,...m.log.splice(0)]; });
  const sets = m => probe.map(id => { m.mem.st16(cell,0); m.log.length = 0; m.run('set',id,5,0x55); return [id,m.mem.ld16(cell),...m.log.splice(0)]; });
  // The camera builds the lookup early at start-up, before the raised end of section A (#89 M0) is surely loaded: the run above stock's
  // end reads as cleared RAM while the builder runs. Whatever the lookup needs must already be in stock's loaded sections.
  const tail = [0x6f4be850, 0x6f4d0000];
  const link = m => {
    const kept = Buffer.from(m.mem.dbgRead(tail[0], tail[1]-tail[0]));
    m.mem.dbgWrite(tail[0], new Uint8Array(tail[1]-tail[0]));
    m.mem.st32(after,0x5a5a5a5a); m.run('link'); assert.equal(m.mem.ld32(after),0x5a5a5a5a,'write behind the nodes');
    m.mem.dbgWrite(tail[0], kept);
  };
  link(m);
  const found = ids.map(id => m.run('find',id).a0), before = answers(m), written = sets(m);

  assert.deepEqual([before.find(r => r[0] === 6000), written.find(r => r[0] === 6000)], [[6000,0x1234],[6000,5]]);

  m = menu(core, blocks[0]);
  link(m);
  ids.forEach((id,i) => assert.equal(m.run('find',id).a0, found[i], `record of ${id}`));
  const own = r => (r[0] & 0xffff) - 7040, mine = r => own(r) >= 0 && own(r) < 8;
  answers(m).forEach((r,i) => mine(r) ? assert.deepEqual(r,[r[0],0,['get',`85d4:${4928+own(r)}`,0]]) : assert.deepEqual(r,before[i]));
  sets(m).forEach((r,i) => mine(r) ? assert.deepEqual(r,[r[0],0,['set',`85d4:${4928+own(r)}`,0,5]]) : assert.deepEqual(r,written[i]));
  m.saved.clear();

  // the same steps on the stock row and on ours give the same answers
  const session = item => {
    const out = [m.run('kind',item).d0, m.run('shown',item).d0];
    for (const dir of ['next','previous']) for (const from of [0,1]) out.push(m.step(dir,item,from));
    for (const index of [1,1,0,1]) {
      m.log.length = 0; m.run('select',item,index);
      out.push(m.run('shown',item).d0, m.log.filter(e => e[0] === 'redraw').length);
    }
    return out;
  };
  const reference = session(model);
  assert.deepEqual(reference.slice(0,2), [2,0]);
  for (const {item,slot} of rows) {
    const keys = new Set(m.saved.keys());
    assert.deepEqual(session(item), reference, `row ${item}`);
    assert.deepEqual([...m.saved.keys()].filter(k => !keys.has(k)), [`85d4:${slot}`]);
    assert.equal(m.saved.get(`85d4:${slot}`), 1);
    for (const junk of [2,0xffffffff,0x101]) { m.saved.set(`85d4:${slot}`,junk); assert.equal(m.run('get',item).d0,0,'junk reads OFF'); }
    m.saved.set(`85d4:${slot}`,0);
  }
  assert.equal(m.run('kind',7043).d0, 0);
  return {reference, probed:probe.length, records:count+rows.length};
}
