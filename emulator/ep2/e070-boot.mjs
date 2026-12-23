// #174: the E068 -> E070 rows for the pinned E-P1 lab's boot model (build/ep1-lab/lab/tools/emulator/dual/boot.mjs at
// Nostalgia-OM 8ca4f8f). V: verified on the E070 bytes (twin disassembly or the bytes themselves); I: om-emu pair map or
// data votes only (emulator/ep2/xlate-e068-e070.json); U: no E070 counterpart found yet. A U row points at a distinct
// address in unmapped space (0x5Fxxxxxx): a breakpoint or probe there never fires, so the model cannot use an E068
// address by mistake and a checkpoint behind it is simply not reached. The spec (docs/specs/issue-174-...) lists each row.
import { portSource, replaceExact } from './port.mjs';

export const LAB = 'build/ep1-lab/lab';
const hex = (v) => '0x' + (v >>> 0).toString(16).padStart(8, '0');
let u = 0;
const U = () => 0x5f000000 + 16 * u++;

// [E068, E070, label, evidence]
export const ROWS = [
  [0x6f191420, 0x6f181420, 'V', 'RESET: block 0 run-time base (check_pen.mjs, #127)'],
  [0x6f191591, 0x6f18156d, 'V', 'flash-init-return: clr d0 behind call 0x6F18B3BD,[d2,d3],12, twin of E068 0x6F191591'],
  [0x6f19b569, 0x6f18b46a, 'V', 'FLASH_READ: same entry bytes (add -680,sp ...); called with the same arguments at the twin site'],
  [0x6f19b697, 0x6f18b598, 'V', 'FLASH_RET: ret [d2,d3,a2,a3],16 of FLASH_READ, same tail bytes'],
  [0x6f1a0000, 0x6f190000, 'V', 'vector page: RESET + 0xEBE0 on both; E070 reset writes 0x8000.. with 0x6F190020..'],
  [0x6f1a0010, U(), 'U', 'SYSCALL: E068 vector +0x10 is jmp 0x6F1A1150 (TRAP dispatch); E070 has nop there and no TRAP stubs'],
  [0x6f1a11d8, U(), 'U', 'IDLE: the E070 kernel idle loop (a different RTOS build) is not located yet'],
  [0x6f1a0279, U(), 'U', 'kernel-entry'],
  [0x6f1a1669, U(), 'U', 'scheduler-init'],
  [0x6f1a023b, U(), 'U', 'initial-task'],
  [0x6f1a6b44, U(), 'U', 'TRAP stubs (first): E070 has no syscall TRAP stubs'],
  [0x6f1a6b58, U(), 'U', 'TRAP stubs (last)'],
];

export function table(rows = ROWS) {
  return new Map(rows.map(([a, b]) => [a, b]));
}

// Every other E068 literal of boot.mjs belongs to the application probe (stage 2), the language fixture or the OSD
// probe; until a row maps it, it is sent to unmapped space too (U), listed here so the port stays total.
export const STAGE2 = [
  0x60028e70, 0x6018bf14, 0x60192114, 0x601da8fc, 0x601dc1c4, 0x601e5a48, 0x601f71c8, 0x60240f84, 0x60240f98, 0x60243e8c,
  0x60243e90, 0x60244c16, 0x6025c53c, 0x6025c5c4, 0x6f1a04c5, 0x6f1a04cd, 0x6f1b4900, 0x6f1bb092, 0x6f1c0401, 0x6f1c1f59,
  0x6f1e7c32, 0x6f1f3130, 0x6f2071e6, 0x6f207817, 0x6f20809c, 0x6f2119f4, 0x6f211ede, 0x6f2150fe, 0x6f28b514, 0x6f28f697,
  0x6f28f7e2, 0x6f332c13, 0x6f34abb4, 0x6f34bd23, 0x6f34cab1, 0x6f390aeb, 0x6f3911bd, 0x6f3a63d6, 0x6f3b78e1, 0x6f3b78f7,
  0x6f3b9af1, 0x6f3b9b19, 0x6f3ba22a, 0x6f3ba231, 0x6f3ba2b9, 0x6f3c6dc7, 0x6f3c8d52, 0x6f3c96b3, 0x6f3d8069, 0x6f3d80e3,
  0x6f477c54, 0x6f52072e, 0x6f529c93, 0x6f52bcdd, 0x6f52de5e, 0x6f52f7c9, 0x6f56502d, 0x6f565180, 0x6f56c396, 0x6f6299ac,
  0x6f6733d3, 0xaeeee400, 0xaef97000, 0xaf03fc00, 0xaf094200, 0xaf0e8800, 0xaf13ce00, 0xafc6f920, 0xafe5f100, 0xafe8f234,
  0xaff0a5f0, 0xaff46274, 0xaff4df60,
];
// the same on both bodies: DRAM region bases and the lab's own stack and scratch frames
export const KEEP = new Set([0x60000000, 0xa0000000, 0x60ff0000, 0x60ee0000, 0x60ffff00]);

