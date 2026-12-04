# E-P1 1.4: code space, hooks and recovery safety (2026-12-04)

Static study of `firmware/OLY_E_068_1402_0000_0000.BIN`, block 0 (kind 0x100, runtime address = 0x6F191420 + offset).
Nothing was built or flashed. Labels: **V** verified from bytes or disassembly, **I** inferred, **U** unknown.

## Short answer

- **Load order (V):** the reset code copies block-0 offsets 0xEBE0–0x1B8BE0 (runtime 0x6F1A0000–0x6F34A000, "kernel range")
  at every start. The OK-held decision (0x6F1BB018) and the whole updater live there. The application segments A and B are
  copied later by one task (`uS2_2`) that is started **only on the normal path**. So the update path never loads A or B.
- **Free space (V static):** the kernel range holds three 0xFF runs with no reference into them: 34,320 B at 0x6F1B19F0,
  80,968 B at 0x6F32E3B8, 14,752 B at 0x6F346660 (about 130 KB in all). They are copied at reset, before any task runs, on
  both paths. The E-PM2 had 22 B here. On the E-P1, space is not what limits new code.
- **Hooks (V encoding):** this is the MN10300 `call target,[regs],frame` scheme. The call site saves the registers and
  builds the frame, and the callee ends with a matching `ret [regs],frame`. A `dd` call can be pointed anywhere. A `cd` call
  reaches only ±32 KB. Otherwise put a 5-byte `dc` jmp over whole instructions at the callee's entry. New code arrives in the
  same flash-to-RAM copy as stock code, so it adds no cache step (I).
- **Recovery (V static, I runtime):** a hook in seg A/B code, or in kernel-range code that only the normal path reaches,
  cannot run before the card-updater decision. A hook in Usr's init list, or in the ~1,800 functions reachable from it or
  from the updater, can.
- **No stock card code loader found (V/I).** A serial-console `memload` exists. There is no boot-time code checksum. Only
  the container sum is checked, and `tools/oe.py` already repairs it.
- **Verdict:** adding code is feasible and the space is ample. The risk is where the hook goes, not where the code goes.

## Q1. Load order: what runs before the card updater

| Step | Address / range | What | Label |
|---|---|---|---|
| 0 | flash below 0x40060000 | IPL; not in the file. It must load at least 0x6F191420–0x6F19FB20, because the reset code at 0x6F191420 uses the SRAM image at 0x6F19F020 | I (IPL itself U) |
| 1 | 0x6F191420 → 0x6F19148A | Reset: vectors, sp=0x47000D7C, BSS clears (all in 0x60xxxxxx/0xA0xxxxxx), SRAM image 0x6F19F020+0xB00 → 0xA0000000 | V |
| 2 | 0x6F1915BC | Flash read `0x6F19B569(a0=flash 0x4006EC00, a1=0xAF1A0000, d1=0x1AA000)`: **kernel range 0x6F1A0000–0x6F34A000** (block offsets 0xEBE0–0x1B8BE0). The flash address = 0x40060020 + offset (block 0 sits at 0x40060000 with its 32-byte header) | V |
| 2b | 0x6F1915DA, 0x6F1915FB | 1,440 B flash 0x40551A00 → 0x6F682E00; 128 KB flash 0x43DA0000 (outside this file, adjustment area) → 0x6FFBA000 | V; "adjustment" I |
| 3 | 0x6F191640 | Data image 0x6F342000–0x6F346660 → 0x601896E0, then kernel start | V copy, I kernel |
| 4 | task `Usr` 0x6F1BABEF (prints "Usr", "proc"), falls into 0x6F1BAC82 ("uS2") | HW init (including the IS-type setter 0x6F1BACD9) and 20 task creations, all with kernel-range entries (list from `upd.py`) | V static |
| 5 | **0x6F1BB018** `call 0x6F1EBB33` | Decision. 0x6F1ECB51 maps a key code (12, 0x01000001, 0x01000002) and the flag byte 0x601896E4 to 1 = update. If 1: "[usr]firmup", create the updater task **0x6F1EB9A7** (prio 7). Else: create **`uS2_2` 0x6F1BB092** (prio 10) | V branch; "key = OK" I |
| 6 (normal only) | `uS2_2`: 0x6F1BB0D0, 0x6F1BB0E5 | DMA copies `0x6F1BE54D`: **seg A 0x6F34A000–0x6F4BE850** (1,525,840 B, from 0x80218C00) and **seg B 0x6F50C000–0x6F5CC82C** (788,524 B, from 0x803DAC00); sizes are linker-symbol differences. Then `call 0x6F52072E` (seg B) and task entries in seg B (0x6F52075C, 0x6F522A4F) | V |
| 7 (on demand) | 0x6F1BB410, only caller 0x6F351DA8 (seg A) | Overlay 1 0x6F625200–0x6F632F14 (56,596 B), overlay 2 0x6F650E00–0x6F682E00 (204,800 B), mask bits 1, 2 | V |
| never | 0x6F4BE850–0x6F50C000, 0x6F5CC82C–0x6F625200, 0x6F632F14–0x6F650E00, 0x6F6833A0–0x6F6B13E0 | 0xFF, not loaded | V |

