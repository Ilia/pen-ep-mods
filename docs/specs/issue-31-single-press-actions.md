# Spec: issue #31, configurable single-press actions (CT-04): `e-p1-v26-fnsp`

Issue: https://github.com/Ilia/pen-ep-mods/issues/31 (CT-04). Prerequisites in the issue: CT-01 (#28), CT-10 (#37, folded in below). Follow-ups that reuse this design: #32 long press, #33 double press. Parallel: #29 (more buttons).
Builds on `issue-28-fn-builder.md` (one Fn builder: DISP at the release hook 0x6F3B7A67, FNTAB, `fn_act(value, ctx)`), `issue-29-extra-buttons.md` (arrow release hooks) and `issue-32-long-press.md` (key-post tap 0x6F1C201F, timer API). It does not redefine their tables or hooks.
Date 2026-12-08. Static research, nothing built, nothing flashed. Labels: **V** read from the bytes (address given) or from a verified note, **I** inferred, **U** needs a camera measurement or an owner choice.
Block 0 runtime base 0x6F191420; block-0 offset = address - 0x6F191420. "ar5p op N" = index N in `builds/e-p1-v26-ar5p.json` (352 ops). Stock = `firmware/OLY_E_068_1402_0000_0000.BIN`.

## 0. Verdict

**Feasible; effort S for the Fn button, M if the generic STEP helper is added.** Single press on Fn already works in two ways, and #31 adds almost no code:

1. **New actions (rows)** fire **at release**, once, from the release handler's code-0 path. That is v25's hook, generalised by #28 (DISP / FNTAB). #31 adds the *contract* (fire once, no repeat, no double dispatch, safe contexts) and its tests.
2. **Native actions need no code at all.** The stock press handler turns any value of the table 0x6F3E94B0 into the event `0x0200<code>`, and the default shooting table 0x6F4B1988 has a handler record for ISO, WB, metering, flash, AF, drive, IS and more (V, section 2). The E-P1 just does not list those values for Fn. Adding the value id to the Fn list (data only: value list, name element) makes Fn open the same panel the arrow keys open. This is "native action dispatch where available" from the issue's plan. Camera proof is still needed (**U**).

Other buttons: the left arrow (79) and key 0x112 (74) already have value lists; up, down, right, OK have none (V). Their firing sites are #29's. The press-detection design for #32 / #33 is in 3.5.

## 1. Goal and acceptance (from the issue and its folded-in comment)

