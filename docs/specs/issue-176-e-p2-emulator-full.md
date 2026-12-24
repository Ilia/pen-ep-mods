# #176 [E-P2][2.7][P0] Emulator: start-up to live polling and full live-view replay for E070

Body: E-P2, stock 1.3 (`firmware/OLY_E_070_1302_0000_0000.BIN`, E070, block 0 at 0x6F181420). Host tooling only: no camera firmware here.
Labels: **V** verified (disassembly or an emulator run), **I** inferred, **U** unknown.

## State / next step (pick up from here)

Paused 2026-12-24 for the E-P1 2.7 beta (owner). Nothing of #176 is running or queued; all work is committed on board/176.

**Done, passing (V, emulator runs on the unmodified stock E070 and on the #127 porter / rows dry-run images):**
- Step 1: stock E070 from its reset vector to live polling, both cores, in om-emu's boot lab with a generated E101-family body
  (`emulator/ep2/gen_e070.py` -> `e070.mjs`, `e070osd.mjs`), E-P1-SoC devices (`e070dev.mjs`), a FAT16 card and a clock; about 3.3 s
  of wall time per 1.5 s of lab time. The stock screen is drawn by the camera (`research_notes/E-P2 emulator/keys.mjs`, `screen.mjs`).
- Step 2: the hook site 0x6F559FF4 is passed once per frame (55-59 passes in 1.5 s) through a replay trampoline; the cells are read live
  (`emulator/check_e070_live.mjs`, `emulator/ep2/live.mjs`): MOV_TIMEOUT 30000, TAKEFCS_MF 0x603F85E1 = 0, TAKEFCS_LV 0x603F85EA = 1,
  LV_LAYOUT 0x60453D24 = 5 in plain live view / 8 in Live Control, plane 0x1F01 at 0xAEDF0400 (buf_addr 0x6F2045D1), FRAMES 0x6F5CC004 =
  {0xAE607400, 0xAE9FBC00, 0xAE212C00} shown in turn, fonts 0xAFCB72A4 (11 pointers into block 1), LV_Y 0x60470836 = 0 (4:3).
- Step 3 checks built (all in `check_e070_live.mjs`, which `tools/make.py` runs for every E070 spec): start-up hook site and copy end /
  tail canary, every changed byte loaded, battery check 0x6F1E2120 and icon 0x6F3A6721 / mark 0x6F3A5374 (72 cases each), plane / palette /
  fonts, EXIF names (16 codes), keys (Fn, OK, INFO, MENU), look files from a card through the hook (`looks.mjs`), menu rows R1-R6 R8 R9 R11
  (`rows.mjs`), aspect blocks A-E1 / A-E2 (`aspect.mjs`); `make.py` also runs `artvig-run.mjs` (#131) on specs with the vignette module.
- Tests: `emulator/ep2/live.test.mjs` 16 (8 pure, 8 emulator incl. 5 broken images + film/EXIF breaks), `host.test.mjs` 2, `test_tools.py
  Make` 14: all pass (2026-12-24, 886 s with coverage). Stock: 140/140 rows of `check_e070_live.mjs` (stock control and candidate).

**Was in progress:** CRAP from that run (`research_notes/E-P2 emulator/crap-176.txt`): 333 functions, 4 over 30, all uncovered code, not
complex code: `e070.mjs` `flashStateDoc` (90, generated from om-emu, never called), one closure and `tasks` (42, report helper), and
`check_e070_live.mjs` `hostRows` (42, the main path is not run by the tests). Next: (a) add a test that calls `hostRows` on stock and on
`build/ep2-specs/rows-core.BIN`; (b) for the generated body, call `e.flashStateDoc()` and `tasks(e, 0)` once after a short run in the
emulator test (or drop them from the generated file with a pinned edit in `gen_e070.py`); (c) rerun coverage and CRAP:
`E070_LIVE_INTEGRATION=1 NODE_V8_COVERAGE=$PWD/build/cov176 heavy.sh build/node/bin/node --test --test-concurrency=1 emulator/ep2/live.test.mjs emulator/ep2/host.test.mjs`
then `node "research_notes/E-P2 emulator/crap.mjs" build/cov176 $PWD/emulator/ep2/<file>.mjs ...` (absolute prefixes).

**Then:** write sections 1-8 of this spec (boot, each check with entry points and expectations, evidence, run times, commands; the findings
below), comment on #176, move its card to Ready, report.

**Findings to carry into the spec / report:**
- E070 is dual-core with the E101 kernel: CPU 1 entry 0x99A00140, release 0x990000F0, interrupt banks 0x9A400000 / 0x9A600000 (presented
  +0x200, kick +0x310 / +0x314), kernel timer 0x99200000 (IRQs 65-69), GIO 0x9CE00000 (deferred calls IRQ 20-22), OSD engine 0x9CC00000
  (IRQ 98, 3-word fill, 32-byte strides), display 0x9BE00000 (IRQ 13), system controller 0x99C00000 (wake factor 1 = ON/OFF, event 12).
- The live-view battery icon is 0x6F3A6721 (called from 0x6F38B3FC); 0x6F3A5374 (#42's "mark", #136 E4) is not called on the way to live
  view: a battery % build must hook 0x6F3A6721 (or both) to hide the stock icon.
- #132's EXIF stub reads the English text entries at 0xAFEBF29C: with another language loaded (a fresh lab starts in Japanese) it faults
  (fault 2/3 at 0x6F33DD23) on every look shot. Camera language other than English: real risk (I, likely also the E-P1 stub's design).
- The core base without the SDK hook loads no look file (no call of 0x6F1B300C): the gate refuses it, as #127 0.7 requires.
- PEAKING LVL (401) default changes 1 -> 0 in the rows build (declared in #136 6.1; the check takes it as declared).
- Mutation testing not run: owner decision. Every check has a broken image or a unit case that flips it.
