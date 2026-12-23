# #139 [E-P3][2.7] Stabiliser follows the IS setting and IS menu greyed: spec (research, 2026-12-23)

Issue: https://github.com/Ilia/pen-ep-mods/issues/139. Body: E-P3, E085 fw 1.6 (TruePic VI), block 0 base 0x6E601420
(block-0 offset = address - 0x6E601420). Foundation: `docs/specs/issue-138-e-p3-baseline-site-map.md` (sections 12-13:
load map, route A code space, core table). Labels: **V** read from bytes/disassembly or a twin, **I** inferred (reason
given), **U** unknown (what settles it). Static research: nothing built or flashed.

## 1. E-P1 reference

| Piece | E-P1 2.7 (from `e-p1-v25`, kept in `e-p1-v27-overlays14`) | Source |
|---|---|---|
| Boot: IS OFF = stabiliser not started | the Usr0 call of `bc_init` (0x6F1BAF03) re-pointed to a 29-byte stub that reads setting 429 (prm 0x3151) with the getter and stores type 0 when it is 0, then `jmp bc_init` | `research_notes/E-P1 IBIS follows IS/README.md`, ops 0x29AE4 / 0x233E0 of `builds/e-p1-v25.json` |
| Run time: IS OFF stops the blinking at once | the UI status wrapper's call of the BC status (0x6F350C34) jumps to a 37-byte stub that clears the damage bit 0x8000 while IS is OFF | `runtime-off.md`, ops 0x1BF814 / 0x23420 |
| IS ON after an IS-OFF start | blinks / works after a restart (type is decided once per boot) | v25 description |
| Grey (#4, ST-03) | grey the IS controls **only when a bypass is present**; when stock IS is retained, keep the controls | issue #4 FR1 |
| Camera result | v25 camera-tested 2026-12-07, pinned | `builds/e-p1-v25.json` |

So the E-P3 2.7 feature is: IS OFF at power-on = the camera-tested v17 state (no start-up, no blinking, no noise), IS
1/2/3 = stock; switching IS OFF stops a blinking icon at once; the IS row stays usable (no bypass in this build). The
E-P3's existing bypass variant (`e-p3-no-ibis-portra-v19`, IS row greyed, type always 0) stays the build for owners who
want the bypass; it is not merged with this one (decision D1).

## 2. E-P3 sites (all V unless marked)

| What | E-P3 | Evidence | Label |
|---|---|---|---|
| IS setting | **setting 425, prm tag 0x3151** (id->tag table 0x6E9B2B60 + 4 x 425); Shooting Menu 2 row 0x6F1E01EE `{147, 399, 2, 425}`; English texts 147 "Image Stabilizer", 302 "I.S. 1", 303 "I.S. 2", 330 "I.S. 3" | read; `e3map.english` | V |
| Meaning of value 0 | OFF | E-P1 429 (V, 0x6F37E334), E-PM2 Image Stabilizer lists OFF first; no E-P3 reader of tag 0x3151 by immediate (the GUI reads id 425 through `fw_info`); value list not decoded | **I** -> emulator E1 and camera C3 settle it |
| Settings getter | 0x6E630D6B, `mov tag,d0; mov 0,a0; clr d1; call [d2,d3],12` at all 1,986 call sites | #138 s13 | V |
| Stabiliser type | u16 **0x60542368**; setter 0x6E70C20D `mov 1,d0; movhu d0,(0x60542368); retf` called once from Usr0 0x6E709194; getter 0x6E70C218 (8 callers) | NOTES check 2; read | V |
| bc_init | **0x6E738C37**: clears 0x6055F504 (disable), 0x6055F505 (damage), 0x6055F5E8/EA; `if type == 1` (0x6E739489) calls 0x6E63BEE1; module inits; `ret [],4` at 0x6E738C8F. Twin of E-PM2 0x7E53D90C | disassembly, pair | V |
| The one call of bc_init | Usr0 **0x6E7094A5** `dd 92 f7 02 00 00 04` (`call 0x6E738C37,[],4`), 785 bytes after the setter call, before the BC task start (BC task entry 0x6E738C95 -> start 0x6E7393ED, E-PM2 BC_MAIN 0x7E53D96D -> 0x7E53E130 twin 12) | disassembly | V |
| Settings loaded when bc_init is called? | Usr0 runs ~40 module inits between the setter (0x6E709194) and bc_init (0x6E7094A5); the E-P1 had its prm load in that window (V there); on the E-P3 the bank descriptors are set up at 0x6E606502 (0x6E630626 = E-PM2 0x7E4573AB) and the reset code copies 128 KiB of flash 0x40060000 -> 0x6FFBA000 (0x6E601871) | read | **I** (if the bank were not yet loaded the getter returns 0 = OFF: the stabiliser would not start with IS ON; benign and visible) -> E1, C4 |
| BC status | **0x6E739389** ([],4, 4 callers): mode in the low bits, `or 32768` when the damage byte 0x6055F505 != 0 (0x6E7393D0-0x6E7393DB) | disassembly | V |
| UI status wrapper | **0x6E867574** ([d2,d3],12, 5 callers: 0x6E8D4059, 0x6EBA2C1E, 0x6EBCDE37, 0x6EBD9CE4, 0x6EE11F6D); calls the BC status at **0x6E867583** (`dd 06 1e ed ff 00 04`), then returns bit0 (mode 1/2), bit15 (damage), bit14 (0x4000): the E-P1 wrapper 0x6F350C34's shape | disassembly | V (I that bit15 drives the blinking red icon, as on the E-P1) |
| Request 30 | handler **0x6E738FCE**: `movbu (0x6055f505),d0` (`fc a8 05 f5 55 60`), `mov (12,a0),a1`, `cmp 2,d0`, `bne` 0x6E738FEF (send command 37 to the unit) else reply 0x8202 'unavailable'. v17's second edit nops that `bne`. EPM2Mod: request 30 comes from the mechanism power control and reaches the unit whatever the type (E-PM2 V) | disassembly; EPM2Mod no-ibis NOTES | V |

## 3. Patch design

Four hooks and three stubs. Nothing changes for IS 1/2/3 (stock type 1, stock request 30, wrapper unchanged). With IS
OFF at power-on the state is exactly the camera-tested v17 state (type 0 and request 30 'unavailable'), but chosen at
run time. Stubs assembled with `mn10300-elf-as`/`ld` from `research_notes/E-P3 IBIS follows IS/ibis.S` + `ibis.ld`
and disassembled back (listing in that folder's README); bytes below are that output (V).

Code space: route A of #138 s12 (the dead `exp` debug printers, segment 1, loaded at reset on both start paths, so the
stubs exist before Usr0). Route A needs op R0 (shared with #143; whichever build comes first carries it, the merge
keeps one copy).

| # | Address (block-0 offset) | Stock | New | Note |
|---|---|---|---|---|
| R0 | 0x6E87A518 (0x2790F8) | `cdc5000004` | `cbcbcbcbcb` | route A: the printer dispatcher's only call (shell command `exp still info`) becomes nops, so the printers 0x6E87A677-0x6E87AB4E are dead (E-PM2 lss-core did the same at 0x7E69E858) |
| H1 | 0x6E7094A6 (0x108086), rel32 of the bc_init call | `92f70200` | `db111700` | call S1 (0x6E87A680) in place of bc_init |
| S1 | 0x6E87A680 (0x279260), 29 B | printer code | `2c5131900004dde566dbffc00ca000c90900fc8368235460dc9fe5ebff` | `mov 0x3151,d0; mov 0,a0; clr d1; call 0x6E630D6B,[d2,d3],12; cmp 0,d0; bne +9; clr d0; movhu d0,(0x60542368); jmp 0x6E738C37` |
| H2 | 0x6E867583 (0x266163), 7 B | `dd061eedff0004` | `dc1d310100cbcb` | `jmp S2` + 2 nops (never reached) |
| S2 | 0x6E87A6A0 (0x279280), 36 B | printer code | `dde9ecebff0004822c5131900004ddbd66dbffc00ca000c908fce2ff7fffff88dccacefeff` | `call 0x6E739389,[],4; mov d0,d2; prm get 0x3151; cmp 0,d0; bne +8; and 0xFFFF7FFF,d2; mov d2,d0; jmp 0x6E86758A` |
| H3 | 0x6E738FCE (0x137BAE), 6 B | `fca805f55560` | `dc02171400cb` | `jmp S3` + 1 nop (never reached) |
| S3 | 0x6E87A6D0 (0x2792B0), 29 B | printer code | `dd481be9ff0000a000c9098002dcf7e8ebfffca805f55560dcece8ebff` | `call 0x6E70C218,[],0; cmp 0,d0; bne +9; mov 2,d0; jmp 0x6E738FD4; movbu (0x6055F505),d0; jmp 0x6E738FD4` |

Frames and registers (V by the rules the E-P1 stubs follow, `code-space-hooks.md`):
- S1 is entered by the re-pointed `call [],4` and leaves by `jmp bc_init`, whose `ret [],4` returns to Usr0 (the E-P1
  stub's camera-passed shape). The nested getter call saves d2/d3 itself; S1 clobbers d0, d1, a0 (Usr0 reloads them
  after the stock call too).
- S2 runs inside the wrapper's frame (entered `call [d2,d3],12`, so d2/d3 are saved by the call and the wrapper's
  frame has the outgoing return slot its own call at 0x6E867583 used). d2 holds the status across the getter call
  (saved/restored by that call); the wrapper overwrites d2 at 0x6E867596/0x6E86759B before any use. Back at 0x6E86758A
  with d0 = status, as after the stock call.
