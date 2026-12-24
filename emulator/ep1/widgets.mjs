// #17 film name, #41 focus meter and #42 battery: run the candidate's whole live-view hook (compositor, real sa_body, stamp) on
// synthetic frames, with the candidate's own English text table. Only the stock services are modelled. The battery's samples
// go in through the candidate's own capture stub at the stock battery check.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const base = 0x6f191420, hook = 0x6f52fb4e, back = 0x6f52fb57, sp = 0x60380000;
const plane = 0xaee20000, frame = 0xae637000, shown = 0x6025b909, stride = 3840;
const label = {x:40, y:6, w:154, h:12}, meter = {x:100, y:192, w:124, h:14}, caption = 26, batt = {x:280, y:6, w:36, h:12};
// #42: the percent sign of the build (no live-view font has one), 10 x 12: # fill, o outline, . nothing
const percent = ['oooo..oooo','o##o.oo##o','o##o.o##oo','o##ooo##o.','ooooo##oo.','...o##oo..',
                 '..oo##o...','.oo##oooo.','.o##oo##o.','oo##oo##o.','o##ooo##o.','oooo.oooo.'];
// The stock battery icon, which the camera draws over our plane at power-on: measured on the owner's photo of overlays9
// (2026-12-23) against our own "7", about x 295..318, y 2..20; with a pixel of margin. The emulator draws no stock OSD.
const stockBattery = {x:293, y:0, w:27, h:23};
// The GUI battery mark (#42 mark.S hooks its entry): 255 = no icon. Stock, as disassembled: on battery power (class bit 512) the
// level 75 / 50 / 1 as it is, 100 only while the power-on display flag is 1, anything else 255
const markFn = 0x6f37cfd2, markFlag = 0x6023f378, battClassAt = 0x601f34a0, lvFlag = 0x601f79ad, callAt = 0x603f0000;
// The icon itself (camera, overlays15): the routine 0x6F37FE90(a0, a1) sets the icon bits of two display records (+85) from the
// second battery level 0x6F37E369 with mode 0: 100 -> a0 record |= 0x83, 75 -> a0 |= 0x81, 50 -> a1 |= 0x81, else none (stock,
// as disassembled); it draws only while 0x6023F379 is not 1
const iconFn = 0x6f37fe90, iconFlag = 0x6023f379, recA = 0x603e0000, recB = 0x603e0100;
const stockIcon = (cls, level) => !(cls & 512) ? [0, 0] : level === 100 ? [0x83, 0] : level === 75 ? [0x81, 0] : level === 50 ? [0, 0x81] : [0, 0];
const stockMark = (cls, level, flag) => !(cls & 512) ? 255 : level === 100 ? (flag === 1 ? 100 : 255) : [75,50,1].includes(level) ? level : 255;
const battCheck = 0x6f1e0fa5, battEq1 = 0x6f1e0fab, battNe1 = 0x6f1e0fb3, battLevel = 0x601f349e, battClass = 0x601f34a0;
// The stock mode icon (P / A / S / M) top left: on the owner's photos of overlays10 (2026-12-23) the M icon ends at x 36 and our
// name touched it; the owner wants 5 pixels between them, so nothing of ours left of x 42 (the emulator draws no stock OSD).
const stockMode = {x:0, y:0, w:42, h:40}, nameLeft = 43;
// The stock battery icon's rows on the same photos, y 5..17: our number's middle row within a pixel of the icon's (owner)
const stockBatteryMid = 11;
const common = 0xafc84320, fonts = 0xafc9ad5c;          // the camera's fixed live-view fonts: block 1 offset + common
const names = {69:'PRO-MIST', 70:'LEICA M', 71:'ORANGE & TEAL', 72:'EVERYTHING', 73:'CINE 800', 74:'TRI-X 400'};

