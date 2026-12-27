// Run the E108 encoder interrupt branch with one strip. The register
// values are inputs; only firmware can write the descriptor and directory.
import assert from 'node:assert/strict';
import test from 'node:test';
import { stock } from './boot.mjs';
import { readBin } from '../../third_party/om-emu/emu/host/boot.mjs';
import { R, S, PC, SP } from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import { resetInterp, run, setBreakpoints, RUN_BP } from '../../third_party/om-emu/emu/src/core/interp.mjs';
import { initMemory, addRegion, DRAM_OFF, K_RAM, K_MMIO, dbgWrite, st16, st32, ld16, ld32 } from '../../third_party/om-emu/emu/src/core/mem.mjs';

const job = 0x604b8740, lengths = 0xbda5ca98, capacity = 0x1895000;
const stack = 0x604bf000, end = 0x7e5c3bcc;

test('E108: RAW encoder accepts exact capacity, rejects overflow and gives error priority', () => {
  const { rom } = readBin(stock, 'E108');
  initMemory(32 << 20);
  resetInterp();
  addRegion({ base: 0x7e101020, size: rom.length, kind: K_RAM, off: DRAM_OFF });
  dbgWrite(0x7e101020, rom);
  for (const [i, base] of [0x604b0000, 0x605f0000, 0xbda50000].entries()) {
    addRegion({ base, size: 65536, kind: K_RAM, off: DRAM_OFF + 0x1000000 + i * 65536 });
  }
  let bytes;
  const reads = [];
  addRegion({ base: 0x9a000000, size: 0x10000, kind: K_MMIO, dev: {
    read(a, w) {
      assert.equal(w, 4);
      reads.push(a);
      return a === 0x9a000140 ? bytes : 0x4567;
    },
    write() { assert.fail('unexpected encoder write'); },
  } });
  setBreakpoints([end]);
  for (const [cause, size, status] of [[4, capacity - 1, 0], [4, capacity, 0], [4, capacity + 1, 35344],
    [4, 0xffffffff, 35344], [8, 0, 35344], [12, 100, 35344]]) {
    bytes = size;
    st32(0x605fc678, job);
    st32(job + 8, capacity);
    st32(job + 12, lengths);
    st32(lengths, 0xdeadbeef);
    st16(job + 18, 3472);
    st16(job + 20, 3472);
    st32(job + 52, 0x55555555);
    R.fill(0);
    R[PC] = 0x7e5c3bc7;
    R[SP] = stack;
    R[0] = cause;
    S.fault = null;
    S.insns = 0;
    S.limit = 1000;
    assert.equal(run(S.limit), RUN_BP, `RAW handler at ${R[PC].toString(16)}`);
    assert.deepEqual([R[PC], R[SP], R[0]], [end, stack, 1]);
    assert.deepEqual(reads.splice(0), cause === 4 ? [0x9a000140, 0x9a00016c] : []);
    assert.equal(ld16(job + 54), status);
    assert.equal(ld16(job + 52), cause === 4 ? 0x4567 : 0x5555);
    assert.equal(ld32(job + 8), status ? capacity : size);
    assert.equal(ld32(lengths) >>> 0, cause === 4 ? size : 0xdeadbeef);
  }
});
