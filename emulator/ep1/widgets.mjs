// #17 film name and #41 focus meter: run the candidate's whole live-view hook (compositor, real sa_body, stamp) on
// synthetic frames, with the candidate's own English text table. Only the stock services are modelled.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const base = 0x6f191420, hook = 0x6f52fb4e, back = 0x6f52fb57, sp = 0x60380000;
const plane = 0xaee20000, frame = 0xae637000, shown = 0x6025b909, stride = 3840;
const label = {x:8, y:170, w:180, h:14}, meter = {x:100, y:192, w:120, h:14};
const names = {69:'PRO-MIST', 70:'LEICA M', 71:'ORANGE & TEAL', 72:'EVERYTHING', 73:'CINE 800', 74:'TRI-X 400'};

function font() {
  const src = readFileSync(new URL('../../sdk/rt/font5x7.h', import.meta.url), 'utf8');
  const chars = src.match(/#define FONT_CHARS "(.*)"/)[1];
  const rows = [...src.matchAll(/\{((?:0x[0-9A-F]{2},?){7})\}/g)].map(m => m[1]);
  assert.equal(rows.length, chars.length);
  return new Map(rows.map((r,i) => [r.split(',').map(Number).join(), chars[i]]));
}

function read(marks, glyphs) {
  let text = '';
  for (let x=label.x; x+10<=label.x+label.w; x+=12) {
    const rows = Array.from({length:7}, (_,r) => {
      let v = 0;
      for (let c=0; c<5; c++) {
        const block = [0,1,320,321].map(o => marks[(label.y+2*r)*320 + x+2*c + o]);
        assert.ok(block.every(p => p === block[0]) && block[0] <= 1, 'label pixel');
        v = v<<1 | block[0];
      }
      return v;
    });
    assert.ok(glyphs.has(rows.join()), 'unknown glyph');
    text += glyphs.get(rows.join());
  }
  return text.trimEnd();
}

function bar(marks) {
  const row = marks.subarray((meter.y+7)*320 + meter.x+22, (meter.y+7)*320 + meter.x+118);
  const end = row.findIndex(p => p !== 1), n = end < 0 ? 96 : end;
  assert.ok(row.subarray(n).every(p => p === 0), 'bar');
  return n;
}

// `rows`: the build has the saved menu rows (#50): entries 4929 (meter) and 4930 (film) of tag 0x85d4 switch the widgets.
export function replayWidgets({mem, cpu, it}, blocks, rows = false) {
  mem.initMemory(24 << 20);
  it.resetInterp();
  for (const [addr,size,off] of [
    [0x60000000,0x400000,0], [0x6f190000,0x540000,0x400000], [0xae630000,0x100000,0xa00000], [0xaee20000,0x20000,0xb00000],
    [0xaf1b0000,0x10000,0xc00000], [0xaf330000,0x10000,0xd00000], [0xafe50000,0x60000,0xe00000],
  ]) mem.addRegion({base:addr, size, kind:mem.K_RAM, off:mem.DRAM_OFF+off, name:'widgets'});
  mem.dbgWrite(base, blocks[0]);
  mem.dbgWrite(0xaf339e00, blocks[0].subarray(0x6f339e00-base, 0x6f33a000-base));
  mem.dbgWrite(0xafe5f120, blocks[1].subarray(0x1ef800, 0x1ef800+0x32000));   // the English pack as loaded
  const {R,D0,PC,SP} = cpu, settings = new Map(), count = {clear:0, show:0};
  const services = new Map([
    [0x6f1b300c, ['dff014', () => 0]],                                         // SD loader body
    [0x6f1c0401, ['dfc00c', () => {
      const key = rows && R[D0] === 0x85d4 ? `row${R[1]}` : R[D0];
      assert.ok(settings.has(key), `setting ${key}`); return settings.get(key);
    }]],
    [0x6f52f2c5, ['dff044', () => { count.clear++; mem.dbgWrite(plane, new Uint8Array(76800)); return 0; }]],
    [0x6f520f17, ['dfe010', () => { count.show++; mem.st8(shown, R[D0]); return 0; }]],
    [0x6f5220cb, ['df8008', () => 0]], [0x6f5342ad, ['de0000', () => 0]],
  ]);
  for (const [pc,[ret]] of services) mem.dbgWrite(pc, Buffer.from(ret,'hex'));
  it.setBreakpoints([back]);
  mem.st32(0x6025d328,60); mem.st8(0x60266769,1); mem.st8(0x601f79ad,1);
  mem.st32(0x6025d664,1);
  mem.dbgWrite(plane+76800, Buffer.alloc(64,123));
  for (const a of [0x81f1,0x30c1]) settings.set(a,0);

  const picture = contrast => {
    const data = Buffer.alloc(stride*240, 90);
    if (contrast) for (let i=0; i<data.length; i+=12) data[i] = 90+contrast;
    mem.dbgWrite(frame, data);
  };
  let most = 0;
  const pass = (n=1) => {
    for (let i=0; i<n; i++) {
      cpu.resetCpu(4_000_000);
      it.setProbes([...services.keys()], pc => { R[D0] = services.get(pc)[1](); });
      R[PC] = hook; R[SP] = sp; R[2]=22; R[3]=33; R[7]=77;
      assert.equal(it.run(cpu.S.limit), it.RUN_BP, `live-view hook: ${cpu.S.fault}`);
      assert.deepEqual([R[SP],R[2],R[3],R[7],R[D0]], [sp,22,33,77,0x0ad7d861]);
      most = Math.max(most, cpu.S.insns);
    }
    assert.ok(mem.dbgRead(plane+76800,64).every(v => v === 123), 'write past the plane');
    return mem.dbgRead(plane,76800);
  };
  const state = (mf,peaking,mode,look=1) => {
    mem.st8(0x601f79a5,mf);
    settings.set(0x9a21,peaking); settings.set(0xc011,mode); settings.set(0x9481,look);
  };
  const cost = {}, glyphs = font();
  const measure = (key,fn) => { most = 0; const r = fn(); cost[key] = most; return r; };

  const rowsTo = (meter,film) => { settings.set('row4929',meter); settings.set('row4930',film); };
  if (rows) {
    picture(40); state(1,0,71);
    const inside = (marks,r) => marks.some((v,i) => v && i%320 >= r.x && i%320 < r.x+r.w && i >= r.y*320 && i < (r.y+r.h)*320);
    for (const [m,f] of [[0,0],[1,0],[0,1],[1,1],[0,1],[1,0],[0,0]]) {
      rowsTo(m,f);
      const marks = pass(4);
      assert.equal(mem.ld8(shown) === 2, Boolean(m || f), `rows ${m} ${f}`);
      if (m || f) assert.deepEqual([inside(marks,meter),inside(marks,label)], [Boolean(m),Boolean(f)], `rows ${m} ${f}`);
    }
    rowsTo(1,1); state(0,0,3); pass(2);
    count.clear = count.show = 0;
    mem.dbgWrite(plane,new Uint8Array(76800));
  }
  picture(0);
  state(0,0,3); assert.equal(measure('nothing', () => pass(3)).some(Boolean), false);
  assert.deepEqual(count, {clear:0, show:0});
  for (const [code,text] of Object.entries(names)) {                            // ART codes, then the same looks in P
    state(0,0,+code); assert.equal(read(pass(3),glyphs), text);
    state(0,0,3,[70,69,71,72,74,73].indexOf(+code)+7); assert.equal(read(pass(3),glyphs), text);
  }
  state(0,0,3); pass(2); assert.equal(mem.ld8(shown),4, 'a stock Picture Mode must hide the plane');

  state(1,0,71);
  const flat = bar(measure('meter', () => pass(4)));
  picture(40); const sharp = bar(pass(4));
  picture(10); const soft = bar(pass(4));
  assert.equal(flat,0); assert.equal(sharp,96); assert.ok(soft > 10 && soft < 48, `soft ${soft}`);
  count.clear = count.show = 0; pass(6);
  assert.deepEqual(count, {clear:0, show:0});

  picture(60); state(1,2,71);                                                   // peaking: widgets over sa_body's marks
  const both = measure('peaking', () => pass(8));
  assert.equal(read(both,glyphs), names[71]); assert.equal(bar(both),96);
  assert.ok(both.filter(v => v === 2).length > 10000, 'peaking marks');
  state(0,2,3); pass(2); assert.equal(mem.ld8(shown),4);
  return {names:Object.values(names), bars:{flat,soft,sharp}, instructions:cost};
}