// The camera's own glyphs, decoded here from block 1 independently of sdk/rt/osd.c: what the box must hold, pixel by pixel.
function camera(block1) {
  const u16 = a => block1.readUInt16LE(a - common), u32 = a => block1.readUInt32LE(a - common), u8 = a => block1[a - common];
  // adv 0: ink spacing, as the camera sets REL: each glyph's first drawn column on the previous glyph's last; a space or a
  // character the font lacks moves the pen 5 columns
  return (text, font, adv, w, h) => {
    const d = u32(fonts + 8*font), crop = u16(d), out = new Uint8Array(w*h);
    let pen = 0;
    [...text].slice(0,16).forEach((ch,i) => {
      const c = ch.charCodeAt(0), g = c > 0x20 && c < 0x7f && ch !== '`' ? u32(d + 4 + 4*(c-0x20)) : 0;
      if (!g || g === u32(d+4) || u8(g+3) !== 1) { pen += 5; return; }
      const cw = 1 + (u8(g+1) >> 4) + 16*u8(g+2), ch_ = 1 + u8(g) + 256*(u8(g+1) & 15), px = [];
      for (let pos = 0, k = 0; pos < cw*ch_; k++) {
        const run = u8(g + 4 + (k >> 1)) >> 4*(k & 1) & 15;
        for (let n = (run & 3) + 1; n; n--, pos++) px.push(run >> 2);
      }
      const cols = px.map((v,j) => v & 1 && j % cw < crop ? j % cw : -1).filter(x => x >= 0);
      const lo = cols.length ? Math.min(...cols) : 0, hi = cols.length ? Math.max(...cols) : 0;
      const at = adv ? i*adv : pen - lo;
      if (!adv) pen = at + hi;
      px.forEach((v,pos) => {
        const x = at + pos % cw, y = Math.floor(pos / cw);
        if (v && pos % cw < crop && x >= 0 && x < w && y < h) out[y*w + x] = v === 3 ? 1 : v === 1 ? 4 : out[y*w + x];
      });
    });
    return out;
  };
}

function boxIs(marks, r, want) {
  for (let y = 0; y < r.h; y++)
    for (let x = 0; x < r.w; x++)
      if (marks[(r.y+y)*320 + r.x+x] !== want[y*r.w + x]) return false;
  return true;
}

function bar(marks) {
  const row = marks.subarray((meter.y+7)*320 + meter.x+caption+1, (meter.y+7)*320 + meter.x+caption+97);
  const end = row.findIndex(p => p !== 1), n = end < 0 ? 96 : end;
  assert.ok(row.subarray(n).every(p => p === 0), 'bar');
  return n;
}

// `rows`: the build has the saved menu rows (#50): entries 4929 (meter) and 4930 (film) of tag 0x85d4 switch the widgets.
// #41 corner marks: the measured window on the plane, a white line between outlines on its inner edge
const area = {x:96, y:72, w:128, h:96}, arm = 14;
function mark(x, y) {                      // undefined = not a pixel of the marks; 0 = the clear line inside an arm
  const dx = Math.min(x-area.x, area.x+area.w-1-x), dy = Math.min(y-area.y, area.y+area.h-1-y);
  if (dx < 0 || dy < 0 || dx >= arm || dy >= arm || Math.min(dx,dy) > 3) return undefined;
  if (Math.min(dx,dy) === 3) return 0;
  return Math.min(dx,dy) === 1 && Math.max(dx,dy) < arm-1 ? 1 : 4;
}
const markPixels = Array.from({length:76800}, (_,i) => [i, mark(i%320, Math.floor(i/320))]).filter(([,v]) => v !== undefined);
const marksAre = marks => markPixels.every(([i,v]) => marks[i] === v);

