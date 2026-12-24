// #42: what draws the stock battery icon, run on the image's own code against a model of stock written from the disassembly.
// 1. GUI op 8/1 (elements 5-9, one per display layout) through the GUI's own op dispatcher 0x6F39E642 and op table: handler
//    0x6F3634D3 draws image 1390 / 1391 for every level, 255 included. 2. The icon-bits routine 0x6F37FE90 (second plane).
// Modelled: image size, background save, the image drawing call (recorded), the HDMI scale test (no) and the settings getter.
import assert from 'node:assert/strict';

const base = 0x6f191420, callAt = 0x60300000, recA = 0x60301000, recB = 0x60301100, SP0 = 0x60380000;
const dispatch = 0x6f39e642, pageCell = 0x602435fc, page = 0x1201, iconBits = 0x6f37fe90, elements = 0x6f3eca80;
const level = 0x601f349e, cls = 0x601f34a0, poweredOn = 0x6023f378, fresh = 0x6023f379, pending = 0x6023f37a;
const sentinels = [0x11111111, 0x22222222, 0x33333333, 0x44444444];                    // d2 d3 a2 a3
export const sites = {element:[0x6f461f9c, 'd334366f'], bits:[0x6f37fea4, 'cdc5e4c00c']};   // the hooks and stock's bytes there

// The second battery level 0x6F37E369: 255 off battery power; a full pack in mode 1 only while the power-on display flag is set
export const stockLevel = (c, l, mode, on) => !(c & 512) ? 255 : l === 100 ? (mode === 1 && !on ? 255 : 100) : [75,50,1].includes(l) ? l : 255;
// Op 8/1: [image, its four colours]. Any other level still draws the first image, in the default colours: 255 hides nothing.
export const stockPicture = (l, rec) => l === 100 ? [rec.image, rec.colours] : l === 75 ? [rec.image75, rec.colours75] : [rec.image, [255,255,255,255]];
// The icon bits (+85) or-ed into the two display records
export const stockBits = l => l === 100 ? [0x83,0] : l === 75 ? [0x81,0] : l === 50 ? [0,0x81] : [0,0];
export const hidden = (hooked, row, l) => hooked && row === 1 && l !== 1;

function machine({mem, cpu, it}, main) {
  mem.initMemory(24 << 20);
  it.resetInterp();
  for (const [addr,size,off] of [[0x60000000,0x400000,0], [0x6f190000,0x540000,0x400000], [0xaf190000,0x540000,0x400000]])
    mem.addRegion({base:addr, size, kind:mem.K_RAM, off:mem.DRAM_OFF+off, name:'batticon'});
  mem.dbgWrite(base, main);
  const {R,D0,A0,PC,SP} = cpu, saved = [2, 3, A0+2, A0+3];
  let row = 0, log;
  const services = new Map([
    [0x6f1c0401, ['dfc00c', () => { assert.deepEqual([R[D0] & 0xffff, R[1] & 0xffff], [0x85d4, 4928], 'only the BATTERY % row is read'); return row; }]],
    [0x6f3626e5, ['df3010', () => { mem.st16(R[A0],22); mem.st16(R[A0+1],13); return 0; }]],
    [0x6f39ed4a, ['dff028', () => { log.saves++; return 0; }]],
    [0x6f37e7c9, ['dff018', () => {
      log.draws.push({page:R[D0], image:R[1], x:mem.ld16(R[A0]), y:mem.ld16(R[A0]+2), colours:[0,1,2,3].map(i => mem.ld8(R[A0+1]+i))});
      return 0;
    }]],
    [0x6f39fe06, ['df8008', () => 0]],
    [0x6f35240e, ['df0004', () => { mem.st16(R[A0],0); mem.st16(R[A0+1],0); return 0; }]],
  ]);
  for (const [pc,[ret]] of services) mem.dbgWrite(pc, Buffer.from(ret,'hex'));
  mem.st32(pageCell, page);
  // `call entry,[regs],frame` from RAM, as the GUI calls it; the registers a C caller keeps must survive
  return {mem, call(entry, regs, frame, a0, a1 = 0) {
    const code = Buffer.from([0xdd,0,0,0,0,regs,frame]);
    code.writeInt32LE(entry - callAt, 1);
    mem.dbgWrite(callAt, code);
    cpu.resetCpu(20_000);
    it.setProbes([...services.keys()], pc => { R[D0] = services.get(pc)[1](); });
    it.setBreakpoints([callAt+7]);
    log = {saves:0, draws:[]};
    R[PC] = callAt; R[SP] = SP0; R[A0] = a0; R[A0+1] = a1;
    saved.forEach((r,i) => { R[r] = sentinels[i]; });
    assert.equal(it.run(cpu.S.limit), it.RUN_BP, `stopped at ${(R[PC]>>>0).toString(16)}: ${JSON.stringify(cpu.S.fault)}`);
    assert.deepEqual([R[SP], ...saved.map(r => R[r])], [SP0, ...sentinels], 'stack and saved registers');
    return {...log, result:R[D0]};
  }, set(state) {
    row = state.row;
    mem.st16(level,state.l); mem.st16(cls,state.c); mem.st8(poweredOn,state.on); mem.st8(fresh,state.fresh); mem.st8(pending,1);
  }};
}

