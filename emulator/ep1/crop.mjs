// E068 screen aids on a synthetic Y0 Y1 Cb Cr display buffer. Run the
// candidate's trampoline and inner loop, modeling only the stock services.
import assert from 'node:assert/strict';

const base = 0x6f191420, plane = 0xaee20000, frame = 0xae637000;
const shown = 0x6025b909, top = 0x6025d25a, stride = 3840;
const rects = [
  [9,320,118,0,61], [8,320,138,0,51], [6,320,160,0,40], [5,304,240,8,0],
  [4,240,240,40,0], [3,320,180,0,30], [2,320,212,0,14], [1,320,240,0,0],
];

export function camera({mem, cpu, it}, main) {
  mem.initMemory(16 << 20);
  it.resetInterp();
  for (const [addr, size, off] of [
    [0x60000000,0x400000,0], [0x6f190000,0x540000,0x400000],
    [0xae630000,0x100000,0xa00000], [0xaee20000,0x20000,0xb00000],
    [0xaf1b0000,0x10000,0xc00000],
  ]) mem.addRegion({base:addr,size,kind:mem.K_RAM,off:mem.DRAM_OFF+off,name:'crop'});
  mem.dbgWrite(base, main);
  const caller = 0x60300000;
  const call = Buffer.from('dd00000000f014','hex'); // call PEAK_BODY,[d2,d3,a2,a3],20
  call.writeInt32LE(0x6f1b1f35 - caller, 1);
  mem.dbgWrite(caller, call);
  const get = 0x6f1c0401, show = 0x6f520f17, gate = 0x6f5220cb, disp = 0x6f5342ad;
  // Matching callee epilogues from screen aids/test/fake.S.
  for (const [pc, ret] of [[get,'dfc00c'],[show,'dfe010'],[gate,'df8008'],[disp,'de0000']]) {
    mem.dbgWrite(pc, Buffer.from(ret,'hex'));
  }
  const settings = new Map();
  const {R, D0, PC, SP} = cpu;
  it.setProbes([get,show,gate,disp], pc => {
    if (pc === show) mem.st8(shown, R[D0]);
    if (pc === get) assert.ok(settings.has(R[D0]), 'unknown setting');
    R[D0] = pc === get ? settings.get(R[D0]) : 0;
  });
  it.setBreakpoints([caller + call.length]);
  mem.st32(0x6025d328,60);
  mem.st8(0x60266769,1);
  mem.st8(0x601f79ad,1);
  mem.st8(0x601f79a5,1);
  mem.st32(0x6f595be8,frame);
  mem.st8(0xaf1b1f10,255);
  mem.st8(plane + 76800,123);

  return (pixels, y, pk, sn, zb) => {
    settings.set(0x9a21,pk);
    settings.set(0x30c1,sn);
    settings.set(0x81f1,zb);
    mem.st16(top,y);
    mem.dbgWrite(frame,pixels);
    // Two consecutive calls cover the hide/show transition or one redraw
    // with the same settings (the production loop skips alternate passes).
    let instructions = 0;
    for (let pass = 0; pass < 2; pass++) {
      cpu.resetCpu(900_000);
      R[SP] = 0x60380000;
      R[PC] = caller;
      assert.equal(it.run(cpu.S.limit), it.RUN_BP, `screen aids: ${cpu.S.fault}`);
      assert.equal(R[SP],0x60380000);
      instructions += cpu.S.insns;
    }
    assert.equal(mem.ld8(plane + 76800),123);
    return {marks:mem.dbgRead(plane,76800), instructions, visible:mem.ld8(shown) === 2};
  };
}

// One 2x2 LCD cell reads luma at byte offsets 0, 5 and +3840. Give the
// bars a different luma from the picture, including on a defocused frame.
function picture([,w,h,x,y], detail) {
  const pixels = Buffer.alloc(stride * 240, 16);
  for (let row=y; row<y+h; row++) {
    const start = row * stride;
    pixels.fill(140, start + 6*x, start + 6*(x+w));
    if (!detail) continue;
    for (let col=x; col<x+w; col+=2) {
      const at = start + col*6;
      pixels[at] = (col * 13 + row * 31) & 255;
      pixels[at+5] = (col * 17 + row * 11) & 255;
    }
    // Exact sensitivity boundaries, including on both split cells.
    // Identical on every row so only the horizontal difference contributes.
    for (const [i,delta] of [23,24,39,40,63,64].entries()) {
      const at = start + (150 + i*2)*6;
      pixels[at] = 50;
      pixels[at+5] = 50+delta;
    }
  }
  return pixels;
}

// Per-pixel oracle: outside the image is transparent. At a boundary both
// neighbours must be inside the picture, even if the cell is only one row high.
// guard: nothing within 2 rows of a bar, in whole cells (overlays7); holes(x, y): pixels the body must leave as they are
function checkPlane(rect, pixels, {marks, visible}, sn, zb, {guard = false, holes = () => false, kept = 0} = {}) {
  assert.ok(visible);
  const [code,w,h,x,y] = rect;
  for (let i=0; i<marks.length; i++) {
    const col=i%320, row=Math.floor(i/320);
    let want=0;
    const clear = guard && y ? 2*((y+3)>>1) : 0;
    if (holes(col,row)) want = kept;
    else if (col>=x && col<x+w && row>=y && row<y+h && row>=clear && row<240-clear) {
      const origin = Math.max(row & ~1, y);
      const adjacent = origin+1 < y+h ? origin+1 : origin-1;
      const a = origin*stride + (col & ~1)*6;
      const luma = pixels[a];
      const edge = Math.abs(luma-pixels[a+5]) + Math.abs(luma-pixels[a+(adjacent-origin)*stride]);
      if (edge >= [40,64,24][sn]) want=2;
      if (luma >= [256,250,235,220][zb]) want=3;
    }
    if (marks[i] !== want) {
      assert.fail(`aspect ${code}, pixel ${col},${row}, sensitivity ${sn}, zebra ${zb}: ${marks[i]} != ${want}`);
    }
  }
}

