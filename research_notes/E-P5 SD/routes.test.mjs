import assert from 'node:assert/strict';
import {image,ram as bank,pool} from './card.mjs';
import test from 'node:test';
import { stock } from '../../build/lab/emulator/e108/boot.mjs';
import { readBin } from '../../build/lab/third_party/om-emu/emu/host/boot.mjs';
import { R, S, PC, SP, MDR } from '../../build/lab/third_party/om-emu/emu/src/core/cpu.mjs';
import { resetInterp, run, setBreakpoints, RUN_BP } from '../../build/lab/third_party/om-emu/emu/src/core/interp.mjs';
import { initMemory, addRegion, DRAM_OFF, K_RAM, dbgWrite, dbgRead, st8, st16, st32, ld16 } from '../../build/lab/third_party/om-emu/emu/src/core/mem.mjs';

const base = 0x7e101020, ram = 0x60200000, stack = ram+0x5000;
const sites = [[0x7e3a8909,6], [0x7e3a247c,6], [0x7e39f749,5],
  [0x7e3a1e36,10], [0x7e3a22bc,6], [0x7e2713f4,6], [0x7e3ca366,6]];
const live = 0x605ea1e0;
const art = new Set([100,101,102,103,104,105,106,107,108,109,119,120]);
const blank = Buffer.alloc(0x6000,0x55);
const original = readBin(stock,'E108').rom;
const candidate = readBin(image(),'E108').rom;

function execute(index, mode, variant, dest, clean = false) {
  const [site,size] = sites[index];
  R.fill(0);
  R[PC] = site;
  R[SP] = stack;
  R[0] = variant;
  R[2] = index === 5 ? ram : mode;
  R[3] = 6;
  R[4] = index === 4 ? ram+3 : ram;
  R[6] = ram+64;
  R[7] = index === 0 ? dest : ram;
  dbgWrite(ram,blank);
  st8(ram+3, mode);
  st8(ram+5, variant);
  st8(ram+17471, mode);
  dbgWrite(live,blank.subarray(0,12));
  st8(live+3,mode);
  st8(live+5,variant);
  if (clean) {
    if (index === 5) dbgWrite(ram+18139,Buffer.alloc(6));
    if (index === 6) {
      st8(live+4,0);
      dbgWrite(live+6,Buffer.alloc(4));
    }
  }
  S.insns = 0;
  S.limit = 150;
  S.fault = null;
  setBreakpoints([site+size]);
  assert.equal(run(150),RUN_BP);
  assert.equal(R[PC],site+size);
  assert.equal(R[SP],stack);
  return [...R.slice(0,8), ...dbgRead(ram+64,96), ...dbgRead(stack+20,4),
    ...dbgRead(stack+426,2), ...dbgRead(ram+18138,11), ...dbgRead(live+4,8), ...dbgRead(ram+17470,3)];
}

function compare(i, mode, variant, dest = ram+64, sd = false) {
  const [pc,n] = sites[i];
  dbgWrite(pc,original.slice(pc-base,pc-base+n));
  const mist = !sd && mode === 101 && [0,1,5].includes(i);
  const expected = execute(i, art.has(mode) && !mist ? 2 : mode, art.has(mode) && [3,5].includes(i) ? 0 : variant, dest, art.has(mode));
  dbgWrite(pc,candidate.slice(pc-base,pc-base+n));
  const result = execute(i,mode,variant,dest);
  // Only the shot copy is rewritten. The live structures retain the selection.
  if (i !== 5) expected[expected.length-2] = mode;
  if (i === 3 || i === 5) expected[expected.length-10] = variant;
  // d2 is unrelated scratch except for the preview selector and shot pointer.
  if (i !== 0 && i !== 5) expected[2] = mode;
  if (i === 3) expected[0] = variant;
  if (i === 5 && art.has(mode)) {
    expected[expected.length-15] = mode;
    expected[expected.length-14] = sd ? 0xb6 : 0xb5;
  }
  assert.deepEqual(result,expected,`site ${i}, mode ${mode}, variant ${variant}`);
}

test('all seven packed branches match the stock continuation for every mode byte', () => {
  initMemory(32 << 20);
  resetInterp();
  addRegion({base,size:candidate.length,kind:K_RAM,off:DRAM_OFF,name:'MAIN'});
  addRegion({base:ram,size:blank.length,kind:K_RAM,off:DRAM_OFF+0x1000000,name:'fixture'});
  addRegion({base:0x605e8000,size:0x3000,kind:K_RAM,off:DRAM_OFF+0x1010000,name:'live'});
  addRegion({base:0xa087a000,size:0x2000,kind:K_RAM,off:DRAM_OFF+0x1020000,name:'copy'});
  addRegion({base:0x60523000,size:0x1000,kind:K_RAM,off:DRAM_OFF+0x1030000,name:'pool'});
  addRegion({base:0xa01a3000,size:0x5000,kind:K_RAM,off:DRAM_OFF+0x1040000,name:'bank'});
  dbgWrite(base,candidate);
  dbgWrite(bank+0x1e00,Buffer.alloc(121,1));
  for(const word of [0x14000000,0x10000000,0x0c000000,0]){
    st32(pool,word);
    const sd=word===0x14000000;
    for (let mode = 0; mode <= 255; mode++) {
      for (const variant of [0,1,2,3,255]) {
        for (let i = 0; i < sites.length; i++) compare(i,mode,variant,ram+64,sd);
        compare(0,mode,variant,0,sd);
      }
    }
  }
  // Change each of the four bounds and the replacement independently.
  let killed = 0;
  for (const [i,offset] of [0,6,3,3,2,10,6].entries()) {
    if (i===5) continue;
    for (const [pos,mode] of [[1,100],[5,109],[9,119],[13,120],[i === 6 ? 21 : 17,100]]) {
      const at = 0x7e12fe00 + i*64 + offset + pos;
      const byte = dbgRead(at,1)[0];
      st8(at,byte + ([5,13].includes(pos) ? -1 : 1));
      assert.throws(() => compare(i,mode,3), /site /);
      st8(at,byte);
      killed++;
    }
  }
  assert.equal(killed,30);
});
