# E-P2 (E070, fw 1.3, TruePic V)

Stock: `OLY_E_070_1302_0000_0000.BIN`, 24,576,064 bytes, sha256 `c2b0adb1…c51df7`. Model bytes `07 00`.
Closest relative: E-P1 (E068), whose code it largely shares.

## Container (2026-12-02)

| # | Kind | Addr | Length |
|---|---|---|---|
| 0 | 0x100 main code | 0x40060000 | 5,373,888 |
| 1 | 0x101 languages | 0x40760000 | 14,680,000 |
| 2 | 0x106 ARTFIL | 0x41560000 | 2,490,304 |
| 3 | 0x102 (unknown; E-PM2 has no 0x102) | 0x40580000 | 1,966,016 |
| tail | `OM` stabiliser controller | | 65,600 |

Round trip through `tools/oe.py` is byte-identical. Only ~4 % of E-PM2 code appears verbatim: a different code base.

## Disable IBIS: edit 1 only (2026-12-04)

| Edit | Block-0 offset | Stock → new | Status |
|---|---|---|---|
| 1, stabiliser type | `0x3BD59` | `01` → `00` | Found: same fingerprint as E-PM2 (setter called once, getter 8 callers) |
| 2, request 30 | — | — | Not needed: the E-P2 has no request 30 (below) |

Block-0 runtime base 0x6F181420. Labels: V verified (bytes, disassembly, emulator), I inferred, U unknown.

**The E-P2's stabiliser (BC) module is the E-P3's, rearranged in one place.**
- The damage report function: E-P2 0x6F1E300A = E-P3 0x6E735313 instruction for instruction (only addresses differ);
  its three `[damage info]` strings have one reference each on E-P1, E-P2 and E-P3 (V).
- Its callers: the start-up check E-P2 0x6F1E6A2A = E-P3 0x6E738C95 (ask the unit for damage, on failure error
  0x2D000001, the report, damage byte := 1), and five more with the same spacing (0x49, 0x21, 0x0E) on both (V).
- Damage byte: E-P2 **0x603F3D3D** (E-P3 0x6055F505). Every E-P3 access has an E-P2 counterpart in the same order,
  except one: the E-P3's request-30 handler 0x6E738FCE (V).
- Commands sent to the unit (send function E-P2 0x6F1E7A7D, E-P3 0x6E739D92): 39 call sites on each, the same 18
  command codes on each (V).

**Request 30.** On the E-PM2 and E-P3, request 30 is a BC sync request (E-PM2 dispatcher 0x7E53DACD codes 2..36,
E-P3 0x6E738DF3 codes 2..31; entry 30 is the handler edit 2 changes, V). The E-PM2's mechanism power control sends it
(EPM2Mod). The E-P2's sync-request entry is **0x6F1E6B64**: it accepts only codes **2, 7, 10, 20** and answers any
other with 0x8201 (V, disassembly). Its handlers for those four match the E-P3's (addresses masked: one extra call
each and a shorter record), and the E-P3 / E-PM2 no-ibis builds leave them unchanged. The BC task's own request
switch 0x6F1E6A8B (codes 0..27, table 0x6F302680) exists on the E-P3 too. The module's entries called from outside
it: the start-up check 0x6F1E69D3 (Usr0), the sync entry (3 callers), a status read 0x6F1E7129 (3 callers, sends
nothing), an empty function 0x6F1E7181, the updater 0x6F1EB6DF (V).

**What edit 2 does on the E-P3 (emulator, V):** a throwaway build with edit 1 alone boots with 0 stabiliser
transactions (stock 7) and without the `823c` damage lines, the same as both edits. So edit 1 is what stops the
start-up of the unit; edit 2 only covers request 30 when the mechanism sends it later (while shooting, not modelled).

**Edit 1 on the E-P2** (V, disassembly): setter 0x6F1BD178 (`mov 1,d0; movhu d0,(0x60391EC8); retf`), called once,
straight-line in the start-up sequence (0x6F1BAF04); nothing else writes the variable; its getter 0x6F1BD183 has 8
callers, as on the E-PM2 and E-P3 (5 in the BC module, 2 in the updater, 1 far off). The updater's two tests
(0x6F1ED150, 0x6F1ED671) branch for type ≠ 1 straight to the code that prints `[firmup]NON_STAB` and
`[firmup]...BURE_FUZAI` (the stabiliser firmware step skipped), as on the E-P3. Card file: the updater accepts
`E070????BIN`, so `DCOLYMP/E0709999.BIN`.

## Build `e-p2-no-ibis` (2026-12-04)

**Spec removed 2026-12-04**: `builds/e-p2-no-ibis.json` is no longer in the repository; `e-p2-no-ibis-v14` carries its ops unchanged (git history has the file).

