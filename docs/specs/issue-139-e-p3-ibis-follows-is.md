# E-P3 2.7: stabiliser startup follows the IS setting

Issue: https://github.com/Ilia/pen-ep-mods/issues/139. Body: E-P3, E085 fw 1.6 (TruePic VI), block 0 base 0x6E601420
(block-0 offset = address - 0x6E601420). Foundation: `docs/specs/issue-138-e-p3-baseline-site-map.md` (sections 12-13:
load map, route A code space, core table). Labels: **V** read from bytes/disassembly or a twin, **I** inferred (reason
given), **U** unknown (what settles it). The standalone test version displays BODY 1.I.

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
| Meaning of value 0 | OFF | value -> text list 0x6F1E6368 of the Image Stabilizer row: `{0, 191 "Off"}, {1, 302 "I.S. 1"}, {2, 303 "I.S. 2"}, {3, 330 "I.S. 3"}` (read 2026-12-24, `vtext_scan.py`); the mode controller's list of setting 425 (0x6EA15E08) is 0, 1, 2, 3 | **V** |
| Settings getter | 0x6E630D6B, `mov tag,d0; mov 0,a0; clr d1; call [d2,d3],12` at all 1,986 call sites | #138 s13 | V |
| Stabiliser type | u16 **0x60542368**; setter 0x6E70C20D `mov 1,d0; movhu d0,(0x60542368); retf` called once from Usr0 0x6E709194; getter 0x6E70C218 (8 callers) | NOTES check 2; read | V |
| bc_init | **0x6E738C37**: clears 0x6055F504 (disable), 0x6055F505 (damage), 0x6055F5E8/EA; `if type == 1` (0x6E739489) calls 0x6E63BEE1; module inits; `ret [],4` at 0x6E738C8F. Twin of E-PM2 0x7E53D90C | disassembly, pair | V |
| The one call of bc_init | Usr0 **0x6E7094A5** `dd 92 f7 02 00 00 04` (`call 0x6E738C37,[],4`), 785 bytes after the setter call, before the BC task start (BC task entry 0x6E738C95 -> start 0x6E7393ED, E-PM2 BC_MAIN 0x7E53D96D -> 0x7E53E130 twin 12) | disassembly | V |
| Settings loaded when bc_init is called? | With a committed bank the getter returned 0 for OFF and 1 for I.S. 1 at `0x6E7094A5`. With empty banks the early read was 0, but the later shooting default was 1. | [Five-boot replay](issue-180-e-p3-interactive-emulator.md#run) | **V** for stock in the emulator; physical power-off remains unverified |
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
| S2 | 0x6E87A6A0 (0x279280), 37 B | printer code | `dde9ecebff0004822c5131900004ddbd66dbffc00ca000c908fce2ff7fffff88dccacefeff` | `call 0x6E739389,[],4; mov d0,d2; prm get 0x3151; cmp 0,d0; bne +8; and 0xFFFF7FFF,d2; mov d2,d0; jmp 0x6E86758A` |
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
- ops: v17's two marker ops with the text L"%X.I" (BODY "1.I"; four characters plus the end mark, fits the 936-byte
  object as v17's "1.7"), R0, H1, H2, H3, S1, S2 and S3. The stub regions have `expect_sha256`
  guards. The builder leaves the alignment gaps untouched.
- `build_ibis.py` assembles `ibis.S` with `ibis.ld`, requires the reviewed linked binary and the
  stock file hashes, and runs `make.apply` and `make.verify`. `test_ibis.py` independently decodes
  the calls, jumps and return targets and checks the exact footprint. S2 ends at `0x6E87A6C4`
  inclusive. The research table originally said 36 bytes, which would omit the last jump byte.

## 5. Emulator checks (before the card; for the E-P3 emulator, #175)

Entry points: Usr0 call 0x6E7094A5 (H1), S1 0x6E87A680, UI wrapper 0x6E867574, request-30 handler 0x6E738FCE.
Use the stock menu to select each setting. Boot stock again to commit the RAM snapshot, then give
the candidate only the resulting flash pages. At controller initialisation, the RAM restore is still pending.
The updater lab uses empty banks. It expects the bypass path for the existing fixed bypass or the
setting-controlled hooks. It rejects partial hook sets, a missing printer-dispatch edit and mixed
fixed and conditional edits. The three hooks also trigger the committed-bank tests on the same
private candidate file before the updater checks. These run the actual stubs from reset.

| # | Check | Expected |
|---|---|---|
| E1 | boot `e-p3-v27-ibis` with a committed OFF bank | type `0x60542368` = 0 at controller init and after boot; 0 stabiliser transactions |
| E2 | repeat with committed I.S. 1, 2 and 3 | type 1; 7 transactions as on stock; setting 425 matches each bank |
| E3 | update path, build installed, empty banks, stock file on the card, OK held | `BURE_FUZAI`, all sections written, `TYPE_FIRMUP_WRITE_OK` (as v17) |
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

## 7. Standalone build choices

| # | Decision | Default |
|---|---|---|
| D1 | E-P3 2.7 candidate: follows-IS (this spec, E-P1 parity) or the v19 bypass with the IS row grey | follows-IS; v19 stays available as a separate build |
| D2 | Keep S3 (request 30 gated on the type) or let request 30 reach the unit with type 0 | keep S3: IS OFF then equals the camera-tested v17 state |
| D3 | Route A code space (R0 nops the debug shell's `exp still info` printers) | yes (the E-PM2 lost the same shell output) |

## 8. Verification

The linked binary is 109 bytes including alignment, SHA-256
`a77ed9cf7831488c190b0e0f13955a5466f3985908c258b78054777c35da6ccc`.
Only the 29, 37 and 29 bytes of executable code go into the spec.
The isolated CPU run covered all 27 instructions and both outcomes of each of three
branches. It caught 36 of 36 targeted byte changes after adding checks at the
instruction before each of three branch targets and setting bit 8 in the simulated
status. The original controls missed those three misdirected branches and a mask
that cleared bit 8 too. Maximum CRAP 2 across the three stubs.

The booted test `emulator/e085/ibis.test.mjs` uses the original GUI wrapper,
including its status conversion. A separate all-bits-set input checks the mask
before conversion. The request test stops at the controller send function or the
request callback. Neither check models the physical unit, its sound or its motion.

The four committed settings passed E1, E2, E4 and E5. A change between OFF and
I.S. 1 changed the damage flag immediately. Request 30 still used the boot type:
it returned `0x8202` with type 0 or fault 2, and sent command 37 otherwise.
The eight Python tests passed. They caught 18/18 builder mutations and 14/14
mode classification mutations. Maximum CRAP was 4 for the builder and 22 for
the updater checks. Run `python3 -I emulator/test_e085.py` and
`python3 -I "research_notes/E-P3 IBIS follows IS/test_ibis.py"` from the repo root.

`tools/make.py` passed E3 and E6: 10/10 boot and updater checks, including
the stock flash comparison, the 125-byte reverse comparison in MAIN and
the damaged-file refusal. It also passed 77/77 startup, live-view and
portrait checks against stock. A separate repacked image that cleared bit
8 as well as bit 15 failed `checkMask` (32511 instead of 32767).
The empty-bank boot reads OFF early, then defaults to I.S. 1. The updater
result therefore covers the bypass path, not an installed camera with
I.S. 1–3 committed.

**Camera, 28 December:** the owner reported “1.I is good” after the
IS OFF trial. The returned card matched the staged hash. This is not
evidence for I.S. 1–3 on a working stabiliser. The grouped 1.V trial
retains the seven non-version edits byte for byte.

## Builds: reproduce and rebuild

| Build | Build spec | sha256 | Pinned | State |
|---|---|---|---|---|
| `e-p3-v27-ibis` | `builds/e-p3-v27-ibis.json` | `9c3bf1b432687c874355a96b82878de2d7bb5f5de9f2a2d4169852eab2ff03ca` | no | passed on camera with IS OFF, 28 December |

From the repository root, with the om-emu submodule and `build/node/bin/node`:

```sh
python3 -I tools/fetch.py e-p3
python3 -I tools/make.py builds/e-p3-v27-ibis.json
```

To reproduce the spec from stock and the assembly, install the MN10300 toolchain
at `build/toolchain` and run the following after `fetch.py`. Section 4 lists the
input and output checks. No other build spec is required.

```sh
python3 -I "research_notes/E-P3 IBIS follows IS/build_ibis.py" build/ibis-verify.json
cmp build/ibis-verify.json builds/e-p3-v27-ibis.json
```
