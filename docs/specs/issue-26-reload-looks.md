# Spec: issue #26 (FL-20) reload film looks without restarting, `e-p1-v26-reload`

Written 2026-12-08 from static research. Nothing here is built or camera-tested. Labels: **V** read from the bytes (address given) or from a
camera-passed research note (cited), **I** inferred, **U** needs a camera measurement. "Decide before build" items (section 5) are open
choices, not guesses. Binding input: the owner comment on #26 (2026-12-08): file layout and card standard are decided in #119 (`LOOKS/Lnnnn.LUT`,
LUT1 extended after byte 1024).
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. "v25 op N" = index N in `builds/e-p1-v25.json`.

## 1. Goal and acceptance (from the issue, FL-20)

Re-read the installed look files without a power cycle, only when it is safe. A new set of files is checked slot by slot; a slot whose file is bad
keeps its previous valid state.

| Id | Criterion | Pass if |
|---|---|---|
| AT1 | Reload changed, missing and malformed files | after a reload: the changed slot shows the new look in live view and in the photo, and the new menu name; a bad file leaves that slot as it was; a missing file leaves that slot as it was (documented, D3); the other slots are not disturbed |
| AT1b | Not while busy | a reload requested during capture, card writing, playback, menu or card removal never changes a table (no mixed old/new look in one photo, no corrupt file, no hang) |
| AT2 | Negative and fallback | no card, card without `LOOKS/`, unformatted card: no hang, no change, no error screen; with the feature unused the camera is as v25 |
| AT3 | Regression | `docs/camera-checklist.md` rows 1-13; boot-time load as v25 (rows 4, 5, 10); `tools/photo_check.py` 0 errors on a shoot that includes reloads |
| AT4 | Evidence | sha256 of stock and build, test log in `bodies/e-p1/NOTES.md`, readings in `research_notes/E-P1 SD loader/reload/README.md` |