Block 0 is **not loaded whole**: pre-reset part, kernel range, then A and B (normal path), then overlays.

The updater code is in the kernel range: the task 0x6F1EB9A7, the type tests 0x6F1EC182 and 0x6F1EC681, and the file checksum
check 0x6F1EC2F9. A static walk of direct calls from the updater task reaches 283 functions. All are in the kernel range,
plus one call into on-chip RAM 0x47000xxx; 41 indirect transfers are not resolved (V static). The same walk from `Usr`, its
20 tasks and the updater reaches 1,828 functions: 1,689 kernel range, 127 pre-reset, 5 on-chip RAM, and **7 in A/B**. Those 7
are stock edges such as 0x6F231B67 → 0x6F34CA1E and 0x6F28FCF3 → 0x6F56B05B, in branches the stock update path presumably
does not take. The walk over-approximates (I).

Camera evidence that kernel-range bytes reach RAM: the IS edit at offset 0x2B8FE (0x6F1BCD1E) worked on the camera. The
version-label edit at 0x6F36DA72 (seg A) showed BODY 1.5 (V camera, NOTES.md).

**Consequence:** unlike the E-PM2 (issue #6), seg A/B are loaded *before* the task that creates the GUI tasks goes on, in
the same task (V). New code in the kernel range is in RAM before any task runs, so for the load order it is always safe to
reach from anywhere (V).

## Q2. Free space

| Region | Runtime | Block offset | Size | Loaded when | References into it | Label |
|---|---|---|---|---|---|---|
| **A: gap after the boot/flash section** (ends with the string "Read Align Error :") | 0x6F1B19F0–0x6F1BA000 | 0x205D0 | **34,320** | reset copy, both paths | none on any alias (0x0F/2F/4F/6F/8F/AF/CF/EF), as an immediate or an aligned word. 3 raw hits are data or instruction bytes | V |
| **B: gap after the last code function** (code ends `de 00 00` at 0x6F32E3B2; leave those bytes, as the E-PM2 notes advise) | 0x6F32E3B8–0x6F342000 | 0x19CF98 | **80,968** | reset copy, both paths | none (hits on 0x6F342000 are the data-image start or ASCII " 4o") | V |
| **C: tail after the data image** (end marker 0x6F346660 used only by the reset copy) | 0x6F346660–0x6F34A000 | 0x1B5240 | **14,752** | reset copy, both paths; the image itself is moved to 0x601896E0 | none | V |
| D: pre-reset gap | 0x6F19B704–0x6F19F020 | 0xA2E4 | 14,620 | IPL; must be in RAM since the SRAM image after it is used | none | V refs; load I |
| E: seg A tail | 0x6F4BE853–0x6F50C000 | | 317,357 | not loaded; would need the end immediate at 0x6F1BB0C1 raised | not checked as RAM use | U |

Total in A+B+C: about 130 KB of early-loaded space, far above the 4 KB goal. Unreferenced strings were not surveyed: the
0xFF runs already exceed the need. Method: `refs.py`/`refs2.py` (scratch) scan every byte offset for a 32-bit value into the
range, ignoring the top 3 address bits (alias), then keep the `fc xx imm32` and `fe xx xx imm32` forms and aligned words.

## Q3. Hook mechanics

| Item | Fact | Label |
|---|---|---|
| Call forms | `cd d16` call (5 B, ±32 KB), `dd d32` call (7 B), `cc` jmp d16 (3 B), `dc` jmp d32 (5 B). Checked with `mn10300-elf-as` | V |
| Frame in the call | `call T,[regs],n` saves the return address and `regs`, then drops sp by `n`. The callee has **no prologue** and ends `ret [regs],n` with the same list (`retf` = leaf return via mdr). Example: 0x6F208EC2 `call 0x6F20A4B0,[d2,a2,a3],24` ↔ 0x6F20A5A6 `ret [d2,a2,a3],24`. Function-pointer targets (`calls`) have their own `movm`/`add` prologue, for example the task entry 0x6F52075C `movm [d2,d3,a2,a3]; add -56,sp` | V bytes; semantics I (AM33 manual) |
| Registers | Call lists across block 0 use only d2, d3, a2, a3 (31,802 `[]`, 15,260 `[d2,d3,a2,a3]` …), so these are callee-saved and d0, d1, a0, a1, mdr are scratch. Integer args go in d0, d1 and pointer args in a0, a1; more args go at the caller's (4,sp), (8,sp) (0x6F19B569 reads them at (700,sp)/(704,sp) = 680 + 16 + 4); the result is in d0 (or a0) | V pattern, I rule |
| New routine rule | It must end with the `ret` that matches the call encoding it replaces. If it calls the original, it re-issues the original call bytes with a new rel32. It must not use `retf` after a nested call (mdr is clobbered). Extra stack: `add -N,sp` … `add N,sp` | I |
| Cache | Stock code reaches RAM through the reset-time flash copy (0x6F1915BC) and the two segment copies into uncached aliases (0xAF… = 0x6F…, see Q2 correction), so new code written into the file arrives the same way as stock code and needs no cache step | I |
| Start hook example | 0x6F1BB0EA `dd 44 56 36 00 00 04` = `call 0x6F52072E,[],4`, the only caller of 0x6F52072E, reached only on a normal start, after the OK-held decision (0x6F1BB018) and both segment copies (0x6F1BB0D0, 0x6F1BB0E5). Retargeted to a stub in free space that re-issues the original call and returns with `ret [],4` | V bytes (re-checked); behaviour I |
| Live-view hook example | 0x6F20A4B0, the TakeExp `lv_update` handler: its first 5 bytes `92 f8 46 01 97` are three whole instructions and no branch targets them, so a 5-byte `dc` jmp to a stub fits (the stub replays the three instructions and jumps back). That task also runs on the update path, so "only in live view" is I | V bytes (re-checked); I |

## Q2 correction (2026-12-04, by the coordinating session)

The free-space scan above missed the uncached alias: **0xAF… is the uncached view of 0x6F…** (V: the reset code at
0x6F191624 computes 0x6F346660 − 0x6F342000 = 18,016 bytes and copies them from flash to **0xAF342000**). Counting only
real references (a `fc` mov imm32, or an aligned table word) with 0x6F or 0xAF:

| Run | Size | Real references into it | Use |
|---|---|---|---|
| 0x6F1B19F0–0x6F1BA000 | 34,320 B | aligned words → 0xAF1B6CF0 (at 0x6F362F84) and 0xAF1B8308 (at 0x6F388010) | **0x6F1B19F0–0x6F1B6CF0, 21,248 B** without references |
| 0x6F32E3B8–0x6F342000 | 80,968 B | aligned words → 0xAF33C802, 0x6F340032, 0xAF33C804 | **0x6F32E3B8–0x6F33C800, 58,440 B** without references |
| 0x6F346660–0x6F34A000 | 14,752 B | its start is the end of the reset-time data copy (0x6F342000–0x6F346660) | **avoid**: most likely uninitialised RAM used at run time (I) |

About 79 KB stay free of any reference. Not excluded: use through computed addresses (a pool handed out by size
from a base). The first camera test should put a small canary there before anything larger.

## Q4. A stock way to run code from the card

None found. The FileSystem debug shell has `memload NAME ADR [LEN]`, most likely reachable only from a serial console
(I). `OSDTEST BIN` (code at 0x6F38FD5A) looks like a test-image reader, not traced (U).

## Q5. Integrity checks

No boot-time checksum of the code in RAM: no CRC or hash constants, no references to block 0's base, end or length
(V, negative search). The "chksum" strings are for settings banks. The updater checks the card file's checksum
(`usr_checksum_error`, 0x6F1EC2F9), which `tools/oe.py` already repairs. A check by the boot loader in flash (not in
this file) is U.

## Open questions and the riskiest assumption

1. Whether anything uses the two free ranges through computed addresses (riskiest, I). Test: a start-hook canary.
2. What run 3 holds at run time (I: uninitialised RAM).
3. Whether the boot loader in flash checks block 0 (U); the camera-tested data edits suggest not.

**Recovery.** Hooks placed in segment A/B code, or reached only through the normal start (after 0x6F1BB018), cannot run
before the card updater's decision (V), so a broken hook there leaves the OK-held update working. Hooks in the start-up
code or in the ~1,800 functions reachable from it or from the updater can break recovery: avoid them.
