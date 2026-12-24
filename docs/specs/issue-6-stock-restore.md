# Spec: issue #6 (ST-05), restore stock E-P1 firmware 1.4: document it, tool it, prove it. Build spec `e-p1-v26-stock` (zero ops), no firmware change

Issue: https://github.com/Ilia/pen-ep-mods/issues/6 (ST-05 "Stock firmware restoration", P0, parked 2026-12-07 "pick it up before a wider public release").
Date 2026-12-08. Static research. Nothing built in the repo, flashed or run on the camera. Scratch (host only, repo not touched): `scratchpad/research/6/` (`scan*.py` build audit, `tree/` copy of `tools/` that built the zero-op spec).
Labels: **V** read from the bytes (address given) or a host run, **I** inferred, **U** needs a camera measurement or an owner decision.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. Stock = `firmware/OLY_E_068_1402_0000_0000.BIN`, sha256 `5d132d8482714294a8157f3dc857a93550fdd9a3c3e2cb42714daf4c2dcbe654` (V, `tools/fetch.py` pin; `build/stock-recovery/card/DCOLYMP/E0689999.BIN` has the same hash, V `shasum` today).

**Framing (owner, 2026-12-07):** features are built into the firmware; no runtime plugins in 2.x. Restoring stock is therefore a flash of the original file through the stock updater, nothing else.

## Camera result, 2026-12-24 (closes the issue)

Going back to stock **passed on the owner's E-P1** (owner: "going to 1.4 works").