export function* states() {
  for (const row of [0,1,2]) for (const l of [100,75,50,1,0]) for (const c of [512,256,0x300,0]) for (const on of [0,1]) for (const f of [0,1])
    yield {row, l, c, on, fresh:f};
}

export function replayIcon(core, main, hooked) {
  const m = machine(core, main), {mem} = m, seen = {hidden:0, element:0, bits:0};
  const table = mem.ld32(elements);
  const records = [5,6,7,8,9].map(id => {
    const at = mem.ld32(table + 4*id) >>> 0, other = mem.ld32(at+20) >>> 0, bytes = a => [0,1,2,3].map(i => mem.ld8(a+i));
    assert.deepEqual([mem.ld16(at), mem.ld16(at+2)], [8,1], `element ${id} is op 8/1`);
    return {id, at, x:mem.ld16(at+4), y:mem.ld16(at+6), mode:mem.ld16(at+8), image:mem.ld16(at+10), image75:mem.ld16(at+12), colours:bytes(at+16), colours75:bytes(other)};
  });
  for (const s of states()) {
    const hide = hidden(hooked, s.row, s.l), what = `${hooked ? 'build' : 'stock'} ${JSON.stringify(s)}`;
    for (const rec of records) {
      m.set(s);
      const got = m.call(dispatch, 0, 4, rec.at);
      const [image, colours] = stockPicture(stockLevel(s.c, s.l, rec.mode, s.on), rec);
      assert.deepEqual(got, hide ? {saves:0, draws:[], result:0} : {saves:1, draws:[{page, image, x:rec.x, y:rec.y, colours}], result:0}, `element ${rec.id}: ${what}`);
      assert.deepEqual([mem.ld8(fresh), mem.ld8(pending)], [0,1], `element ${rec.id}, flags after: ${what}`);
      seen[hide ? 'hidden' : 'element']++;
    }
    m.set(s); mem.dbgWrite(recA, new Uint8Array(0x200)); mem.st8(recA+85,0x08); mem.st8(recB+85,0x10);
    m.call(iconBits, 0, 0, recA, recB);
    const bits = s.fresh || hide ? [0,0] : stockBits(stockLevel(s.c, s.l, 0, s.on));
    assert.deepEqual([mem.ld8(recA+85), mem.ld8(recB+85)], [bits[0] | 0x08, bits[1] | 0x10], `icon bits: ${what}`);
    assert.deepEqual([mem.ld8(fresh), mem.ld8(pending)], [s.fresh, s.fresh], `icon bits, flags after: ${what}`);
    seen.bits++;
  }
  return seen;
}

// The candidate with one hook put back to stock: the check must notice each one alone
export function unhook(main, site) {
  const [at, stock] = sites[site], out = Buffer.from(main), bytes = Buffer.from(stock,'hex');
  assert.ok(!out.subarray(at-base, at-base+bytes.length).equals(bytes), `no ${site} hook in this image`);
  bytes.copy(out, at-base);
  return out;
}

export function checkIcon(core, stock, main) {
  const control = replayIcon(core, stock, false), candidate = replayIcon(core, main, true);
  const rejected = Object.keys(sites).filter(site => { assert.throws(() => replayIcon(core, unhook(main,site), true), assert.AssertionError, site); return true; });
  return {control, candidate, rejected};
}