Non-goals: new look sections (#119), more than six looks (#27), a new persistent setting (FR2: none; the trigger state is RAM only), editing look
files on the camera.

## 2. Facts (reuse, do not re-derive)

| Fact | Value | Label |
|---|---|---|
| Loader = run-once function `C` at 0x6F1B300C (trampoline 0x6F1B3000, v25 op 94, 1075 B, block-0 0x21BE0). Hook 0x6F52FB4E (0x39E72E, v25 op 5) jumps to it at the top of every mov-task pass | `release-2.3/loader6.s`, v25 ops | V |
| Gate bytes: run-once flag **0xAF1B3920** (stock 0xFF; 0x6F1B3920-0x6F1B392F all 0xFF, no 32-bit word in block 0 points there, scanned 2026-12-08); the loader clears it at `G2` before the first read; card mounted = u16 0x602090CC != 0 | loader6.s; scan | V |
| Mount flag 0x602090CC is written only by the sector layer: 1 by mount 0x6F222B68 (store at 0x6F222BEC), 0 by unmount 0x6F222B23 (store at 0x6F222B61). Unmount is sector-op 1, called through the media command table (0x6F21E580, from the dispatcher 0x6F21DD79, which has 21 callers). **Which event (cover switch, card error) triggers it is not traced** | disassembly | V (stores), U (trigger) |
| mov task: loop 0x6F52F9A3, stack 2,368 B, created at 0x6F1BB27D. Wrapper 0x6F52FB4E (only caller 0x6F52F9AE) runs the hook, then waits on event flags 0x0AD7D861 with the time-out in **0x6025D328**: **60 ms in live view through-run**, -1 (forever) after THROUGH_END, at task init and at 0x6F530A15. In a menu or playback the task sleeps and the hook runs only when an event wakes it | stage-0 README, overlay.md Q4; wrapper bytes re-read (`mov (0x6025d328),d1` at 0x6F52FB57) | V |
| The loader already runs in the mov task, at the top of a pass, with live view starting, on the camera (v23-v25, Yes) | README table | V (camera) |
| Live-view jobs are submitted by the mov task, so a loader run in that task does not overlap them | buffered-path.md | I |
| The loader writes: tone curve (stage-2 table 0x6F2FE374 + 0x200 k and curve2), wheel, matrix, WB pair, settings row, vignette record, menu-name record; each to the cached address and its uncached alias (UNC 0x40000000). **No lock, no call between two slots except the file RPC** | loader6.s | V |
| Curves are rebuilt and re-uploaded every job (0x6F1F47FA), the Pop-Art matrix every job, the WB pair before every still; the wheel, global saturation, sharpness and noise filter are **cached** and only recomputed when their key changes. The loader ends with `call 0x6F1F74F7,[],4` which clears the three caches (0x601F665C/70/84): 60 bytes of RAM, no lock | buffered-path.md | V (code), I (effect on a later reload, U on the camera) |
| A file is checked whole before anything of it is copied; an invalid file leaves the slot untouched; a file that is not found (`status != 0`) is skipped without an error | loader6.s `CHK`..`COPY`, `NEXT` | V |
| **Name block only writes over the stock pointer**: `cmp d1,d0 ; bne DONE` where d0 = `(a1)` (text entry) and d1 = `(40,a3)` (stock pointer). After the first load `(a1)` = the name buffer `(32,a3)`, so a **second run never updates the menu name** | loader6.s lines `NAM`..`DONE` | V |
| A slot with a file but no name flag keeps whatever name was loaded earlier (same cause) | loader6.s | V |
| RPC `0x6F1BC9E7` is used from any task; it blocks until the file task answers, which serialises everything sent to it. Direct callers of the directory and file layers (0x6F21xxxx media code, 0x6F52F1D8, 0x6F1E27BC) do **not** go through the file task | file-api.md Q2 | V (RPC), U (no FAT lock) |
| UI-idle test used by the Fn builder (#28 `fn_gate`): `(0x6018DD3C) == 0`, ctx 0x60244248 `u16 (ctx+6)` in 1..40 and `(ctx + 8n) == 0x6F4B18A0` (top table = the shooting state). Readable from the mov task | #28 spec 2.1 | V (code) |
| Post-shot busy state 0x60244851 (1 -> 2 after a shot, back to 0 later; exact effect unknown) | burst-block.md | V (address), U (meaning) |
| Free Fn value id **2171** (absent from the function table 0x6F3E94B0 and from every list; 2172-2176 too). **177 is taken by #30 (PANEL).** #28 vets donor elements for at most 4 consumers (#50, #51, #66, #71) and a list of 15 | #31 spec, #28 spec 3.1, 3.5 | V |

## 3. Design

### 3.1 One idea: the trigger only sets a flag; the mov task does the work

Reload = the boot loader run again, in the same task, from the same hook, at a moment the gate calls safe. Nothing new talks to the card or to the tables.

FLAG (0xAF1B3920) gets three values; the byte after it is a pass counter:

| FLAG | Meaning |
|---|---|
| 0xFF | boot: run at once when the card is mounted (as v25, unchanged) |
| **0xFE** | reload requested: run when the gate passes |
| 0 | done, idle |

CNT = byte 0xAF1B3921 (stock 0xFF, no reference). A trigger writes both with one halfword store `0x28FE` (CNT = 40, FLAG = 0xFE) to 0xAF1B3920 (little endian).

### 3.2 Triggers

| Trigger | How | Cost |
|---|---|---|
| **A. Card re-mount (automatic)** | in the gate: `mounted == 0` and FLAG == 0 -> store 0x28FE. When the card is back, FLAG 0xFE runs the gate. No new hook site (poll in the existing pass). Needs the mount flag to fall on card change (**U**) | about 20 B |
| **B. Fn value 2171 "RELOAD LOOKS" (explicit)** | a row `{2171, 0, h}` in #28's FNTAB; `h(ctx)` = one halfword store 0x28FE to 0xAF1B3920. Runs in the Fn release handler after #28's `fn_gate`. Needs #28 and a fifth donor set (D6) | about 12 B + 1 FNTAB row + donor edits |
| C. Menu row or long press | rejected for now: a menu row is a setting (no action kind found); long press needs #32 | |

### 3.3 The gate (new first lines of `C`, about 100 B)

```
C:  if mounted == 0:                       # u16 0x602090CC
        if FLAG == 0: store 0x28FE (re-arm, trigger A)
        return
    if FLAG == 0: return                   # idle: three instructions, as v25
    if FLAG == 0xFF: goto RUN              # boot path, unchanged
    # FLAG == 0xFE: reload requested
    if *(u32*)0x6025D328 != 60: CNT = N; return          # not in live view through-run (menu, playback, capture, sleep)
    if not UI_IDLE: CNT = N; return                        # #28 fn_gate tests 1-4 (no menu, modal or strip open)
    if *(u8*)0x60244851 != 0: CNT = N; return              # post-shot busy (optional, D4)
    CNT -= 1 ; if CNT != 0: return                         # N consecutive quiet passes (D2)
RUN: (the loader as in v25: G2 clears FLAG, per-slot read, validate, copy, cache clear)
```
Because the mov task is the one that handles THROUGH_END, no capture starts while the gate runs inside it (I); the counter makes sure no capture, no menu and no
shot was in progress for N passes before the first table store (N = 40 is 1.3 to 2.4 s at 30 fps and at most 60 ms per pass: D2).

### 3.4 Loader changes (source diff against `loader6.s`, applies equally to `loader7.s` of #119)

| # | Change | Why | Size |
|---|---|---|---|
| P1 | the gate (3.3) in front of `G1` | trigger, safety | about 100 B |
| P2 | name block: accept `(a1) == (40,a3)` **or** `(a1) == (32,a3)`; when flag 32 is clear and `(a1) == (32,a3)`, write `(40,a3)` back (stock name) | second run updates the name; a file without a name loses the old one | about 24 B |
| P3 | keep `(52,sp)` (files loaded) and `(56,sp)` (any bad) into 0xAF1B3922 / 0xAF1B3923 before `add 60,sp` | owner-visible result, for #49 overlay or a test canary (D4) | about 10 B |

Everything else is untouched: validation order, ranges, the cache-clear call, DESC, neutral tables. Total growth about 135 B: loader6 1075 -> about 1210 B (limit
0x6F1B37FF, 2,048 B). On `loader7` (#119, about 1,400 B) the sum stays under 2,048 B.

### 3.5 Slot-by-slot behaviour on a reload (what the owner will see)

| Case | Result |
|---|---|
| file changed and valid | new look; menu name updates (P2) |
| file bad | slot keeps its last state (the previous valid look, or the built-in look if never loaded), error flag set |
| file removed (or card without `LOOKS`) | slot keeps its last state until restart (**documented fallback, D3**) |
| file without name flag | menu name goes back to the built-in name (P2) |
| card pulled during the run | status 0x0D0E from the RPC: slots read so far are done, the rest untouched; the loop ends (#119 breaks on a non-0x0E0C status; loader6 would continue and get the same error per slot, harmless) |
| tables half-written | not possible per slot inside the gate (no yield between the checks and the copies, V); between slots the set is mixed old/new, which FR1 allows ("independent slots") |

## 4. Patch sites and build

Spec **`builds/e-p1-v26-reload.json`** (new, never a modification of another spec). Base = `e-p1-v25.json` (loader6; **start here, not on #119**, so the reload risk is isolated; the
same source diff is later re-applied on the #119 loader as `e-p1-v26-lutcard-reload`, D5). Written by `research_notes/E-P1 SD loader/reload/build_reload.py`
(pattern of `E-P1 screen aids/build_sa.py`: loads the base, asserts every `expect`, replaces one op, writes the spec; no pin until tested).

| # | Address | Block-0 offset | Stock (v25) -> new | Size |
|---|---|---|---|---|
| 1 | 0x6F1B3000 | 0x21BE0 | v25 op 94 (1075 B) -> `loader8.s` = loader6 + P1-P3. Same 12-byte head, entry 0x6F1B300C. `expect` = old op bytes + 0xFF for the growth | about 1210 B, hard limit 0x6F1B37FF; tail bytes 0xFF in stock (V) |
| 2 | 0xAF1B3921 (0x6F1B3921) | 0x22501 | 0xFF -> 0xFF (CNT; the image value is irrelevant, boot does not read it) | 1 B, no op, claim only |
| 3 | 0xAF1B3922-3923 | 0x22502 | 0xFF (P3 result bytes) | 2 B, claim only |
| 4 | 0x6F332200 (option B only) | 0x1A0DE0 | 0xFF -> `h` (C, `*(volatile uint16_t*)0xAF1B3920 = 0x28FE`) linked by `build_fnb.py` | <= 64 B (0x6F332200-0x6F33223F) |
| 5 | #28 FNTAB row, value list, donor ops (option B) | per #28 | `{2171, 0, h}`, text "RELOAD LUTS" (11 chars) in the free text slot 456 or GUI text of #50/#51 | per #28 |

No new hook site: 0x6F52FB4E stays as in v25 (chain 0x6F1B3000 -> peaking). In a merge with s0 the same op is `SD_BODY`; the gate sits inside it.
Free-space check (2026-12-08, all `builds/*.json` and `docs/specs/*.md`): 0x6F1B3921-0x6F1B3923 and 0x6F332200-0x6F33223F are 0xFF in stock, no op touches them, no spec claims them. The loader range
0x6F1B3000-0x6F1B37FF is claimed by #119 for the same op (not a clash in bytes; one of the two builders must be the source of the op, D5).

## 5. Decide before build

| # | Decision | What decides it |
|---|---|---|
| D1 | Triggers in the first build: A only (card), A + B (card + Fn) | owner. Proposal: R1 = A only (no UI work, tests the gate), R2 adds B |
| D2 | N (quiet passes) and whether 0x60244851 is in the gate | camera test step 9 (shoot, then reload at once, 20 times); proposal N = 40, include 0x60244851 |
| D3 | A removed or bad file: keep the last state (proposed) or restore the built-in look. Restore needs a copy of the built-in tables: **not found** (the built-in values exist only in the image; reading them back from flash at run time is U; RAM for a copy of 6 x about 1.2 KB: not found) | owner |
| D4 | Feedback that a reload happened or failed: none (the look changes) / the FIRMWARE digit (no) / an overlay text from #49 reading 0xAF1B3922-3 / a one-shot sound (not found) | owner; depends on #49 |
| D5 | Base: v25 loader6 (proposed for the first camera test) and later the same diff on the #119 loader; or wait for #119 | coordinator, owner |
| D6 | Fn value 2171 needs a fifth donor set and a list of 16 (the #28 reference list is 15; 11 entries camera-passed, more U). Take it from #28's spare range or drop an unbuilt consumer | #28 owner |
| D7 | Whether the mount flag really falls on card removal and returns on insert, and what the mov task does with the cover open (does the hook run?) | camera step 3; fallback trigger: `0x60240F94` (media state, I) or the Fn trigger only |
| D8 | Cost of one reload in live view (frozen frames): the #119 scan probes up to LSCAN names, each one RPC | camera step 4; #119 D1 |
| D9 | `60` on 0x6025D328 as the "live view" test is reused from peaking and stage 0 (V). Is the E-P1 LCD-only (no EVF/HDMI) assumption needed? | none: the gate does not draw |

## 6. Test plan before the camera

1. `build_reload.py`: asserts `expect`, loader <= 0x6F1B37FF, ops 2-3 are claims only (no op), 0x6F332200 range 0xFF (option B), no overlap with any other op or spec range; writes the spec. pytest `test_build_reload.py`: op set = v25 ops with op 94 replaced; the head 12 bytes equal v25's; `python3 -I tools/make.py builds/e-p1-v26-reload.json` differs from stock only at the listed sites.
2. Simulator (`mn10300-elf-run`, rig of `E-P1 2.6 stage 0/test/`; fakes for `0x6F1BC9E7` serving fixture files by name, `0x6F1F74F7`, and the words 0x602090CC / 0x6025D328 / 0x6018DD3C / 0x60244248 / 0x60244851). Cases: boot (FLAG 0xFF, mounted) runs at once and equals the loader6 run byte for byte (differential test); FLAG 0 and mounted: no read; unmounted + FLAG 0 -> 0x28FE; unmounted + FLAG 0xFF stays 0xFF; 0xFE with time-out -1 / 60 / 59, UI not idle, busy 1: no read and CNT reset; 0xFE with 39 quiet passes: no read, 40th: one run; second run with a changed file updates curve, wheel, matrix, WB, settings, vignette record **and name** (P2); file without name flag restores the stock pointer; bad file leaves the slot; removed file leaves the slot; card gone mid-run (status 0x0D0E): later slots untouched; d2/d3/a2/a3/sp preserved; no write outside DESC data, the 0xAF1B392x bytes and the caches.
3. Mutation: throwaway text mutator over `loader8.s` (flip each branch, each constant including 0x28FE, 0xFE, 60, N, drop each gate test and each P2/P3 line) run against the simulator tests; builder with the repo's `mutmut` setup (`tools/pyproject.toml`). Expectation: every gate test has a killing case; report score and each survivor as a missing test or an equivalent mutant.
4. CRAP (threshold 30): split the asm into `gate`, `ui_idle`, `run`, `name_block`; each complexity <= 10 and every branch covered by a simulator case; report per routine.
5. `python3 -I tools/release_check.py` for the new build.

## 7. Camera test checklist (owner; set Picture Mode to a stock entry before flashing; flash with OK held as always; one build at a time)

Set up: English, RAW+JPEG, tripod, fixed light. Two card sets: A = ART1-6 files; B = the same with ART3 changed (very different curve, name `TESTB`) and ART4 corrupted (one byte of the curve flipped above 1023).

| # | Do | Pass if |
|---|---|---|
| 1 | Flash `e-p1-v26-reload` (R1); FIRMWARE | BODY as v25's digit; start-up time as v25 |
| 2 | Card A at power-on; shoot ART3; menu names | as v25 (boot path unchanged) |
| 3 | **D7:** with the camera on in P live view, open the card door, wait 5 s, close it | no hang. After the door closes: live view returns |
| 4 | Swap to card B (door open, change card, close). Time to the new look; phone at 240 fps on the LCD | within about N passes + the freeze; the freeze is under 0.5 s (D8); ART3 now shows `TESTB` and the new look in live view and in a photo; ART4 unchanged (bad file) |
| 5 | Swap back to card A | ART3 returns to the card-A look and name; ART4 as card A |
| 6 | Card B again, then a card with no `LOOKS` folder | slots keep the last loaded looks; no error screen; no hang (D3) |
| 7 | Open MENU during the 1.5 s wait after a swap; stay in the menu 10 s | no change while the menu is open; the reload runs after leaving (**U**: the hook runs only when an event wakes the task) |
| 8 | Half-press and shoot right after a swap (3 times), then a burst-capable look in a stock mode | photo saved, `photo_check.py` 0 errors, look is all-old or all-new in each photo |
| 9 | **D2** (R2 only; never open the card door while the lamp blinks): shoot RAW+JPEG with a vignette look (slow save), press Fn = RELOAD LOOKS at once and again during the card-lamp blink, 20 times, card A and B alternating | no corrupt file, `photo_check.py` 0 errors, every photo all-old or all-new; if any mixed photo appears raise N or add the busy byte |
| 10 | Playback a photo, swap the card, return to live view | reload runs after live view starts; playback unaffected |
| 11 | Power off and on with card B | boot-time load shows B (ART3 `TESTB`) |
| 12 | (R2 only) Fn = RELOAD LOOKS; edit files on a PC, return the card, press Fn in P live view; also press it in ART, iAUTO, MENU, playback, during half-press | looks change within about 1-2 s in live view; in MENU, playback and half-press nothing happens and no hang (item 0 skips #28's grey test, so ART and iAUTO live view also work: **U**) |
| 13 | Checklist rows 1-13 on the build; `tools/photo_check.py` | all pass, 0 errors |

Regression: `docs/camera-checklist.md` rows 1-13; hold OK at power-on: the updater still runs (the loader is after the update decision, V).

## 8. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| The still pipeline reads tables while the loader writes them (other task) | one photo with a mixed look | I; the gate (quiet N passes, UI idle, optional busy byte) is the guard, step 8-9 the test |
| The card layer is used by other tasks without a lock | wrong read or hang during the RPC | U; the loader is read-only |
| Mount flag does not fall on card change | trigger A never fires; use B | U (D7) |
| Reload freezes live view for the scan time | visible stall once | U (D8) |
| Parameter caches not cleared early enough for live view | preview shows the old wheel/sharpness until a mode change | I; the loader clears them (V); camera step 4 |
| Name record written in place while the GUI draws it | one frame of a torn name | I, cosmetic (gate: no menu open) |
| P1 gate bug lets a reload run at boot twice | extra read at start-up | I; simulator differential test |

Rollback: hold OK at power-on with v25 (or stock) alone in `DCOLYMP`; the loader sits after the update decision 0x6F1BB018 (V). Removing the card trigger: the build without op 1's gate is v25.

## 9. Effort

M. Code is small (about 135 B asm, plus 12 B for the Fn handler). The work is the simulator rig (reuse), the gate tests and the camera steps 3, 4, 7-9 that decide the two unknowns (mount flag on card change, still-pipeline overlap). The Fn trigger waits on #28.