| | |
|---|---|
| Starting build | `e-p1-v27-overlays16` = the 2.7 beta bytes, sha256 `077f4fb76c294f6d5c7253949c814b5660d8842c16b425cb24a26d150c5da157` (it carries the v25-on bc_init stub hook, the PRE family of section 2.3) |
| Card file | `DCOLYMP/E0689999.BIN` alone = `firmware/OLY_E_068_1402_0000_0000.BIN`, sha256 `5d132d8482714294a8157f3dc857a93550fdd9a3c3e2cb42714daf4c2dcbe654`, header bytes 2-3 `0680`; copied with `cp -X`, `._*` removed; the card's 695 photo files and `LOOKS/` left in place |
| Before flashing | Picture Mode to a stock entry, Image Aspect 4:3 (the notes' pre-flash list) |
| Steps | OK held at power-on, stock updater, lamp, power cycle |
| Result | the camera runs stock E-P1 1.4 (owner) |
| Not recorded one by one | lamp times, a RAW+JPEG `photo_check.py` run on stock |

**The way forward again passed too, 2026-12-24** (owner: "flash back is good"): stock 1.4 to `e-p1-v27-overlays16` (sha256
`077f4fb76c294f6d5c7253949c814b5660d8842c16b425cb24a26d150c5da157`), card `DCOLYMP/E0689999.BIN` alone, header `0680`, the card's
photo files (698, 3 of them shot on stock) and `LOOKS/` left in place. The host tools of
section 3 (T1 zero-op spec, T2 `card_check.py`, T3 `recovery_audit.py`, `docs/restore-stock.md`) were not built: the owner closed the
issue on the camera result. They remain a good idea before a wider release; open a new issue if wanted.

## 0. Verdict

| Question | Answer |
|---|---|
| Feasible? | **Yes. Documentation plus small host tools; no firmware change.** Effort **S**. |
| Is going back proven? | The owner reports it works on this E-P1 (stock `DCOLYMP/E0689999.BIN` alone, OK held at power-on). **The repo does not say so yet**: README lines 82 and 106, TODO line 36, NOTES.md lines 46, 60-61 and 334 still read "not yet tried / untested anywhere" (V). The record (date, starting build, lamp times, readback) must be added (D1). |
| Does any of our builds touch the update branch or the updater task? | **No build edits 0x6F1BB018, 0x6F1EBB33, 0x6F1EB9A7 or the updater window 0x6F1EB900-0x6F1ED000** (V, section 2.3, all 68 `builds/e-p1-*.json`). Two families edit things the updater reads or runs before the decision: the IS type setter (v15-v24) and the bc_init stub hook (v25 on, includes `e-p1-v26`). |
| What can brick? | Power or card loss while the main block is written (I); a fault in kernel-range code that runs before the decision or inside the updater (V path, I effect). Not the seg A/B hooks and not code after 0x6F1BB018 (V). |
| New firmware bytes / free space | **None.** No RAM, no setting, no element, no text, no Fn value. |

## 1. Goal and acceptance (issue ST-05 mapped)

| ID | Issue wording | Pass if (this spec) |
|---|---|---|
| FR1 | document and validate restoration of the exact official E068 1.4 on a physical E-P1; report uncertainty and stop conditions; do not promise recovery from a brick | `docs/restore-stock.md` exists and says what is proven, what is not, and the stop conditions (section 6); camera steps R1-R8 logged with date, hashes, times |
| FR2 | keep native behaviour and stored settings; no new persistent setting | zero firmware bytes; the tools write only under `build/` (T1) or nothing (T2, T3) |
| FR3 | validate inputs before changing state | T2 refuses a file that is not a valid E068 container before anyone copies it; `make.py` already refuses a spec whose result is not the pinned hash |
| AT1 | exact starting build, stock hash, updater result, version readback, startup, stock RAW/JPEG capture; recovery failure or untested state recorded separately | R1-R6 table in NOTES.md test log: starting build + sha256, stock sha256, lamp times, BODY 1.4 readback, RAW+JPEG with `photo_check.py` 0 errors |
| AT2 | negative / fallback | T2 on a truncated file, a bit-flipped file, a wrong-model file, a folder with two BINs: each reported and exit 1 (unit tests). Camera: optional R9 (D2) |
| AT3 | regression | R7-R8: re-flash `e-p1-v26`, `docs/camera-checklist.md` rows 1-13, OK-held updater again |
| AT4 | evidence | hashes of stock and `e-p1-v26-stock` output, the audit table (section 2.3), failed or unrun steps listed open |

Non-goals: recovery from a damaged boot loader or an interrupted main-block write, a USB or service-mode restore, other bodies (E-P2 `E0709999.BIN`, E-P3 `E0851500.BIN` follow the same method with their own stock hash, I), editing a pinned spec, any firmware edit.

## 2. Facts the design stands on

### 2.1 The updater and the way back (V from bytes unless marked)

| Fact | Address | Label |
|---|---|---|
| Decision `call 0x6F1EBB33` in `uS2` (straight-line from 0x6F1BAC82, no branch before it). Key code (12, 0x01000001, 0x01000002) and flag byte 0x601896E4 -> 1 = update (key = OK is I). Update: task "[usr]firmup", entry **0x6F1EB9A7**, prio 7 (block offset 0x5A587). Otherwise task `uS2_2`, entry 0x6F1BB092 | 0x6F1BB018 (0x29BF8), 0x6F1ECB51 | V (code-space-hooks.md Q1) |
| `uS2_2` alone does the two DMA copies (seg A 0x6F34A000-0x6F4BE850, seg B 0x6F50C000-0x6F5CC82C), the start hook 0x6F1BB0EA and (v27 probes) the seg A end imm32 0x6F1BB0C3. **The update path never loads A or B** | 0x6F1BB0D0, 0x6F1BB0E5, 0x6F1BB0EA | V |
| Kernel range 0x6F1A0000-0x6F34A000 (block offsets 0xEBE0-0x1B8BE0) is copied at reset on both paths; so are the free runs 0x6F1B19F0, 0x6F32E3B8, 0x6F346660 | 0x6F1915BC | V |
| The updater is block-0 code: mount cmd 0x61 (0x6F1EBD32), find `DCOLYMP    /<name>` (0x6F1EBD82, name pattern `E068????BIN`, NOTES line 29), read cmd 0x53 (0x6F1EBE25), file checksum check (`usr_checksum_error` 0x6F1EC2F9). 283 functions are reachable by direct calls, all kernel range (scratch walk of 2026-12-04, list not kept) | as listed | V |
| Type test: getter 0x6F1BCD28 (callers 0x6F1EC133, 0x6F1EC63B in the updater); type != 1 takes `NON_STAB` 0x6F1EC182 / `BURE_FUZAI` 0x6F1EC681 and skips the stabiliser step (0x6F1EC986, 0x6F1ECA99). Failure of that step: error 0x6F1BBE51, `0x6F1BA0AF(3,4)` | as listed | V branch, I effect |
| The container: 4 blocks (kind 0x100 at flash 0x40060000, 0x5.2 MB; 0x101 at 0x40700000; 0x106 at 0x41500000; 0x102 at 0x40580000) and a 65,600 B "OM" tail (stabiliser controller). Total 24,182,848 B. Per-block checksum only, no signature. `make.verify` proves `tail` is stock in every build | `tools/oe.py` | V |
| IPL below flash 0x40060000 is not in the file; it must load 0x6F191420-0x6F19FB20. **Whether it has its own card updater is not known**: the updater that runs is the installed block 0's | code-space-hooks.md Q1 | I / **U** |
| Lamp: steady a few minutes while writing, then about two blinks a second when done | NOTES.md lines 44-46 (MrJoshMurray run) and the v15 log row 334 | V camera |
| Refusal signalling (fast blink on other bodies) | body_hacks_protocols.md | I for E-P1, **U** |

### 2.2 What the update does not touch (settings and data)

| Item | Survives a restore? | Label |
|---|---|---|
| Settings devices FLASH 0x601E5958, CPRAM 0x601E595C, EEROM 0x601E5960, MODE 0x601E5964 (RAM copies 0x601A5950, 0x601A4114, 0x601C5950, 0x601D5950; loaded synchronously at start-up by 0x6F1BFCB3 before the decision). None is a block of the file; the file writes flash 0x40060000-0x417FFFC0 and the OM tail | **Yes** (Custom Menu, ISO, WB, Reset1/2 and My Mode 1/2 slots = tag 0x85D4 slots 0-4) | addresses V, survival **I**; U: R6 compares settings before and after |
| Adjustment area, 128 KB flash 0x43DA0000 -> RAM 0x6FFBA000 at reset | Yes | V address, I that the updater never writes it |
| Our dormant settings: PEAKING setting 264 (tag 0x9A21), PK LVL 399 (0x30C1), ZEBRA 30 (0x81F1) | Kept; stock has no reader by constant (screen-aids notes V; generic 0..430 loops copy them, I) | V / I |
| Out-of-stock values of real settings: Image Aspect 5:4 / 21:9 / XPAN (codes 4-6), Picture Mode 7-12, our Fn FUNCTION values, IS | **Kept, and stock reads them.** Release notes: a ratio stock does not know "can freeze live view"; Picture Mode 7-12 on stock is "unknown" (NOTES line 101) | I; effect **U** (R9) |
| #92 record, tag 0x85D4 indices 4936-4999 (not built) | Kept; stock never reads indices >= 4310 and ALL RESET (0x6F38D4DC) clears only ids 0-430 of slots 0-4 | V (#92 spec 2.2), U (C1) |
| Photos, `LOOKS/*.LUT`, other card files | Untouched; stock ignores LOOKS | I |
| FIRMWARE screen text | Back to BODY 1.4: the digit marker is seg A code (0x6F36DA66, 0x6F36DA72) replaced with block 0 | V by design, **U** readback (R4) |
| Stabiliser controller firmware (OM tail) | Same bytes in every build and in stock | V |

### 2.3 Audit of every build against the update path (V, `scratchpad/research/6/scan*.py`, run today over all 68 `builds/e-p1-*.json`; 11,619 block-0 ops)

| Class | Rule | Result |
|---|---|---|
| **UPD** updater window | op overlaps 0x6F1EB900-0x6F1ED000 (task 0x6F1EB9A7 .. key map 0x6F1ECB51 and error paths; bounds are I, D5) | **0 ops in 0 builds** |
| Decision, updater task, reset code | any op at 0x6F1BB018, 0x6F1EBB33, 0x6F1EB9A7, or below 0x6F1B1000 | **0** |
| **PRE** kernel code run before the decision, or read by the updater | 0x6F1BAC82-0x6F1BB018 and the setter 0x6F1BCD1D | two sites (below) |
| **NORM** `uS2_2`, after the decision | 0x6F1BB0EA (7 B) in 67 builds; 0x6F1BB0C3 (4 B) in `e-p1-v27-memprobe`, `-probe1` | normal path only |
| **KERN** other kernel-range edits of existing bytes | 15 image-pipeline call sites (0x6F1FEE3E, 0x6F20682D, 0x6F206B96, 0x6F206E4B, 0x6F21809A, 0x6F21819C, 0x6F2181B6, 0x6F2181E2, 0x6F2182BE, plus fdmf 0x6F2116DD, 0x6F219B3F, 0x6F235A55, 0x6F2530CB), table getter 0x6F1ED575, tables 0x6F2F7B60-0x6F302D74 and 0x6F344950-0x6F344AC4 (e-p1-v26: 59 ops) | loaded on both paths; reached by the updater: not shown (U) |
| **FILL** new code or data in 0xFF runs | stubs and tables | loaded on both paths, run only if called |
| **SEG** >= 0x6F34A000 | menus, text, marker digits | never loaded on the update path |

PRE sites:

| Site | Edit | Builds | Why it matters |
|---|---|---|---|
| 0x6F1BCD1E (0x2B8FE), `01` -> `00` | IS type forced 0: updater takes `NON_STAB` always | 32 (no-ibis ... v24) | The installed updater skips the stabiliser step. The stock OM tail is identical, so nothing is lost (V tail equal) |
| 0x6F1BAF04 (0x29AE4), rel32 of the call at 0x6F1BAF03 `call 0x6F1E5948,[],4` -> stub 0x6F1B4800 (29 B, block 0x233E0) | reads setting 429 (tag 0x3151); OFF -> type 0 at 0x60191E2C, else stock type 1 | 36 (v25 ... v27-ringprobe, includes `e-p1-v26`) | **On the update path**, before the decision (IBIS research, Opus-verified). With IS ON the stock stabiliser step runs; with IS OFF `NON_STAB` |

Camera evidence that both PRE families leave the OK-held updater working: v15 was flashed from stock and each later build was flashed over the previous one (NOTES test log 2026-12-04 ... 2026-12-08), so the installed build's updater ran at every step; `sa-both2` logs "hold-OK updater: pass (owner)" (V log). A direct stock restore **from** each family is the owner's report (D1); the log has none.

## 3. Design

### 3.1 T1 `builds/e-p1-v26-stock.json` (new spec, zero ops)

```json
{"name":"e-p1-v26-stock","description":"Stock 1.4 recovery card: no edits. The output is the official file, byte for byte.",
 "stock":"OLY_E_068_1402_0000_0000.BIN","stock_sha256":"5d132d8482714294a8157f3dc857a93550fdd9a3c3e2cb42714daf4c2dcbe654",
 "sha256":"5d132d8482714294a8157f3dc857a93550fdd9a3c3e2cb42714daf4c2dcbe654","ops":[]}
```
V: run in a scratch copy of `tools/` today: `e-p1-v26-stock: 0 bytes in 0 block(s), 0 file bytes changed, model 0680`, sha256 `5d132d84...` "(pinned)", `oe.py check` round trip OK. Output `build/e-p1-v26-stock/card/DCOLYMP/E0689999.BIN`. The name follows the `e-p1-v26-<short>` series (D4: `e-p1-stock` is clearer). It replaces the hand-copied `build/stock-recovery/` (ignored by git, not reproducible). `release_check.py` rebuilds every pinned spec, so it becomes a gate for free (D6: check that `test_release_check.py` does not count specs).

### 3.2 T2 `tools/card_check.py` (host only, writes nothing)

```
python3 -I tools/card_check.py PATH [--expect stock|<spec name>]
```
PATH = a BIN, a `DCOLYMP` folder, or a card root. Output, one block per BIN:

| Line | Source |
|---|---|
| entries of `DCOLYMP` (all names, including `._*`) | `os.listdir` |
| size, model bytes (header[2:4]), name code vs model (`name[1:4] == model[:3]`) | file, `oe.Block.model` |
| container: checksum of each block valid, tail length | `oe.unpack` (ValueError -> BAD) |
| sha256 and the matching name: stock (`stock_sha256` of any spec) or a pinned spec (`sha256`) or "unknown build" | `builds/*.json` |

Exit 0 only if exactly one BIN, valid, model matches the name, and (with `--expect`) the hash equals that spec's. Warnings (exit 0): extra non-BIN entries. This is the "verify a stock file" and "verify after remount" step of NOTES (V: those entries say "verified after a remount" with a shasum by hand).

### 3.3 T3 `tools/recovery_audit.py` (host only)

Per spec whose stock model is E068, classify each block-0 op by the table of 2.3 (first match wins: UPD, SEG, FILL = all stock bytes 0xFF, PRE, NORM, KERN). Print one row per spec (counts, PRE and NORM addresses). **Exit 1** if any UPD op, or any PRE address not in `KNOWN_PRE = {0x6F1BCD1E, 0x6F1BAF04}`. A new pre-decision hook must be a deliberate edit of that set plus a camera step. Window and PRE bounds are constants at the top (D5). Run from `release_check.py` as one extra row, or alone (D3).

```
def classify(addr: int, n: int, stock: bytes) -> str     # pure; addr = runtime address of the op's first byte
def audit(spec: dict, b0: bytes) -> dict[str, list[int]] # class -> op addresses
```

### 3.4 T4 Documents

- `docs/restore-stock.md` (new, one page): prerequisites (full battery, card formatted in the camera, `DCOLYMP` alone), make or verify the card (T1, T2), the steps and lamp behaviour (V, section 2.1), the pre-flash settings list (Image Aspect 4:3, Picture Mode Natural, IS OFF, Fn FUNCTION stock, as in `docs/releases/e-p1-v2.6.md`), what survives (2.2), stop conditions (section 6), how to go forward again.
- README: "Going back" paragraph (line 106) and the table row "Going back to stock firmware / Not yet tried on a camera" (line 82) updated once D1 is logged; TODO.md line 36; `docs/releases/*` "Recovery" lines point to the new page.
- `bodies/e-p1/NOTES.md`: test-log rows for R1-R8; line 60-61 "Way back (untested anywhere)" closed.
- Spec README (coordinator edit, not written here): row below, and one clash-index bullet.

## 4. Patch sites

**None.** No block-0 byte, no RAM, no block-1 text. T1 is a spec with `"ops": []`.

Rows for `docs/specs/README.md` (for the coordinator to add):

- Claimed free space: `| none (no firmware byte, no RAM, no element, setting, text, Fn value or palette entry; host tools and one zero-op spec) | #6 stock restore (`e-p1-v26-stock`) |`
- Cross-spec clashes: `**Kernel code that the updater runs (#6, `tools/recovery_audit.py`):** only 0x6F1BCD1E (v15-v24) and 0x6F1BAF04 (v25 on) are edited before the decision. #95 stage B (0x6F1A0BC9, 0x6F1A0DA3) and #88 D5 (0x6F222BEC, 0x6F222B61) propose more: each must pass the audit and add its address to `KNOWN_PRE` with its own OK-held camera step.`

Free-space check (2026-12-08, `git pull` at 5be0a9e, every file of `docs/specs/` and the README table read): this spec claims nothing, so it clashes with nothing. It reads, and never writes, the #92 range (tag 0x85D4 indices 4936-4999).

## 5. New settings, menu, text, elements, Fn values

None.

## 6. Risks, stop conditions, rollback

| Risk | Effect | Mitigation / stop rule | Label |
|---|---|---|---|
| Power or card loss while the main block is written | possible permanent brick; other bodies have no rollback | full battery; never open the door; do not start with a low battery; no camera test cuts power here | **I** (E-P1 U) |
| IPL has no updater of its own and block 0 is damaged | no recovery | the reason PRE hooks are frozen to two sites (T3) | **U** |
| Wrong file on the card (wrong model, bad checksum, truncated, two BINs) | refused or wrong file | T2 before copying; one file in `DCOLYMP` | I |
| Out-of-stock saved values after a restore (2.2) | stock live view may freeze | battery out, OK held, flash `e-p1-v26`, set the values, restore again. Updater does not interpret settings (V: only a load before the decision) | I |
| IS ON on a unit with a dead stabiliser | stabiliser step fails, update may abort (0x6F1BBE51) | IS OFF before any update | V branch, I effect |
| `._` AppleDouble or other files in `DCOLYMP` | updater may open the wrong one | T2 warns; delete by name, remount, re-run T2 (do not bulk-delete with `find` on the camera card) | **U** |
| A future kernel hook runs before the decision | OK-held recovery lost | T3 exit 1 | V (path) |

Stop conditions to print in `docs/restore-stock.md`: lamp does not light within a few seconds of OK held; lamp still steady after 10 minutes (the longest observed is U, log it); any blink faster than the done blink; screen black after the blink and a power cycle. In each case do not remove the battery while the lamp is steady unless 10 minutes have passed, then retry once with a freshly verified card, then stop and ask.

Rollback: T1-T4 are host files; revert the commit. The camera's rollback is the restore itself, and going forward is the same updater with `build/e-p1-v26/card/`.

## 7. Test plan (host)

| Test | Checks |
|---|---|
| `test_tools.py`: zero-op spec | `make.build` of `e-p1-v26-stock.json` equals stock hash, writes only `build/e-p1-v26-stock/`, 0 edits |
| `test_card_check.py` | valid stock; stock with one flipped payload byte (BAD); truncated; wrong model with name `E0689999.BIN`; two BINs; `._E0689999.BIN` next to one BIN (warning, exit 0); `--expect stock` against a pinned build (exit 1); card root vs `DCOLYMP` vs file path |
| `test_recovery_audit.py` | `classify` at each boundary: 0x6F1EB8FF / 0x6F1EB900 / 0x6F1ECFFF / 0x6F1ED000 (UPD vs not), 0x6F34A000 - 1 and 0x6F34A000 (SEG), 0xFF-only vs one non-FF byte (FILL vs KERN), 0x6F1BAC81 / 0x6F1BAC82 / 0x6F1BB018 / 0x6F1BB019 (PRE), an op that straddles a boundary, `KNOWN_PRE` accept and reject. Integration: over the repo `builds/` UPD = 0; PRE sets: v15-v24 {0x6F1BCD1E}, v25 on {0x6F1BAF04}; v26 has NORM {0x6F1BB0EA} |
| Mutation | mutmut over `card_check.py` and `recovery_audit.py` (add both to `tools/pyproject.toml` source_paths and their tests to `pytest_add_cli_args_test_selection`). Target: every comparison and boundary constant killed by the boundary rows above; allowed survivors: message text and print layout, each named. Report score and survivors |
| CRAP | per function `comp^2 * (1 - cov)^3 + comp` < 30; `classify` has about 7 branches, all covered, so CRAP = comp. Split `main` if it grows past complexity 10 |
| `release_check.py` | stays at `0 failed, 0 skipped` with the new pinned spec and (D3) the audit row |

## 8. Camera test (owner; nothing here has run)

Spare card formatted in the camera, `DCOLYMP` alone, full battery. Record starting build sha256 and card in each row.

| # | Do this | Pass if | Fail means |
|---|---|---|---|
| R1 | On `e-p1-v26`: Image Aspect 4:3, Picture Mode Natural, IS OFF, Fn FUNCTION stock. Photograph every Custom Menu page, the Fn menu and My Mode 1/2 contents. On the computer: `make.py builds/e-p1-v26-stock.json`, copy, eject, remount, `card_check.py PATH --expect stock` | exit 0, one file, sha256 `5d132d84...` | stop, do not flash |
| R2 | Card in, camera off, hold OK, switch on, release. Time from release to blink (stopwatch) | steady lamp, then about 2 blinks/s; both times logged | no lamp, or fast blink: log it, do not retry blindly |
| R3 | Switch off, on | normal start, no hang | log "no boot"; battery out, OK held, flash `e-p1-v26`, stop |
| R4 | MENU > Setup > FIRMWARE | BODY **1.4** | any other digit: updater wrote less than expected, log |
| R5 | P, A, S, M, one RAW+JPEG each; copy and `cd tools && uv run --no-project --with pillow --with rawpy python -I photo_check.py <card>/DCIM` | 0 errors, no decoder warning | file corruption (stop) |
| R6 | Compare with R1 photos: Custom Menu A, Picture Mode list, Image Aspect list, My Mode 1/2 | stock rows only (no PEAKING / PK LVL / ZEBRA), values equal to R1, Picture Mode and Aspect lists stock | settings lost or changed: log which |
| R7 | Flash `e-p1-v26` again, same steps | BODY 2.6, PEAKING row back with its old value, a film look loads | log |
| R8 | `docs/camera-checklist.md` rows 1-13 on that v26, and OK-held updater once more | all pass | log, regression |
| R9 | **Optional (D2):** repeat R2-R4 starting with Image Aspect XPAN set; then once more after MENU > RESET > ALL RESET on v26 | log whether stock freezes and whether ALL RESET alone makes the pre-flash list unnecessary | recover as in section 6 |
| R10 | Never: cut power during R2 | - | - |

Regression list: README "Flashing"; `docs/camera-checklist.md` rows 1-13; OK-held updater; photo files; settings kept over a power cycle.

## 9. Decide before build

| ID | Decision | Default |
|---|---|---|
| D1 | The owner's proven restore is not in the repo. Supply date, starting build and sha256, lamp times, BODY readback, a photo set; or repeat R1-R6 once | needed for AT1; no release-ready claim without it |
| D2 | Run R9 (stock with XPAN saved, and ALL RESET first)? It risks a live-view freeze (recoverable by section 6) | no |
| D3 | `recovery_audit.py` as its own script or a row of `release_check.py` | own script, called from `release_check.py` |
| D4 | Spec name `e-p1-v26-stock` (series) or `e-p1-stock` | `e-p1-v26-stock` |
| D5 | Updater window bounds 0x6F1EB900-0x6F1ED000 are I. Recompute from a real call-graph walk (om-emu disassembler, #97 L2) and keep the function list | keep the I window; the audit shows 0 hits with room on both sides |
| D6 | Pin the zero-op spec in `release_check.py`? Check `test_release_check.py` for any count of specs first | yes |
| D7 | Other bodies (E-P2, E-P3): same T1 file per body, not part of this issue | no |