`builds/e-p2-no-ibis.json`: one op, block 0 `0x3BD59` `01` → `00`.

| Check | Result |
|---|---|
| 1, the file (`tools/make.py`) | sha256 `fbc0728b4872490a49efae646482009794535bd2cb9f9260092909541f26d1f7`; 1 decoded byte, 2 file bytes (the edit and block 0's checksum); model `0700`, size, headers, other blocks, tail equal stock. EPM2Mod's own container code with the same edit gives the same file |
| 2, disassembly (`tools/check_no_ibis_v.py`) | PASS: edit 1 by fingerprint; type ≠ 1 branches to NON_STAB and BURE_FUZAI; sync entry accepts only 2, 7, 10, 20. The E-P3, which has request 30, fails the last fact, as it should |
| 3, emulator | **none**: om-emu models the E-PM2 generation, not the E-P1/E-P2 |

**Evidence by analogy (E-P3 emulator, V):** edit 1 alone stops all start-up traffic to the unit (7 → 0
transactions) and the damage lines, as both edits do.

**Not shown (U):** whether anything while shooting still talks to the unit with type 0 (no request 30 path exists; the
BC task's requests during shooting were not traced); the effect on a
broken unit (noise, icon); that the card updater is entered by holding OK at power-on, as on the E-P3 (the E-P2 has
the same updater messages: `[usr]firmup`, `Binary file Hakken`, `Seikou`); that the stock updater accepts the file
(on the E-P3 it does, check 3 run 5). Without check 3 this build carries more risk than e-p3-no-ibis.

**Camera test.** 1. Flash the **unmodified** stock file (`firmware/OLY_E_070_1302_0000_0000.BIN` as
`DCOLYMP/E0709999.BIN`, alone in the folder, card in, hold OK and power on): confirms the card updater and the key on
this body. If the camera does not enter the updater, stop. 2. Flash `build/e-p2-no-ibis/card/DCOLYMP/E0709999.BIN`
(sha256 `fbc0728b…6d1f7`). 3. Power on: no stabiliser noise, no blinking IS icon; take photos at 1/60 and 1/250;
power off and on twice. 4. Go back: flash stock again; it must succeed (the patched updater skips the stabiliser step).

The far getter caller 0x6F6518DA only packs the type into bit 4 of a flags byte with other feature bits; it sends
nothing. The same code on the E-P1 (0x6F65193A) and E-P3 (0x6F3004BC), where it runs under e-p3-no-ibis (V).

## Build `e-p2-no-ibis-v14` (2026-12-04): the one to flash

`builds/e-p2-no-ibis-v14.json`: the op of `e-p2-no-ibis`, unchanged, plus a BODY 1.4 marker. Pinned to the
camera-tested sha256 `272004208976f0a276ee604bf99357184b5a53623e0b146525eb15e209627e9c`.

The marker is the E-P1's (`e-p1-no-ibis-v15`, camera-tested): in `app_dataosd_program_version_indicator`, the body
branch (`cmp 1`) builds the text digit by digit; `movbu (37,sp),d0` (the minor digit) at `0x2147B8` (0x6F395BD8)
becomes `mov 0x34,d0` ('4'), `f8b825` → `2c3400`. That branch is the same 84 instructions as the E-P1's
(0x6F36DA72) with addresses masked (V, disassembly). Display only.

| Check | Result |
|---|---|
| 1, the file | 4 decoded bytes in block 0 (the stabiliser byte, the 3 marker bytes), nothing else; differs from `e-p2-no-ibis` in the marker only; `make.verify` passes |
| 2, disassembly | `check_no_ibis_v.py` PASS; 0x6F395BD8 `mov 52,d0` |
| 3, emulator | none for this generation |

## Next

1. Done 2026-12-04 with `e-p2-no-ibis-v14` (test log). Not yet done: going back to stock.

## Test log

| Date | Build | Result |
|---|---|---|
| 2026-12-04 | stock `OLY_E_070_1302_0000_0000.BIN` | Camera on BODY 1.0, broken stabiliser (red IS icon blinking), no lens, full battery. 8 GB FAT32 card, file alone in `DCOLYMP`, OK held at power-on: the update ran to the end; FIRMWARE shows BODY 1.3. So the 1.0 card updater takes the 1.3 file |
| 2026-12-04 | `e-p2-no-ibis-v14`, sha256 `27200420…627e9c`, checked on the card (read uncached) twice before flashing | From stock 1.3, same card and steps: the update ran to the end. FIRMWARE: BODY 1.4. The red IS icon no longer blinks. Photos sharp. **Pass**: the first camera run of the E-P2 stabiliser edit. Not yet done: going back to stock |