- S3 runs inside the request-30 handler's frame; the type getter is a leaf (`retf`, stock callers use `call [],0`), it
  changes only d0; a0 (the request) is untouched and a1 is reloaded at 0x6E738FD4; the `cmp 2,d0` that follows sees
  2 for type 0 (unavailable reply 0x8202, no command to the unit) or the stock damage byte.

Memory: S1-S3 use 0x6E87A680-0x6E87A6EC of route A (claimed here: **0x6E87A677-0x6E87A6FF**); #143 claims
0x6E87A700-0x6E87A8FF; the rest of route A (0x6E87A900-0x6E87AB4E) is unclaimed. No other E-P3 spec or build touches
these offsets (V: `builds/e-p3-*.json` ops are in block 0 at 0x10ADEE, 0x137BB9 (v17 bypass), 0x8FEDA0, 0xA0138C,
0xA56F06, the tone/curve/saturation/six-axis tables 0x33xxxx-0x3669xx, and block 1).

Conflicts: **H3 and v17's request-30 edit (0x6E738FD9) and v17's type edit (0x6E70C20E) must not be in the same
build**: this spec replaces both. A build with #139 starts from stock (or from v18/v110's film and marker ops without
the two bypass ops). The IS row grey of v19 (0x6EE886BE) is not part of this build (ST-03: no bypass, keep the
controls).

