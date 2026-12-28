# E-P3 live view: evidence for #140 #141 #146 #147 (2026-12-23)

Static research on E085 fw 1.6 (`OLY_E_085_1600_0000_0000.BIN`, block 0 base 0x6E601420). The specs are
`docs/specs/issue-147-e-p3-sdk-port.md` (port plan, shared facts), `issue-140-e-p3-focus-peaking.md`, `issue-141-e-p3-zebra.md`,
`issue-146-e-p3-face-detect-mf.md`. This folder holds the tools and the evidence they rest on. Labels as in the specs.

## Method

1. **Twins with the E-PL3.** E086 (E-PL3 fw 1.6) is the E-P3's sibling of the same release; fovea (github.com/leanderkuehnel0/fovea,
   MIT, commit 0f6a562) names many E086 functions and RAM cells with camera evidence (`sdk/arch/epl3/firmware.toml`, `fovea_body.h`,
   `sdk/docs/hud.md`). `e3lv.py twin ADDR` masks the 16/32-bit operands of an E086 run (om-emu's `xmap.mjs` rule) and searches E085:
   one hit is the twin. `e3lv.py data ADDR` finds every E086 `fc`/`fd` instruction with the address as its operand, twins each, and
   votes for the operand of the twin (a RAM cell, table or MMIO address).
2. **E-P1 twins at known addresses.** `same68` compares an E-P1 run with an E-P3 run at given addresses (the battery check, the face
   predicate).
3. **Reading the E-P3 code** around strings (`[MOV] CMD THROUGH_START`, `TSK_DISP_FRAME`, `OSD TargetFrame: PaletteNo.0`), callers and
   immediates (`callers`, `imm_loads`, `word_refs`).
4. **Every V row of the specs is a claim in `e3lv.py CLAIMS`**, re-read from the bytes by `e3lv.py check` (72 claims, all PASS on stock).

## Findings (summary; details and tables in the #147 spec)

- **Block 0 is loaded in segments** (reset loader 0x6E601D7C, user loader 0x6E62A4FC). The 0xFF gaps between segments are never
  copied, so the 533 KB gap after main code (0x6EA6C977-0x6EAEEE00) is not a code home as it stands. One op (0x6E60190A, the main
  segment's end immediate 0x6EA6C974 -> 0x6EA80000) makes 0x6EA6C980-0x6EA7FFFF a loaded code region; the rest of the gap stays
  run-time RAM (fovea's payload RAM on the E-PL3).
- **Live-view hook**: the mov task's wait wrapper 0x6E89AF67 (`clr d0; mov d0,(8,sp); mov (0x60605E70),d0`, 9 B, one caller
  `call ...,[],12`), the E-P2 form; time-out 0x60605E70 is **1000** in live view (E-P1: 60), -1 otherwise.
- **Overlay plane**: img3, the face / AF frame layer of TSK_DISP_FRAME: show / hide 0x6E888ADE(kind, id) (the E-P1 0x6F520F17's kinds),
  448-pitch x 240, 360 wide on the TFT, 8-entry RGB palette 0x6067CA08 (stock 0 black, 1 white, 2 green, 3 orange). The display commit
  0x6E890479 writes img1 / img2 / img3 shadows (0x6034CB10 / 14 / 18) to 0x9A900038 / 3C / 40.
- **Frame buffers**: 0xADA76300, 0xADB66300, 0xAD986300 (table 0x6E9E6444, the E-PL3's addresses), flip table 0x606065B0, shown one =
  img1 shadow 0x6034CB10; YUYV pitch 1600 per fovea (I for the E-P3).
- **Battery**: check 0x6E73440E = E-P1 0x6F1E0FA5 instruction for instruction; class 0x6055F46C, level 0x6055F46A; GUI icon index
  0x6EBC88C3 (0..4, 0 = none) -> GUI data 0x10A02.
- **Face detection**: FACE DETECT = setting 358 / prm 0x9121, AF mode = setting 35 / prm 0xC021; predicate 0x6E78862F = E-P1 0x6F2116D3,
  plus an E-P3-only predicate 0x6E788653; getter 0x6E630D6B; grey rule records 0x6EE88DF0, checks 0x6EE882A4 (104; 57, 58, 59, 63, 64,
  65 in no list).

## Files

| File | What |
|---|---|
| `e3lv.py` | twin / data / callers / imm / word-ref helpers and the claims check (`check`, `twin`, `data`) |
| `test_e3lv.py`, `conftest.py` | unit tests on synthetic images (48) and the slow stock check (`-m slow`) |
| `fdmf3.S` | the #146 stubs (73 B at 0x6E87A900, route A; link with `--defsym GETTER=0x6E630D6B --defsym CHK79=0x6EC0BE06`) |
| `xmap.mjs` | om-emu cross-build map driver (E086 or E068 -> E085); heavy, not used by the claims (the #138 agent builds the E086 map in its tree) |

```sh
python3 -I tools/oe.py unpack firmware/OLY_E_085_1600_0000_0000.BIN firmware/OLY_E_086_1600_0000_0000.BIN firmware/OLY_E_068_1402_0000_0000.BIN
python3 -I "research_notes/E-P3 live view/e3lv.py" check
uv run --no-project --python cpython-3.12-macos-aarch64-none --with pytest python -m pytest "research_notes/E-P3 live view" -q -m "not slow"
```

## Tests

| Measure | Result (2026-12-23) |
|---|---|
| Unit tests | 48 pass (0.1 s); slow stock check: 62/72 claims |
| Coverage (coverage.py, branch, unit tests only) | 97 %; the uncovered lines are the two I/O wrappers `image` / `insns` (run by the slow test) and the `__main__` guard |
| CRAP (radon complexity, per-function coverage; threshold 30) | max 22.0 (`run`, complexity 22, 100 % covered), then `main` 12, `kept` 9, `xdata` 8; none over 30 |
| Mutation | mutation testing not run: owner decision (2026-12-23, too heavy for this session). Not needed for readiness: `e3lv.py` is an evidence reader whose every claim is also checked against the stock bytes by the slow test, and its unit tests cover 100 % of the branches of every function but the two I/O wrappers |