// #49: the cells of the overlay widgets, written here from the spec, per set (1 name, 2 meter, 4 battery #42)
function owned(set, x, y) {
  if (set & 1 && x >= 12 && x < 194 && y >= 168 && y < 188) return true;
  if (set & 4 && x >= 276 && x < 312 && y >= 8 && y < 20) return true;
  if (!(set & 2)) return false;
  const dx = Math.min(x-96,223-x), dy = Math.min(y-72,167-y);
  return x >= 100 && x < 224 && y >= 192 && y < 206 || dx >= 0 && dy >= 0 && dx < 14 && dy < 14 && Math.min(dx,dy) < 4;
}

// Camera, 2026-12-23: 21:9 (137.1 rows in a 138-row window) showed peaking lines on overlays5, XPN did not. The real edge may
// lie a row or two beside the table's: a flat picture must stay clean then too, on every ratio with bars.
export function checkEdges(draw) {
  for (const [code,w,h,x,y] of rects.filter(r => r[4]))
    for (const top of [-2,-1,0,1,2]) for (const bottom of [-2,-1,0,1,2]) {
      const {marks} = draw(picture([code,w,h+bottom-top,x,y+top],false),y,1,2,0), at = marks.findIndex(Boolean);
      assert.equal(at, -1, `aspect ${code}, real edge ${top}/${bottom} rows off: false line at row ${Math.floor(at/320)}`);
    }
}

// With the battery (#42) the table has six kinds a set, and the battery's own row table 120 bytes before the other
function checkHoles(mem, draw, battery) {
  const table = mem.ld32(0xaf1b1f18), set = 0xaf1b1f17;
  for (const rect of [rects[0],rects[1],rects.at(-1)]) for (let k = 0; k < (battery ? 8 : 4); k++) {
    mem.st32(0xaf1b1f18,k & 4 ? holeTable-120 : holeTable); mem.st8(set,(battery ? 48 : 40)*(k & 3));
    const detail = picture(rect,true);
    mem.dbgWrite(plane,new Uint8Array(76800).fill(77));
    checkPlane(rect,detail,draw(detail,rect[4],2,0,1),0,1,{guard:true, kept:77, holes:(x,y) => owned(k,x,y)});
  }
  mem.st32(0xaf1b1f18,table);
}
let holeTable;

export function replayCrop(core, main, control = false, table = 0, battery = false) {
  const draw = camera(core,main), opts = {guard:Boolean(table)};
  if (table) { holeTable = table; core.mem.st32(0xaf1b1f18,0xffffffff); }        // the image's initial value: no holes
  const report = {};
  for (const rect of rects) {
    const [code,,,,y] = rect;
    if (control && code === 6) continue; // released 2.6 has no 2:1
    const at = 0x6f33a230 - base + (code-1)*10;
    assert.deepEqual(rect.map((_,i) => main.readUInt16LE(at+2*i)),rect);
    const flat = picture(rect,false);
    const result = draw(flat,y,2,0,0);
    const count = result.marks.filter(v => v === 2).length;
    report[code] = {flatMarks:count, instructions:result.instructions};
    assert.ok(result.visible);
    const expected = new Uint8Array(76800);
    if (control && (y&1)) {
      for (const edge of [y,240-y]) expected.fill(2,(edge-1)*320,(edge+1)*320);
    }
    assert.ok(Buffer.from(result.marks).equals(expected), `unexpected flat plane: aspect ${code}, ${count} peak pixels`);
    if (control) continue;
    const detail = picture(rect,true);
    for (const [sn,zb] of [[0,0],[1,1],[2,2],[0,3]]) {
      const sample = draw(detail,y,sn+1,sn,zb);
      checkPlane(rect,detail,sample,sn,zb,opts);
      const palette = core.mem.dbgRead(0x6025d1d4,3);
      assert.deepEqual([...palette],[255,sn>=1 ? 255 : 0,sn===2 ? 255 : 0]);
    }
  }
  if (!control) checkTransitions(core.mem,draw,opts);
  if (table) { checkEdges(draw); checkHoles(core.mem,draw,battery); }
  return report;
}

function checkTransitions(mem, draw, opts) {
  // No palette changes or forced hides between redraws: previous marks must clear.
  const xpn = rects[0], full = rects.at(-1);
  const flat = picture(xpn,false), detail = picture(full,true);
  for (const rect of [full,xpn,full]) {
    const pixels = rect === full ? detail : flat;
    checkPlane(rect,pixels,draw(pixels,rect[4],2,0,0),0,0,opts);
  }
  // A bad origin must not drive a sample before the first row or past the last.
  checkPlane(full,detail,draw(detail,239,2,0,0),0,0,opts);
  for (const flag of [0x601f79a5,0x601f79ad]) {
    mem.st8(flag,0);
    assert.ok(!draw(detail,0,2,0,0).visible, 'AF or leaving live view must hide peaking');
    mem.st8(flag,1);
    checkPlane(xpn,flat,draw(flat,61,2,0,0),0,0,opts);
  }
  assert.ok(!draw(flat,61,0,0,0).visible, 'peaking off must hide the plane');
}