| ID | Criterion | Pass if |
|---|---|---|
| AT1 | Press, release, hold, rapid repeat, in shooting / menu / playback | **new action (row):** one press-release gives exactly one action, at release; a 3 s hold gives one; 5 presses in 2 s give 5; none at press or while held. **Native action:** one press gives exactly the stock event once, at press, as the arrow key does. No other button event is swallowed |
| AT2 | Negative / fallback | in iAUTO, ART, SCN, movie, MENU, playback, Live Control, magnify, during half-press: no change, no hang, no other setting changed; an unbuilt or unknown stored value does nothing; Fn = any stock value = stock |
| AT3 | Regression | `docs/camera-checklist.md` rows 1-13; Fn PICTURE MODE as v25; `tools/photo_check.py` 0 errors |
| AT4 | Evidence | sha256 of stock and build, readings, open items in `research_notes/E-P1 single press/README.md` and `bodies/e-p1/NOTES.md` |
| CT-10 | (from #37) | with nothing assigned every button, dial and stock Fn value is stock; every new action is an opt-in value; Custom Reset returns Fn to FACE DETECT |

Non-goals: long and double press (#32, #33), new buttons (#29), a new persistent setting (FR2: none; setting 71 already persists), a toast, LUT actions, movie.

## 2. Facts (reuse, do not re-derive)

| Fact | Where | Label |
|---|---|---|
| Key to setting: `0x0D->71` (Fn), `4->72`, `0x112->74`, `5->77`, `6->78`, `7->79`, `8->80`. **Only 71, 74, 79 have a value-list record** (71: `362 162 121 2123 129 33 2097 178 418 2000` at 0x6F4A4800; 74: `2053 2166-2170`; 79: `424 426 2 24 418 429`). 72, 77, 78, 80 have none | 0x6F3E9470; scan 0x6F4A1900-0x6F4A8E00 | V |
| Events: press `code or 0x02000000`, release `code or 0x02010000`, built by 0x6F1C1FC8 and posted through **0x6F1C201F** (all key events). `0x0202xxxx` is a level change of a switch or dial, **not** a repeat. No word `0x0202000D` to `0x0207000D` exists in the image; `0x0200000D` 39 words, `0x0201000D` 12. So a held button gives one press and one release | #32 s2.1; scan 2026-12-08 | V |
| Fn press record `{0x0200000D, 0x6F3B78E1}` and release `{0x0201000D, 0x6F3B7A3C}` (8-byte form) in 0x6F4B3480, 0x6F4B3B7C, 0x6F4B3ED8. Function-level events go to 16-byte records `{event, 1, handler, 0}`; result 0 of a handler = consumed | read; dispatcher 0x6F3D8069 | V |
| Press handler 0x6F3B78E1: function code from 0x6F361C5E(13) at 0x6F3B7938. **Code 0 returns 0 at 0x6F3B79CA** (pending word 0x60243E58 = 2000). **Any other code**, after the state checks 0x6F3C8A31 and 0x6F37CA15: pending := value of the code (0x6F361DAB), `d2 |= 0x02000000`, **returns the event `0x0200<code>`** (0x6F3B79C0-0x6F3B79D3). Release handler 0x6F3B7A3C: gates `0x6F37E1CC(256)` and `(122)`, then code at 0x6F3B7A64, **return point 0x6F3B7A67**; code != 0: `d2 |= 0x02010000` (0x6F3B7A96), event `0x0201<code>`; code 0: tail 0x6F3B7A9C | disassembled | V |
| **Default shooting table 0x6F4B1988** (16-byte records, end at 0x6F4B1E48) holds the press handlers of the direct functions: ISO `0x020001A0` 0x6F4B1BB8 (handler 0x6F3C4174), WB `0x02000106` 0x6F4B1C08 (0x6F3C441E), metering `0x02000107` 0x6F4B1B28 (0x6F3C5AA7), flash `0x02000103` 0x6F4B1AD8 (0x6F3C3CDF; release 0x02010103 at 0x6F4B1AE8), AF `0x0200010B` 0x6F4B1B38 (0x6F3C5B6C), drive `0x02000111` 0x6F4B1B48 (0x6F3C3E02), IS `0x0200013C` 0x6F4B1D68 (0x6F3C8857), and the Fn functions 0x113, 0x137, 0x151, 0x150, 0x123. The arrow events `0x02000005-8` are in the same table (0x6F4B19F8-0x6F4B1A28). Of the 52 values in 0x6F3E94B0, 43 have a press record there (none for 162, 246, 0, 34, 63, 70, 153, 99, 2000) | dump of the table, 2026-12-08 | V |
| Value to code table 0x6F3E94B0, 52 records, one id space for all buttons. **Absent (free): 174, 175, 176, 177, 388, 396, 2171-2176.** Values 36, 424, 426 share code 0x10B; 2062 shares 0x109 with 1 | read | V |
| Row label GUI of the setting names (element of the item, 2nd record `{8,45,6,16,GUI,...}`): ISO item 9 = **151**, WB 12 = **435**, metering 2 = **136**, flash 24 = **132**, drive 2053 = **707**, IS 429 = **157**, IMAGE ASPECT 396 = **452**, left-arrow row 79 = 509. Text content not decoded | item to element table 0x6F4616D2 + element records | V (ids), U (how they read in the picker) |
| #28 (read, not yet built): hook 0x6F3B7A67 -> DISP: code != 0 -> stock path `jmp 0x6F3B7A6C` (so **native values never enter DISP, GATE or FNTAB**); code 0 -> `fn_dispatch(ctx)`: value in FNTAB -> `fn_gate` + handler, return to the stock tail; else chain to R (PICTURE MODE). Value list: 15 slots, 9 stock + 174 + 4 consumers + OFF. Donor elements for names: four B-role (2262, 2263, 1565, 1564), R-role 337, 343, 712, 334 (+ 335 spare); #66 takes 1565, #50 2262, #51 2263, #71 1564 | `issue-28-fn-builder.md` s2-s3 | V (that spec's reading) |
| GATE (v25) = depth 0, ctx singleton 0x60244248, top table 0x6F4B18A0, settings 65 and 168 == 0, item not greyed (0x6F35D71F), `0x6F3BA35A() == 0x6F4B1988` | ar5p b0 | V |
| Stock stepper 0x6F394534(item) (next) / 0x6F39445D (previous), frame `[d2,d3,a2,a3],92`, returns **128 if the item is greyed**, handles kind-1 and kind-2 items, sets through 0x6F39524F(item,value). Live Control items (V, #66): `35 12 2053 429 396 14 24 9 2 36 362 122` | disassembled | V |
| Timer 0x6F29E528(1, ms, cb, arg) = 10 ms countdown list, 16 slots, cancel 0x6F29E549; stock posts events from timer callbacks through the deferral 0x6F29D48C. Live-view chain 0x6F52FB4E every pass (<= 60 ms). No free-running tick found | #32 s2.2 | V (code), U (real period) |
| Press filter: while flag 0x60189828 is 1, a `0x0200` press of keys 5-8 is dropped (200 ms hold-off after an arrow event) | #32 s2.1 | V |
| 12 to 15 entries in the Fn assignment screen: the picker shows one value at a time at fixed positions, so the count does not change its layout | #28 s2.2 | V (code), U (camera) |

## 3. Design

### 3.1 One firing point per control (so nothing fires twice)

| Control | Action kind | Fires | By | Hook |
|---|---|---|---|---|
| Fn, value in 0x6F3E94B0 with a press record (**native**) | stock function | at **press**, as stock | stock press handler returns the event, the shooting table runs the handler | none (data only) |
| Fn, new value in FNTAB (**row**) | #50 / #51 / #66-S / #71 handlers | at **release** | #28 DISP, `fn_act` | 0x6F3B7A67, one writer (#28) |
| Fn, 174 (**strip**) | PICTURE MODE | at release (posts OK) | R / GATE / BODY / H | v25 (via #28 chain) |
| left arrow (79), 0x112 (74) | native values already listed; new values later | per #29 | #29 step 2 release call-site hooks | #29 |
| any other key | none in v1 | | #29 step 4 / #32 key-post tap | 0x6F1C201F |

Rules that make "no double dispatch" true:
1. **A value is served by exactly one path.** A value with a function code (native) takes the stock press path and is never in FNTAB; a FNTAB value has no code (V: absent from 0x6F3E94B0), so the release handler reaches the hook only for it. The builder asserts FNTAB values and native values are disjoint.
2. **A row action returns to the stock tail (result 0)**, which consumes the release event (V). A strip posts exactly one OK press (flag protocol of v25, camera-passed).
3. **No repeat exists** (section 2), so a held key is one press and one release; nothing needs a debounce or a timer for single press.
4. **The release hook is gated** by the stock gates 0x6F37E1CC(256) and (122) and by `fn_gate`. A press in MENU, playback or Live Control reaches other state tables, which have their own Fn records (0x6F4B146C, 0x6F4B3774, 0x6F4B49C4), and the hook never runs there (V tables, I behaviour; camera step 8).
5. **Single press waits for nothing.** Long press (#32) and double press (#33) must not add delay to a button that has no long or double row (see 3.5).

### 3.2 Action kinds

| Kind | What it costs | Gate | Notes |
|---|---|---|---|
| NATIVE | a value-list entry, a name element, optionally a row-value element; **0 B of code** | the stock tables (event only handled in the shooting state) | the value must have a press record in 0x6F4B1988 (builder asserts). Candidates in 3.3 |
| ROW | one FNTAB row + a C handler in the consumer's own range (#28 3.3) | `fn_gate` | toggles, steps, calls; #50, #51, #66-S, #71 |
| STRIP | v25's R / GATE / BODY | v25's GATE | PICTURE MODE only |
| STEP (helper) | about 60 B of C, one wrapper per item | `fn_gate` with the item (greyed test) | `act_step(item, wrap)`: `0x6F394534(item)`; if it returns != 128 and the value did not change and a wrap value is given, `0x6F39524F(item, wrap)`. First consumer: #66-S (item 396, wrap 1). Any Live Control item can be stepped without opening its panel, if the owner prefers cycling to a panel. **Not built by #31** unless D2 says so; the code is #66-S's |

### 3.3 Native candidates (all V from the tables; none is in the E-P1 Fn list today)

| Value | Function | Code | Press record, handler | Name GUI (row label) | Recommendation |
|---|---|---|---|---|---|
| 9 | ISO | 0x1A0 | 0x6F4B1BB8, 0x6F3C4174 | 151 | first probe (arrow up default) |
| 12 | WHITE BALANCE | 0x106 | 0x6F4B1C08, 0x6F3C441E | 435 | yes (arrow right default) |
| 2 | METERING | 0x107 | 0x6F4B1B28, 0x6F3C5AA7 | 136 | yes (left-arrow list) |
| 24 | FLASH | 0x103 | 0x6F4B1AD8, 0x6F3C3CDF | 132 | yes (left-arrow list) |
| 424 | AF mode | 0x10B | 0x6F4B1B38, 0x6F3C5B6C | 509 is the arrow row, not a name: choose a text, U | yes; 426 and 36 map to the same code, offer one |
| 2053 | DRIVE | 0x111 | 0x6F4B1B48, 0x6F3C3E02 | 707 | yes (arrow down default) |
| 429 | IMAGE STABILIZER | 0x13C | 0x6F4B1D68, 0x6F3C8857 | 157 | yes (left-arrow list); not useful on a no-IBIS body, owner decides |
| 14, 35, 40, 41, 50-59, 1, 3-5, 150, 398, 2166-2170 | unknown functions | | records exist | | **not offered** without a probe of each (D3) |

Values already in the stock Fn list (362, 129, 33, 418, 2123, 2097, 178, 121, 162) are untouched.

### 3.4 What a native value needs (per value, builder `features/*.json` of #28 with `"handler": null`)

| Piece | Content | Label |
|---|---|---|
| value list entry | u16 value, before 2000 (order D4); record 71 size 0x6F4A480C = 2 x entries | V mechanism (v25 ops 153, 165) |
| B pair `{value, element}` (picker name, 178,71) | donor element = copy of ar5p element 594 `0300 GUI b200 4700 0000 0000 2200 0000 ffff ff06 0000 0000` with the GUI of 3.3 | V mechanism, U look |
| R pair (row value) | optional; without it the row value is blank (as 712 / 334 are today) | V |
| A / C pairs | none (no icon, no help line; no free help text exists) | V |
| FNTAB row, DISP, hook | **none** | V |

### 3.5 Press-detection layer for #32 and #33 (design only, no code in #31)

The state each gesture needs, and where it lives:

| Piece | Source | Used by |
|---|---|---|
| Down / up of every key, in order, exact | the key-post tap 0x6F1C201F (#32 `lp_key`; shared stub with #51, #29-4) | #32, #33 |
| Down / up of **Fn only**, in the UI task, with context gates | the two release / press handler returns: UP 0x6F3B7A67 (#28 DISP), **DOWN 0x6F3B7938** (`82 aa 00 c9 05`, mirror of UP, written by no build) | #31 rows; #32 / #33 alternative to the tap |
| Clock | timer 0x6F29E528 kind 1 (10 ms steps, callback via 0x6F29D48C); or the live-view pass counter (<= 60 ms, live view only) | #32, #33 |
| Dispatch | `fn_act(value, ctx)` of #28, deferred to a task | all |

Coupling rule (the one thing #31 must fix now): a button with a long or double row must not fire its single action at release unconditionally. #32 / #33 add **one call at the top of `fn_dispatch`**: `if (gesture_pending(key)) return 0;` (swallow, the gesture layer fires or replays). For a button with no gesture row the call returns 0 at once, so **no delay is added**. Natives fire at press, so a gesture on a native-assigned key needs #32's mode D (hold the press back) and is refused for hold-type codes (#32 s3.2). Until #32 exists nothing in #31 changes.

Reuse checklist for #32 / #33: key code and event pair (V), release and press sites (V), one-shot timer and cancel (V), deferral (V), "result 0 consumes" (V), flag byte pattern 0xAF1B4AA0 (V, camera-passed), table for assignment of long / double (not in #31: FR2, each needs a place to store the value, decide there).

## 4. Patch sites (new spec `builds/e-p1-v26-fnsp.json`)

Base: the `e-p1-v26-fnb` build of #28 (F0), plus feature descriptors. If #28 is not built yet, the native stage can use ar5p directly with the v25 Fn ops re-emitted by the same `emit_list` (do not edit v25's ops by hand).

| # | Address / offset | Change | Size | Label |
|---|---|---|---|---|
| 1 | value list 0x6F331400 (#28 s4 row 2) | + the chosen native values (u16 each), OFF last; record 71 size and pointer re-issued by #28's builder | 2 B each | V (mechanism) |
| 2 | picker list B (#28 row 6, 0x6F331460) | + `{value, donor}` pairs | 4 B each | V |
| 3 | donor elements (B: 2262, 2263, 1565, 1564 of #28 3.5; further ids after the reference scan D5) | 24 B record `0300 GUI b200 4700 ...`, GUI from 3.3 | 24 B each | V (mechanism) |
| 4 | optional R pairs (#28 row 8, 0x6F3314E0) and R donors (337, 343, 712, 334, 335) | `{1, value, element}` + GUI edit | 12 B + 2 B each | V |
| 5 | version / start-up ops | as ar5p | | V |

Nothing else changes: no hook, no FNTAB row, no stub, no RAM. **Capacity:** #28's run has 15 value slots (9 stock + 174 + 4 consumers + OFF) and four B-role donors, one per consumer. With only F1 (396, donor 1565) built, three B donors are free, so **three natives fit**; more need the reference scan (D5) and a longer value list (0x6F332000-0x6F3321FF is claimed below). D1 picks the set.

## 5. New settings, menu, text

None. No new setting. The Fn row and picker come from the #28 builder; names are existing GUI texts (3.3). No block-1 edit.

## 6. Builder and tests (before any camera)

1. Feature files `research_notes/E-P1 Fn builder/features/native_*.json` (value, `handler: null`, `name_gui`, optional `row_gui`) + the #28 builder. One spec, `builds/e-p1-v26-fnsp.json`, written by the coordinator. `make.apply` + `make.verify` clean is a hard stop.
2. pytest `test_native.py` (reads the stock image): every native value is in 0x6F3E94B0, has code != 0 and **a press record in the table 0x6F4B1988** (walk the 16-byte records), is absent from the stock Fn list and from FNTAB, is not 178; two natives do not share a code (36 / 424 / 426); the name GUI equals the row label GUI of the item (via 0x6F4616D2); counts agree (value list, pairs, record 71 size); every `{value, element}` resolves to an element whose first record is cmd 3 or 8; no op in another spec's range.
3. Row contract tests (for #50 / #51 / #66-S / #71 rows, run by their own builds): a simulator case that DISP calls the handler **once** per release, never on a refused gate, never for a native value (d0 != 0 takes the stock path), and returns 0 to the stock tail.
4. Mutation: AST mutator over the builder functions that emit native entries and over `test_native.py`'s decoders (ints, hex digits, arithmetic and compare swaps; prior builders 91.7-97.8 %). Target 90 % or more; each survivor listed as a missing test or an equivalent mutant.
5. CRAP, threshold 30: coverage.py branch + radon over the new builder functions, complexity at most 10 each. No C or asm is added by #31, so there is nothing else to measure.

## 7. Camera test checklist (owner; one build; set Fn = FACE DETECT first; 4:3; English)

| # | Do | Pass if | Fail if |
|---|---|---|---|
| 1 | Flash `e-p1-v26-fnsp`, FIRMWARE | BODY 2.6, normal start | |
| 2 | Custom Menu B > Fn FUNCTION, step through every value | stock 10 entries as before, PICTURE MODE, each native entry with its name; stops at the ends | garbled, missing stock entry |
| 3 | Fn = ISO (9), P live view, press Fn | the same ISO panel the up arrow opens; ◀ ▶ change; OK or half-press leaves; Fn can be released at any time | nothing, hang, wrong panel |
| 4 | Repeat 3 for WB, METERING, FLASH, AF, DRIVE | each opens its own panel and changes its setting; the setting shows in the info display | any hang |
| 5 | Press and hold Fn 3 s with a native value | one panel, as the arrow key | repeated opening |
| 6 | Press Fn 5 times in 2 s (with a row action such as IMAGE ASPECT from F1) | 5 steps | fewer or more |
| 7 | Hold a row action's Fn 3 s | one step, at release | step at press, several |
| 8 | Fn in MENU, playback, Live Control (OK), half-press held, magnify, movie, iAUTO, ART, SCN | stock behaviour or nothing; no hang; no other setting changed. Record each context (**U**) | hang, other setting changed |
| 9 | Fn = each stock value, then PICTURE MODE | exactly as v25 | any change |
| 10 | Power off and on with Fn = WB; Custom Reset | assignment kept; reset returns FACE DETECT (**U**) | |
| 11 | Flash ar5p (or v25) with Fn = WB stored | stock reads value 12 as code 0x106 (V), so Fn probably still opens the WB panel (**U**); the Fn row value shows blank or odd (record it). Set Fn back to FACE DETECT | camera unusable |
| 12 | Shoot JPEG+RAW with each changed setting; `cd tools && uv run --no-project --with pillow --with rawpy python -I photo_check.py "<card>/DCIM"` | 0 errors | |
| 13 | Regression: `docs/camera-checklist.md` rows 1-13; hold OK at power-on with the previous file alone in `DCOLYMP` | all pass; updater runs | |

Regression list beyond the checklist: arrow keys and their panels (ISO, WB, drive, AF, flash, metering), peaking, SD looks, Fn film strip with burst block, IS blink, aspect rows, OK-opened Live Control stock.

## 8. Free space and cross-spec (all of `docs/specs/` read, 2026-12-08)

| Range | Claim | Status |
|---|---|---|
| 0x6F332000-0x6F3321FF (512 B) | #31: a longer value list and lists A / B / R copies if the natives need more than #28's 15 slots | V 0xFF in stock and ar5p, no build op touches it, no aligned word points into it (only unaligned chance hits, checked 2026-12-08). #28 left 0x6F331800-0x6F3325FF spare; **#30 has since claimed 0x6F331800-0x6F331FFF**, so #31 takes the part above it |
| everything else | none | natives are data inside #28's run 0x6F331400-0x6F3317FF |
| RAM | none | #32 / #33 decide theirs |

Clashes (also in `docs/specs/README.md`): the Fn dispatch is **#28's alone** (hook 0x6F3B7A67, one writer); #31 adds no hook and no FNTAB row. Value ids are one registry across all buttons (3.1 rule 1). The DOWN site 0x6F3B7938 and the key-post tap 0x6F1C201F are reserved for #32 / #33; #31 writes neither.

## 9. Risks and rollback

| Risk | Effect | Label |
|---|---|---|
| A direct function opened by Fn instead of an arrow misbehaves (panel does not close, wrong release event) | wrong panel state | U (steps 3-5); I that it is the same event pair (V press 0x020001A0 at 0x6F4B1BB8; a release record 0x020101A0 exists at 0x6F4B4FE4 and 0x6F4BAAAC, tables not identified) |
| The Fn release of a native code posts a release no table handles | ignored | I |
| Native value 429 / 2053 on a body without IBIS or in a mode where the function is greyed | panel opens greyed or not at all | U |
| Picker draws the row label GUI in the wrong style | looks odd | U |
| Stored value after a downgrade | stock reads native values (in 0x6F3E94B0) as their code: Fn would act as the function even in stock firmware | V; row value blank. Harmless, set Fn back |
| Rapid presses while a panel is open | second press ignored by the panel | U |

Rollback: hold OK at power-on with the previous file alone in `DCOLYMP` (updater runs before segment B, V); set Fn to FACE DETECT first if the camera is usable.

## 10. Decide before build

| ID | Decision | Options / default |
|---|---|---|
| D1 | Which natives | WB, ISO, DRIVE (default first three, they fit the free donors), then METERING, FLASH, AF after D5; IS only if wanted |
| D2 | STEP helper | not in #31 (default); #66-S supplies the first one; add `act_step` when a second consumer exists |
| D3 | Unknown-function values (14, 35, 40, 41, 50-59, 1, 3-5, 150, 398, 2166-2170) | not offered; a probe build per value if wanted |
| D4 | List order | stock, 174, consumers, natives, OFF last (default), or natives before the consumers |
| D5 | Donor elements | the reference scan of every element 0..4799 (#28 D6) before more than 4 B donors are used; fallback ids 597-601 |
| D6 | AF name | no row label GUI for 424 (509 is the arrow row's); pick a stock text for AF or skip AF |
| D7 | Firing edge | natives at press (stock), rows at release (default); a native fired at release would need a hook and is rejected |
| D8 | Coupling call in `fn_dispatch` | add `gesture_pending` when #32 / #33 are built, not before |
| D9 | Other buttons | only through #29; none in this build |

## 11. Dependencies and effort

Needs #28 (builder, value list, picker lists, donors). Blocks nothing in code; #32 and #33 reuse section 3.5. Effort **S** for the native stage (about 3 ops per value, no code), **M** with the STEP helper and the row contract tests. One camera stage first (one native: WB), then the rest.