## 4. Build recipe

New spec `builds/e-p3-v27-ibis.json` (name per the E-P3 2.7 series; never modify a pinned spec):
- base: stock E085 1.6 (`stock_sha256` 1fb43cbd...2a1e13);
- ops: v17's two marker ops with the text L"%X.I" (BODY "1.I"; 4 characters with the end mark, fits the 936-byte
  object as v17's "1.7"), R0, H1, S1, H2, S2, H3, S3, each with `expect` = the stock bytes of the table above;
- builder (to write, about 80 lines, pattern of `research_notes/E-P1 Fn aspect/build_fnar.py`):
  `research_notes/E-P3 IBIS follows IS/build_ibis.py OUT.json` assembles `ibis.S` with `ibis.ld`, checks the stock
  sha256, every expect, that the ops touch only route A (claimed part), the four hook sites and the marker, that
  disassembling the patched image at each hook gives the jumps/calls above, and runs `tools/make.py` apply + verify;
- then `python3 -I tools/make.py builds/e-p3-v27-ibis.json` -> `build/e-p3-v27-ibis/card/DCOLYMP/E0859999.BIN`.
Tests for the builder: pytest (ops list, expects, refusals on a wrong stock byte, an op outside the claim, a hook
that does not decode back), mutation with `mutmut --max-children 2` scoped to `build_ibis.py`, CRAP < 30.

## 5. Emulator checks (before the card; for the E-P3 emulator, #175)

Entry points: Usr0 call 0x6E7094A5 (H1), S1 0x6E87A680, UI wrapper 0x6E867574, request-30 handler 0x6E738FCE. The lab
must be able to set prm 0x3151 before 0x6E7094A5 (patch the settings bank image, or call the setter 0x6E630DB8 with
d0 0x3151, a1 value from a hook at 0x6E70949E).