export function replayWidgets({mem, cpu, it}, blocks, rows = false, corners = false, steady = false, clean = false, battery = false, iconHook = false) {
  mem.initMemory(24 << 20);
  it.resetInterp();
  for (const [addr,size,off] of [
    [0x60000000,0x400000,0], [0x6f190000,0x540000,0x400000], [0xae630000,0x100000,0xa00000], [0xaee20000,0x20000,0xb00000],
    [0xaf1b0000,0x10000,0xc00000], [0xaf330000,0x10000,0xd00000], [0xafe50000,0x60000,0xe00000], [0xafc80000,0x50000,0xf00000],
  ]) mem.addRegion({base:addr, size, kind:mem.K_RAM, off:mem.DRAM_OFF+off, name:'widgets'});
  mem.dbgWrite(base, blocks[0]);
  mem.dbgWrite(0xaf339e00, blocks[0].subarray(0x6f339e00-base, 0x6f33a000-base));
  mem.dbgWrite(0xafe5f120, blocks[1].subarray(0x1ef800, 0x1ef800+0x32000));   // the English pack as loaded
  mem.dbgWrite(common, blocks[1].subarray(0, 0xafcd0000 - common));             // the common bank with the fixed fonts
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
  settings.set(0x8321,1);                                                       // info 40, the INFO style: 0 picture only, 1, 8 zoom frame, 11 level gauge
  const layout = 0x60240464; mem.st16(layout,5);                                // 5 / 6 live view, 8 Live Control and the Fn picker

  const picture = contrast => {
    const data = Buffer.alloc(stride*240, 90);
    if (contrast) for (let i=0; i<data.length; i+=12) data[i] = 90+contrast;
    mem.dbgWrite(frame, data);
  };
  // detail only where inside(x, y) of the 320 x 240 plane grid says so (6 bytes and one line per plane pixel)
  const partly = inside => {
    const data = Buffer.alloc(stride*240, 90);
    for (let y=0; y<240; y++) for (let x=0; x<320; x+=2) if (inside(x,y)) data[y*stride + 6*x] = 130;
    mem.dbgWrite(frame, data);
  };
  let most = 0;
  const pass = (n=1, look) => {
    for (let i=0; i<n; i++) {
      cpu.resetCpu(4_000_000);
      it.setProbes([...services.keys()], pc => { R[D0] = services.get(pc)[1](); });
      R[PC] = hook; R[SP] = sp; R[2]=22; R[3]=33; R[7]=77;
      let end;
      do end = it.run(look ? 300 : cpu.S.limit, end !== undefined);
      while (look && end === it.RUN_LIMIT && cpu.S.insns < cpu.S.limit && (look(), true));
      assert.equal(end, it.RUN_BP, `live-view hook: ${cpu.S.fault}`);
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
  const cost = {}, draw = camera(Buffer.from(blocks[1]));
  const nameIs = (marks, text) => boxIs(marks, {...label, w:2}, new Uint8Array(2*label.h)) &&        // two clear columns, then the text
    boxIs(marks, {...label, x:label.x+2, w:label.w-2}, draw(text.replaceAll('&','+'), 9, 0, label.w-2, label.h));
  const rel = draw('REL', 9, 8, caption, meter.h - 1);
  const captionIs = marks => boxIs(marks, {x:meter.x, y:meter.y+1, w:caption, h:meter.h-1}, rel) &&
    marks.subarray(meter.y*320 + meter.x, meter.y*320 + meter.x + caption).every(v => v === 0);
  const measure = (key,fn) => { most = 0; const r = fn(); cost[key] = most; return r; };

  const rowsTo = (meter,film,batt=0) => { settings.set('row4929',meter); settings.set('row4930',film); settings.set('row4928',batt); };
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
    state(0,0,+code); assert.ok(nameIs(pass(3), text), `name ${text} in ART`);
    state(0,0,3,[70,69,71,72,74,73].indexOf(+code)+7); assert.ok(nameIs(pass(3), text), `name ${text} in P`);
  }
  state(0,0,70); {                                                              // LEICA M: right of the mode icon, on the battery's row
    const marks = pass(3), rows = Array.from({length:label.h}, (_,y) => marks.subarray((label.y+y)*320, (label.y+y+1)*320));
    assert.equal(Math.min(...rows.map(r => r.indexOf(1)).filter(x => x >= 0)), nameLeft, 'name right of the mode icon');
    assert.equal(label.y, batt.y, 'the name on the battery\'s row');
    const under = marks.findIndex((v,i) => v && i%320 < stockMode.x+stockMode.w && Math.floor(i/320) < stockMode.y+stockMode.h);
    assert.equal(under, -1, `ours under the stock mode icon at ${under%320},${Math.floor(under/320)}`);
  }
  state(0,0,3); pass(2); assert.equal(mem.ld8(shown),4, 'a stock Picture Mode must hide the plane');

  state(1,0,71);
  const flat = bar(measure('meter', () => pass(4)));
  picture(40); const sharpMarks = pass(4), sharp = bar(sharpMarks);
  assert.ok(captionIs(sharpMarks), 'REL in the camera font');
  if (corners) {
    const inLabel = i => i%320 >= label.x && i%320 < label.x+label.w && Math.floor(i/320) >= label.y && Math.floor(i/320) < label.y+label.h;
    const alone = sharpMarks.filter((v,i) => v && Math.floor(i/320) < meter.y && !inLabel(i)).length;
    assert.ok(marksAre(sharpMarks), 'corner marks'); assert.equal(alone, markPixels.filter(([,v]) => v).length, 'only the marks above the name');
    // the marks tell the truth: detail inside them fills the bar, detail everywhere else leaves it empty
    const within = (x,y) => x >= area.x && x < area.x+area.w && y >= area.y && y < area.y+area.h;
    // the differences to the right and below look one sample out of a cell, so leave a cell's width round the area flat
    const near = (x,y) => x >= area.x-2 && x < area.x+area.w+2 && y >= area.y-2 && y < area.y+area.h+2;
    state(0,0,3); pass(2); state(1,0,71);
    partly((x,y) => !near(x,y)); assert.equal(bar(pass(4)), 0, 'detail outside the marks');
    partly(within); assert.equal(bar(pass(4)), 96, 'detail inside the marks');
  }
  picture(10); state(0,0,3); pass(2); picture(40); state(1,0,71); pass(4);
  picture(10); const soft = bar(pass(4));
  assert.equal(flat,0); assert.equal(sharp,96); assert.ok(soft > 10 && soft < 48, `soft ${soft}`);
  count.clear = count.show = 0; pass(6);
  assert.deepEqual(count, {clear:0, show:0});

  picture(60); state(1,2,71);                                                   // peaking: widgets over sa_body's marks
  const both = measure('peaking', () => pass(8));
  assert.ok(nameIs(both, names[71]) && captionIs(both)); assert.equal(bar(both),96);
  assert.ok(both.filter(v => v === 2).length > 10000, 'peaking marks');
  if (corners) assert.ok(marksAre(both), 'corner marks over peaking');
  if (steady) {
    // Camera, 2026-12-23: the name and the marks flickered with peaking on. Stop the hook every few hundred instructions: no
    // pixel of ours may change at any moment while the picture is steady, or the display can show it missing.
    const ours = [...both.keys()].filter(i => {
      const x = i%320, y = Math.floor(i/320);
      return [label,meter].some(r => x >= r.x && x < r.x+r.w && y >= r.y && y < r.y+r.h) || mark(x,y) !== undefined;
    });
    let slices = 0;
    for (let n = 0; n < 4; n++) pass(1, () => {
      const now = mem.dbgRead(plane,76800), bad = ours.find(i => now[i] !== both[i]);
      assert.equal(bad, undefined, `flicker: pixel ${bad%320},${Math.floor(bad/320)} is ${now[bad]}, not ${both[bad]}, during a pass`);
      slices++;
    });
    assert.ok(slices > 1000, `${slices} looks at the plane`);
  }
  if (corners) {                                                                // AF: the meter goes, the name stays, no mark is left
    state(0,0,71); const af = pass(4);
    assert.ok(nameIs(af, names[71]) && markPixels.every(([i]) => af[i] === 0), 'marks left in AF');
  }
  if (clean) {
    // Values from the owner's photos of the probe, 2026-12-23. Picture only: nothing of ours, in MF and AF, with and without
    // peaking; back in any other style the same picture returns. In Live Control the name and the meter go, peaking stays.
    for (const [mf,peaking] of [[1,2],[1,0],[0,0]]) {
      state(mf,peaking,71); const before = Buffer.from(pass(6)); assert.equal(mem.ld8(shown),2);
      settings.set(0x8321,0); pass(2); assert.equal(mem.ld8(shown),4, `picture-only style, MF ${mf}, peaking ${peaking}`);
      const shows = count.show; pass(4); assert.equal(count.show,shows, 'hidden once');
      for (const style of [1,8,11]) {
        settings.set(0x8321,style);
        assert.ok(Buffer.from(pass(6)).equals(before), `INFO style ${style} brings the overlays back`); assert.equal(mem.ld8(shown),2);
      }
      settings.set(0x8321,1); mem.st16(layout,8);
      const control = pass(6);
      assert.equal(mem.ld8(shown) === 2, Boolean(peaking), 'Live Control');
      if (peaking) assert.ok([label,meter].every(r => { for (let y=r.y; y<r.y+r.h; y++) for (let x=r.x; x<r.x+r.w; x++) if (![0,2].includes(control[y*320+x])) return false; return true; }), 'name or meter in Live Control');
      mem.st16(layout,5); assert.ok(Buffer.from(pass(6)).equals(before), 'back from Live Control');
    }
  }
  if (battery) Object.assign(cost, replayBattery());
  state(0,2,3); pass(2); assert.equal(mem.ld8(shown),4);
  const table = steady ? mem.ld32(0xaf1b1f18) >>> 0 : 0;                        // the cells left out (#49), for the crop replay
  return {table, names:Object.values(names), bars:{flat,soft,sharp}, instructions:cost};

  // #42: a stock battery sample through the build's capture stub (d0 raw, d1 mode); the check goes on at its own next instruction
  function sample(raw, mode = 1) {
    cpu.resetCpu(10_000);
    it.setBreakpoints([battEq1, battNe1]);
    R[PC] = battCheck; R[SP] = sp; R[D0] = raw; R[1] = mode; R[2] = 22;
    assert.equal(it.run(cpu.S.limit), it.RUN_BP, `capture stub: ${cpu.S.fault}`);
    assert.deepEqual([R[PC], R[2] & 0xffff, R[SP]], [mode === 1 ? battEq1 : battNe1, raw, sp], 'the replayed check');
    it.setBreakpoints([back]);
  }
  // what the rect must hold: the digits right-aligned in three places in the camera's font 9, our '%', one clear column
  function battBox(digits) {
    const out = draw(digits.padStart(3,' '), 9, 8, batt.w, batt.h);
    for (let y = 0; y < 12; y++) for (let x = 0; x < 10; x++) {
      const c = percent[y][x];
      if (c !== '.') out[y*batt.w + 24 + x] = c === '#' ? 1 : 4;
    }
    return out;
  }
  // one call of the mark function as the GUI makes it: `call markFn,[],4` from a stub in RAM, stopped behind it
  function mark() {
    const rel = markFn - callAt;
    mem.dbgWrite(callAt, Buffer.from([0xdd, rel & 255, rel >> 8 & 255, rel >> 16 & 255, rel >>> 24, 0x00, 0x04]));
    cpu.resetCpu(10_000);
    it.setBreakpoints([callAt+7]);
    it.setProbes([...services.keys()], pc => { R[D0] = services.get(pc)[1](); });   // the settings getter, as in a pass
    R[PC] = callAt; R[SP] = sp; R[D0] = 0x5a5a; R[2] = 22;
    assert.equal(it.run(cpu.S.limit), it.RUN_BP, `mark: ${JSON.stringify(cpu.S.fault)} pc ${(R[PC]>>>0).toString(16)} insns ${cpu.S.insns}`);
    assert.deepEqual([R[SP], R[2]], [sp, 22], 'mark: stack and d2');
    it.setBreakpoints([back]);
    return R[D0] & 0xff;
  }
  // one run of the icon-bits routine as the GUI makes it: `call iconFn,[a2,a3],12` with two zeroed records; their +85 bytes
  function icon() {
    const rel = iconFn - callAt;
    mem.dbgWrite(callAt, Buffer.from([0xdd, rel & 255, rel >> 8 & 255, rel >> 16 & 255, rel >>> 24, 0x30, 0x0c]));
    mem.dbgWrite(recA, new Uint8Array(0x200));
    cpu.resetCpu(20_000);
    it.setBreakpoints([callAt+7]);
    it.setProbes([...services.keys()], pc => { R[D0] = services.get(pc)[1](); });
    R[PC] = callAt; R[SP] = sp; R[8] = recA; R[9] = recB; R[2] = 22;
    assert.equal(it.run(cpu.S.limit), it.RUN_BP, `icon: ${JSON.stringify(cpu.S.fault)} pc ${(R[PC]>>>0).toString(16)}`);
    assert.deepEqual([R[SP], R[2]], [sp, 22], 'icon: stack and d2');
    it.setBreakpoints([back]);
    return [mem.ld8(recA+85), mem.ld8(recB+85)];
  }
  function iconCases() {
    const keep = [settings.get('row4928'), mem.ld16(battLevel), mem.ld16(battClassAt), mem.ld8(iconFlag)];
    let n = 0;
    mem.st8(iconFlag, 0);
    for (const row of [0,1,2]) for (const level of [100,75,50,1,0]) for (const cls of [512,256,0x300,0]) {
      settings.set('row4928',row); mem.st16(battLevel,level); mem.st16(battClassAt,cls);
      const want = row === 1 && level !== 1 ? [0, 0] : stockIcon(cls, level);
      assert.deepEqual(icon(), want, `icon bits: BATTERY % ${row}, level ${level}, class ${cls}`);
      n++;
    }
    settings.set('row4928',keep[0]); mem.st16(battLevel,keep[1]); mem.st16(battClassAt,keep[2]); mem.st8(iconFlag,keep[3]);
    return n;
  }
  // every combination: the hook changes the answer only to 255, only with BATTERY % ON (whether or not the number is drawn yet:
  // camera, overlays12, the GUI asks once at power-on and then not for about 30 s), out of the warning band, whatever the live-view
  // flag (camera, overlays13: the icon still showed at power-on; the GUI builds its status line before live view sets the flag, I:
  // the emulated start-up stops at live polling, before the first mark)
  function markCases() {
    const keep = [settings.get('row4928'), mem.ld8(lvFlag), mem.ld16(battLevel), mem.ld16(battClassAt), mem.ld8(markFlag)];
    let n = 0;
    for (const row of [0,1,2]) for (const lv of [0,1]) for (const level of [100,75,50,1,0]) for (const cls of [512,256,0x300,0]) for (const flag of [0,1]) {
      settings.set('row4928',row); mem.st8(lvFlag,lv); mem.st16(battLevel,level); mem.st16(battClassAt,cls); mem.st8(markFlag,flag);
      const want = row === 1 && level !== 1 ? 255 : stockMark(cls, level, flag);
      assert.equal(mark(), want, `mark: BATTERY % ${row}, live view ${lv}, level ${level}, class ${cls}, flag ${flag}`);
      n++;
    }
    settings.set('row4928',keep[0]);
    [mem.st8, mem.st16, mem.st16, mem.st8].forEach((st,i) => st.call(mem, [lvFlag, battLevel, battClassAt, markFlag][i], keep[i+1]));
    return n;
  }
  function replayBattery() {
    const only = (marks, r) => marks.every((v,i) => { const x = i%320, y = Math.floor(i/320); return !v || (x >= r.x && x < r.x+r.w && y >= r.y && y < r.y+r.h); });
    const out = {};
    picture(0); state(0,0,3); rowsTo(0,0,1); mem.st16(battLevel,100); mem.st16(battClass,512);
    pass(3); assert.equal(mem.ld8(shown),4, 'no sample yet: nothing');
    mem.st8(markFlag,1);                                                          // power-on: stock would show the full icon now
    assert.equal(mark(), 255, 'BATTERY % ON: no stock icon from the first time the GUI asks, before our first reading');
    sample(740); const first = pass(3);
    assert.equal(mem.ld8(shown),2); assert.ok(boxIs(first, batt, battBox('97')), 'battery 97%'); assert.ok(only(first, batt), 'the battery alone');
    // the number may stand in the stock icon's place only while the icon gives way: with the power-on display on, stock wants it
    const under = first.findIndex((v,i) => v && i%320 >= stockBattery.x && i%320 < stockBattery.x+stockBattery.w && Math.floor(i/320) >= stockBattery.y && Math.floor(i/320) < stockBattery.y+stockBattery.h);
    mem.st8(markFlag,1);
    assert.ok(under === -1 || mark() === 255, `the number under the stock battery icon at ${under%320},${Math.floor(under/320)}`);
    assert.ok(Math.abs(batt.y + (batt.h-1)/2 - stockBatteryMid) <= 1, `the number's middle row ${batt.y + (batt.h-1)/2}, the icon's ${stockBatteryMid}`);
    sample(600); assert.ok(boxIs(pass(1), batt, battBox('97')), 'the second sample waits');
    sample(738); assert.ok(boxIs(pass(1), batt, battBox('96')), 'the median of three');
    sample(760); count.clear = count.show = 0;
    assert.ok(boxIs(pass(4), batt, battBox('96')), 'never up'); assert.deepEqual(count, {clear:0, show:0});
    rowsTo(0,0,0); pass(2); assert.equal(mem.ld8(shown),4, 'BATTERY % OFF');
    assert.equal(mark(), 100, 'BATTERY % OFF: the stock icon is back');
    rowsTo(0,0,1); mem.st16(battClass,256); pass(2); assert.equal(mem.ld8(shown),4, 'not on battery power');
    mem.st16(battClass,512); assert.ok(boxIs(pass(3), batt, battBox('96')), 'back on battery power');
    mem.st16(layout,8); pass(2); assert.equal(mem.ld8(shown),4, 'Live Control'); mem.st16(layout,5);
    settings.set(0x8321,0); pass(2); assert.equal(mem.ld8(shown),4, 'picture-only style'); settings.set(0x8321,1);
    // with peaking and the other two: its cells are left out of the marks, and none of its pixels changes during a pass
    picture(60); state(1,2,71); rowsTo(1,1,1);
    const all = (most = 0, pass(8)); out['peaking+battery'] = most;
    assert.ok(boxIs(all, batt, battBox('96')) && nameIs(all, names[71]) && captionIs(all), 'three widgets over peaking');
    assert.ok(all.filter(v => v === 2).length > 10000, 'peaking marks');
    // Live Control with peaking draws marks everywhere; back in live view not one of them may stay in the widgets' holes
    mem.st16(layout,8); pass(6); mem.st16(layout,5);
    assert.ok(Buffer.from(pass(6)).equals(Buffer.from(all)), 'back from Live Control with all three widgets');
    const ours = [...all.keys()].filter(i => { const x = i%320, y = Math.floor(i/320); return x >= batt.x && x < batt.x+batt.w && y >= batt.y && y < batt.y+batt.h; });
    for (let n = 0; n < 3; n++) pass(1, () => {
      const now = mem.dbgRead(plane,76800), bad = ours.find(i => now[i] !== all[i]);
      assert.equal(bad, undefined, `battery flicker at ${bad%320},${Math.floor(bad/320)}`);
    });
    mem.st16(battLevel,1); sample(700); const warn = pass(2);
    const ink = [...warn.keys()].filter(i => [1,4].includes(warn[i]) && i%320 >= batt.x && i%320 < batt.x+batt.w && Math.floor(i/320) >= batt.y && Math.floor(i/320) < batt.y+batt.h);
    assert.equal(ink.length, 0, 'the warning band: the number gives way to the stock icon (peaking may mark its place)');
    assert.equal(mark(), 1, 'the warning band: the stock blinking icon');
    rowsTo(0,0,0); mem.st16(battLevel,100); mem.st8(markFlag,0);
    out.marks = markCases();
    if (iconHook) out.icons = iconCases();
    state(1,2,71); pass(2);                                                      // peaking without the battery: the table the crop replay checks
    assert.equal(mem.ld8(0xaf1b1f17), 0);
    return out;
  }
}