// Device registers the E070 start-up uses and the E068 lab does not model, each found by a refused access (first pc) and
// kept as plain storage (the lab's rule for its own windows: unmodelled fields keep the last value written).
export const WINDOWS = [
  [0x99a00140, 0x99a00143, 'written once with handler 0x6F18B608 at 0x6F18162D, right after the loader (E070 only)'],
  // The E070 kernel is the om-emu E101 family (src/boot/e101.mjs: KCB pointer per CPU at 0x8FF00004 + 4 cpu), not E068's
  [0x8fe00000, 0x8fe00000, 'kernel interrupt-control byte, bclr d0,(a0) at 0x6F1A3C5C'],
  [0x8ff00000, 0x8ff00007, 'kernel CPU-local area: halfword at 0x6F1A8220, KCB pointer of CPU 0 at 0x6F1A44C5'],
];

// E070 checkpoints after the loader (V: each is the instruction named, read on the E070 bytes)
export const POINTS = [
  [0x6f18162d, 'e070-handler-register', 'mov a0,(a1): 0x6F18B608 -> 0x99A00140'],
  [0x6f1a44c5, 'kernel-kcb', 'mov d1,(d0,a0): KCB 0x6F1AC98C -> 0x8FF00004'],
  [0x6f1a8220, 'kernel-cpu-local', 'movhu d0,(0x8FF00000)'],
  [0x6f1a43e3, 'icr-poll', 'setlb: poll of an interrupt control register (0x8900 + 4n) for its request bit'],
];
// the E070 stop on stock: inside the poll loop 0x6F1A43E3..0x6F1A43EA, which waits for a request flag that only the
// interrupt controller sets; the lab's board has no E070 interrupt controller model (spec section 3)
export const POLL = [0x6f1a43e3, 0x6f1a43ea];

// discover: research only (emulator/ep2/probe.mjs). Unmodelled accesses are recorded in report.unmodelled instead of
// stopping the run; never used by a check.
export function portBoot(src, profileUrl, rows = ROWS, { discover = false, windows = WINDOWS, points = POINTS } = {}) {
  const map = table(rows);
  for (const v of STAGE2) if (!map.has(v)) map.set(v, U());
  // E068 literals first, so the E070 additions below are never looked up as E068 addresses
  let out = portSource(src, map, KEEP).source;
  out = replaceExact(out, "'idle']]);", "'idle']]);\n  for (const [pc, name] of " +
    JSON.stringify(points.map(([pc, name]) => [pc, name])) + ') points.set(pc, name);');
  out = replaceExact(out, "import { blockProfile } from './firmware.mjs';", `import { blockProfile } from '${profileUrl}';`);
  const last = '[0x9bc00000, 0x9bc0002f], [0x9ce00000, 0x9ce0072b],\n];';
  out = replaceExact(out, last, last.slice(0, -3) + windows.map(([lo, hi]) => `\n  [${hex(lo)}, ${hex(hi)}],`).join('') + '\n];');
  if (discover) {
    out = replaceExact(out, "      throw new Blocked('Unmodelled ' + op + ' at ' + h(a));",
      "      { const u = report.unmodelled ??= []; if (u.length < 512 && !u.some(x => x.addr === h(a) && x.op === op)) " +
      "u.push({op, addr: h(a), width: w, value: h(v), pc: h(R[PC]), instruction: S.insns}); }");
  }
  // the E070 loader's first read is 0x1E1000 bytes (E068 0x1AA000): flash 0x4006EC00 -> 0xAF190000
  out = replaceExact(out, 'report.flashReads[0]?.backed === 0x1aa000', 'report.flashReads[0]?.backed === 0x1e1000');
  out = replaceExact(out, "scope: 'E068 reset to scheduled user process", "scope: 'E070 (E068 lab model, #174 port) reset to scheduled user process");
  return out;
}