| # | Check | Expected |
|---|---|---|
| E1 | boot `e-p3-v27-ibis` with 0x3151 = 0, and read prm 0x3151 at 0x6E7094A5 | the bank value is returned (0, then 1 in a second run): settles "settings loaded" (s2); type 0x60542368 = 0 after S1; boot report = v17's (no `823c` damage lines, 0 stabiliser transactions) |
| E2 | same with 0x3151 = 1 | type 1; boot report = stock's (7 transactions, damage lines `823c` from the lab's dead-unit stand-in) |
| E3 | update path, build installed, 0x3151 = 0, stock file on the card, OK held | `NON_STAB`, all sections written, `TYPE_FIRMUP_WRITE_OK` (as v17) |
| E4 | harness: call 0x6E867574 with damage byte 1, 0x3151 = 0 / 1 | bit 15 clear / set; other bits equal |
| E5 | harness: call 0x6E738FCE with a request, type 0 / 1, damage 0 | type 0: reply 0x8202 through the request's callback, no command 37 stored at 0x6055F5D0; type 1: stock (command 37 stored) |
| E6 | `check_e085.py` 10/10 on the build (boot, way back, damaged file refused) | pass |

## 6. Camera test (owner's E-P3, broken stabiliser)

Before flashing: on the current firmware (v18) set Shooting Menu 2 > Image Stabilizer to **OFF**; note the IS icon.
Flash `e-p3-v27-ibis` (OK held at power-on, file alone in `DCOLYMP`), as the earlier E-P3 builds.

| # | Step | Pass |
|---|---|---|
| C1 | FIRMWARE screen | BODY 1.I |
| C2 | power off/on, 3 times, IS OFF | no start-up sound, IS icon steady (no red blinking): v17 behaviour |
| C3 | Shooting Menu 2 > Image Stabilizer and Live Control's IS item | not grey; OFF, I.S. 1-3 selectable (confirms value 0 = OFF if C2 passed with the menu on OFF) |
| C4 | set I.S. 1, power off/on | start-up sound and the red blinking icon of the broken unit return (stock 1.6 behaviour): the setting was read at bc_init |
| C5 | with the icon blinking, set IS OFF in the menu, back to live view | blinking stops at once (S2); I.S. 1 again: blinks again |
| C6 | IS OFF, power cycle, 10 photos (1/60 s, 1/250 s), one movie | photos sharp, not shifted; movie saved |
| C7 | IS OFF: flash `e-p3-no-ibis-v17` back (OK held), then this build again | both updates run to the end (NON_STAB path) |
| C8 | regression: #138 s10 list (P/A/S/M, ART, menus, playback, RAW Data Edit, Myset, Reset) | as v17 |

Fail on: no boot (recover: OK held, stock or v17 file), C2 blinking with the menu on OFF (S1 not reached or 0 is not
OFF: note the menu value), C4 no sound (bank not loaded at bc_init: then keep the bypass build and report), any
freeze. Way back: `e-p3-no-ibis-v17` or stock.

## 7. Decide before build

| # | Decision | Default |
|---|---|---|
| D1 | E-P3 2.7 candidate: follows-IS (this spec, E-P1 parity) or the v19 bypass with the IS row grey | follows-IS; v19 stays available as a separate build |
| D2 | Keep S3 (request 30 gated on the type) or let request 30 reach the unit with type 0 | keep S3: IS OFF then equals the camera-tested v17 state |
| D3 | Route A code space (R0 nops the debug shell's `exp still info` printers) | yes (the E-PM2 lost the same shell output) |

## 8. Ready-to-build status

All sites V except: value 0 = OFF (I, settled by E1/C3) and "settings loaded at bc_init" (I, settled by E1/C4; the
failure is visible and benign). No U blocks the build.

## Tests, mutation, CRAP of the code in this spec

The stubs are MN10300 assembly, assembled and disassembled back (listing in the research folder). Their behavioural
tests are the emulator checks of section 5 (harness runs on the om-emu CPU core, to be added by the E-P3 emulator issue
#175). There is no mutation tool for MN10300 assembly in this repository (`sdk/tools/cmut.py` mutates C only); the
emulator harness must include a negative control (a corrupted stub fails), as the E-P1 film-name stub's harness did
(26/26, corrupted 17/26). The builder named in section 4 is Python and gets pytest and CRAP when it is written. Mutation testing not run:
owner decision (2026-12-23); not needed before this spec is ready, since the stub bytes are pinned by assembly and
disassembly and their behaviour is checked by the emulator harness with a negative control. The evidence library
(`research_notes/E-P3 site map/e3map.py`, `loadmap.py`) is tested under #138 (section 15).

## Builds: reproduce and rebuild

| Build | Build spec | sha256 | Pinned | State |
|---|---|---|---|---|
| `e-p3-v27-ibis` | `builds/e-p3-v27-ibis.json` (to write, s4) | - | no | not built |
