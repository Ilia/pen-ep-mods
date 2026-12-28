# E-P3 2.7: Fn opens the film looks

Issue: https://github.com/Ilia/pen-ep-mods/issues/144. Body: E-P3, E085 fw 1.6, block 0 base 0x6E601420.
Foundation: `docs/specs/issue-138-e-p3-baseline-site-map.md` (s13, s14). Labels **V** / **I** / **U**.

## 1. E-P1 reference

E-P1 #18 (2.5), kept in 2.7: Custom Menu B > Fn FUNCTION > PICTURE MODE (Fn value **174**, the Picture Mode item id);
in P/A/S/M a Fn press opens a **one-row Live Control** with the Picture Mode strip (picture modes and film looks),
◀ ▶ change, OK / half-press / MENU leave. Mechanism (v25 "GATE/BODY", `docs/specs/issue-66-aspect-fn.md` rows 36-39):
the Fn release hook 0x6F3B7A67 -> R; R calls GATE (Fn == 174, not greyed, default shooting table) and, if it passes,
sets a flag and posts OK; the OK handler hook calls BODY, which writes 174 into the Live Control memory settings,
swaps four words of Live Control's descriptor 39 to a one-row template, calls the stock Live Control, then restores
everything. Fn value list of setting 71 grown in place, picker lists A/B/C and the row value icon extended.
#66 later added value 396 (aspect) through the same GATE.

## 2. The TruePic VI mechanism (E-PM2, EPM2Mod Preset MF, camera-tested 2026-12-02)

A new Fn function on the E-PM2 needs (EPM2Mod `experiments/2026-11-28-snap-focus/design.md` s5.8-5.11): the Fn
Function picker list (menu list 3 of the list table 0x7F00D710: descriptor {setting 47, title 1086, records}, record
16 B {help, 513, label, 0, 0, icon, code, 0}), the mode controller's value list of the Fn setting (prm **0x8612**, the
same tag as the E-P1), a free slot of the Fn dispatcher (32-slot hash {code - 21, handler} at 0x7EED5254, press
handler 0x7ECD7A02), the Button Function value table (0x7EFF0460 {setting, value, icon/text, id}) and, decisive, a
code that the mode controller's **rules** treat as selectable (25 rules for the Fn setting; a code missing from a rule's
map is hidden: Preset MF took code 621, which every rule treats as MF).

## 3. E-P3 facts so far

| What | E-P3 | Label |
|---|---|---|
| Fn assignment setting | **id 72, prm 0x8612** (id -> tag table 0x6E9B2B60; 73-75 = 0x8622/32/42, the other buttons) | V |
| Readers of setting 72 through the info getter | 0x6E8CF1E9 (segment 1: compares Fn with code **15131** and calls 0x6E8CE722(15131, 2 or 0): a Fn-code-specific toggle; the E-PM2's Fn value list holds 15130/15132, so the E-P3 Fn codes are the same family) and 0x6EC09578, 0x6EC09F8F (segment 2: read 72, 74, 73 together, then query objects 15, 16, 11: a check over the three button settings, not the dispatcher) | V (code), I (roles) |
| Button Function row | Custom Menu B row 13 (label 96, sub-page) | V (#138 s14.1) |
| Picture Mode | setting 169, prm 0x9481; its mcon list holds the ten ART entries (films of #142), 0x6EA15C50 | V |
| Live Control has a Picture Mode item and accepts ART entries | Stock replay selected all ten ART codes | V (emulator) |
| Assignment records, dispatcher and pickers | Sections 4.1–4.3 | V (emulator) |

## 4. TruePic VI key path found on the E-P3 (2026-12-23, second pass)

| What | E-P3 | Evidence | Label |
|---|---|---|---|
| Key events | APPEVENT `0x0200cccc` press / `0x0201cccc` release; **Fn = code 0x000B**, OK 0x0004, UP..RIGHT 0x0005-0x0008, MENU 0x0089, INFO 0x1205 | fovea `docs/key.md`, every code camera-seen on the E-PL3; the key task 0x6E70FB61 / injection 0x6E70FC4D twin 12 on the E-P3 (#138 s13) | V E-PL3, I E-P3 |
| Event hook | `appevent_call_hook1` 0x6E85BED5 (reset 0x6E85BEC5, setter 0x6E85BEF9), slot **0x605FD608** (#138 s3.6, E-PL3 0x605FD840 by data votes): in HIGHLEVEL_MAIN's event wait it calls the slot with d0 = event; **the d0 it returns replaces the event, 0 swallows it**; it runs only while the u16 next to the slot is not 0 (E-PL3 0x605FD844, E-P3 0x605FD60C by the same offset); cleared at boot by the reset, no stock code sets it | fovea `[callbacks.appevent_hook1]`, `[slots.appevent_hook1]`; E-P3 pairs | V E-PL3, I E-P3 |
| GUI super state | u8 `gui_super` **0x607147A8** (E-PL3 0x60702278, 4/4 votes); 0x02 = every live-view screen, 0x03 menu, 0x06 playback (fovea `FOVEA_GUI_SS_*`) | E086 map | V address, I values on the E-P3 |
| GUI tables | super 0x02's descriptor 0x6F1C077C (37 states, 87 rows, 160 actions; key rows for GUI events 0x9004-0x9032); SS_MENU_MAIN 0x6F1BB054 (#138 s14.2) | read | V |
| Fn GUI path | the Fn handler is not a dispatcher table on the E-P3 (no E-PM2-shaped hash); the GUI accessors getSetting 0x6EFBF7DF / setSetting 0x6EFBF7B4 take GUI ids (e.g. 15131, toggled 17/18 by the action at 0x6EFC7BC1) | read | V code, U meaning |

### 4.1 Correction (2026-12-24): the Fn value list exists

The first search for setting 72 wrongly required a GUI pointer. It is
record **0x6EA16204**, 16 u16 values at **0x6EA151BE**: `2244 66 158 117 2131 125 32 2109 2261 2262 2263 2264 414
15135 51 2000` (2000 = Off, V; `mcon_scan.py 72`); setting 73 has the same values (0x6EA151DE), setting 74 eleven
(0x6EA151FE). `0x6EFC84D9`(event), called at 0x6EFC6A45 and compared with 2000 there, returns the function of a key
event (V call, I role).

### 4.2 Stock assignment path (27 December)

The [E-P3 review by Camera Labs](https://www.cameralabs.com/olympus_e-p3/)
identifies the rear Fn1 default as Live Guide and the top Fn2 default as exposure
compensation. Both match the stock defaults below. The emulator verifies the
two paths through the firmware. The English Button Function page identifies
the two settings as Fn1 and Fn2. The physical positions still need a camera check.

| Key | Scanner | Press/release | GUI lookup | Setting | Default | Picker table |
|---|---|---|---|---|---|---|
| CUSTOM (Fn1) | group 6 bit 5 | `0200000B` / `0201000B` | 47 / 48 | 72 (`8612`) | 15135, Live Guide | `6F1D747C` |
| CUSTOM2 (Fn2) | group 10 bit 1 | `0200120A` / `0201120A` | 51 / 52 | 74 (`8632`) | 2252, exposure compensation | `6F1D75B8` |
| Movie | group 10 bit 0 | `02001209` / `02011209` | 35 / 36 | 73 (`8622`) | 66, record | `6F1D76B8` |

`0x6EE40480` and `0x6EE40490` map the two custom keys to events 83–84
and 87–88. The name pointers at `0x6EE4625C` and `0x6EE4627C` identify
them. Group 10 uses callback `0x6E712043`, with two 12-byte records per
pin from `0x6E9103A8`. CUSTOM2 uses pin `0x0500000B`, press record
`0x6E9103C0` and release record `0x6E9103CC`. The callback checks the pin
level before submitting a one-byte sample via `0x6E710BA8`.

At `0x6EFBF8B8` the firmware searches pairs of 32-bit GUI event and setting
IDs from `0x6F101214`, calls `0x6EFBF7DF`, then applies the restrictions at
`0x6EFBF906`. A trace saw CUSTOM read 72 and enter Live Guide (`4/9`),
and CUSTOM2 read 74 and enter exposure compensation (`2/31`). The picker
rows are 12 bytes: u32 code, u16 label, u16 icon, u32 help. Their save
sites are `0x6F0CD0F4`, `0x6F0CD5BE` and `0x6F0CDCDF`, respectively.

The movie key is not another Fn2. A diagnostic traced its assignment, then
hit a divide by zero at `0x6E78AE99` during the recording transition. This
does not verify movie recording.

### 4.3 Assignable functions (27 December)

Use **Button Function** rather than the separate switch proposed in section 5.
`research_notes/E-P3 button functions/picker.py` appends 169 (Picture Mode)
and 392 (Image Aspect) to the 16 Fn1 and 11 Fn2 choices. It copies the native
rows and values from stock and adjusts the search, skip and wrap limits.
The mode-controller records at `0x6EA16204` and `0x6EA1622C` count bytes.
Their tables start at `0x6EA78100` and `0x6EA78300`. The picker rows start
256 bytes earlier. The row label directory at `0x6EA79000` ends just before
`0x6EA7C7E0`, including its sentinel. The Movie picker stays separate.

From blank settings, `MENU DOWN DOWN DOWN RIGHT DOWN RIGHT DOWN OK`
selects English (1012 = 1). `DOWN DOWN DOWN RIGHT RIGHT DOWN OK MENU`
shows the Custom Menu (410 = 1). `LEFT UP RIGHT DOWN RIGHT DOWN DOWN RIGHT`
opens Button Function. On the virtual picker, `RIGHT DOWN DOWN DOWN OK`
saved Picture Mode in the Fn1 row and left the Fn2 and Movie rows showing
exposure compensation and REC. The stock replay separately verified that
assigning Live Guide to Fn2 did not clear Fn1's Live Guide assignment.

After unpacking stock, run
`python3 -I "research_notes/E-P3 button functions/test_picker.py"`.
Both tests passed. The 47 operations cover 14,854 non-overlapping bytes.
The tests detected 22/22 targeted picker mutations (maximum CRAP 6).
The switch tests detected 10/10 mutations; CRAP was 16 for `openLab`
and 15 for `keyEvent`. Five booted regressions passed, including both
assignments, the original constructor probe, MENU and both shutter cases.

**Failure in the picker-only experiment:** after assigning 169 and 392
through the info setter, the first Picture Mode change from Natural to Muted
restored 15135 and 2252. Checking the picker and its immediate readback
alone misses this reset. The action test must read both assignments after
a Picture Mode change and on a second boot. The same Picture Mode change
kept both assignments when they were set from the English Button Function
page. The direct write does not exercise the entire settings path.

### 4.4 Dial, actions and persistence

`dialSample` posts one latched group-5 sample. The native service at
`0x6E70FC08` reported P, A, S and M as 1, 2, 3 and 4. Setting 36 was
3, 4, 5 and 6 respectively. The callback at `0x6EA6CA23` requires one
of these dial positions, shooting GUI 2/3, 2/4 or 2/9, an idle camera and
released shutter. Before the first sample the service returns zero, even
when the display shows M. The two pairing bytes at `0x6EA6CB4B` and
`0x6EA6CB4C` match releases across GUI changes.

The constructor at `0x6EA6CA00` chains the original `0x6F060562`.
Picture Mode sets both Live Control cursor tags and translates the two
button edges to OK. Image Aspect steps the mode-controller list, including
portrait 3:4. Using the raw info setter made the aspect revert to 4:3
when turning the dial. With the GUI setter at `0x6F0FDBC4` the same
P → A → S → M replay advanced through 16:9, 3:2, 6:6 and 3:4.

The virtual-flash replay on BODY 1.A went through both pickers, changed
Natural to Muted, and checked both assignments and Movie through their
parameter tags and info IDs. The guest committed the restored banks on
an intermediate boot. The last boot used only the flash pages. Both
assignments survived. MENU and half-press passed the original edges through.

```sh
build/toolchain/bin/mn10300-elf-gcc -nostdlib '-Wl,-T,research_notes/E-P3 button functions/actions.ld,--oformat=binary' 'research_notes/E-P3 button functions/actions.S' -o build/gui.bin
E085_ACTIONS=build/gui.bin build/node/bin/node --test emulator/e085/actions-abi.test.mjs
```

The action test detected 67/67 targeted mutations, including a dial call
one byte off target. All 107 instructions and 42 branch outcomes ran.
Maximum CRAP was 22 for the guest, 14 for the isolated test and 3 for
the booted test. Dial and key samples detected 19/19 mutations; CRAP
was 1 for each sample helper and 15 for `keyEvent`.

## 5. Earlier fixed-switch proposal (superseded by section 4.3)

No new Fn FUNCTION value (the picker list, the mcon value list of setting 72 and its rules stay stock: on the
E-PM2 a new value needed all three and failed on the camera until the rules were right). Instead an event hook:
- **H:** a start routine (segment-3 constructor word 0x6F1E9284 -> routine -> `jmp 0x6F060562`, #138 s13.2) calls
  the setter 0x6E85BEF9 with the hook and sets the enable u16.
- **Hook (about 40 B):** if the option FN FILM LOOKS is On (#92 store, the #138 s14.2 settings page) and gui_super
  == 0x02 (live view, no menu) and the event is `0x0200000B` / `0x0201000B` (Fn press / release), return
  `0x02000004` / `0x02010004` (OK press / release): Live Control opens; otherwise return the event unchanged.
  Live Control on the E-P3 lists Picture Mode with the ART-entry films (#142), so ◀ ▶ there choose the look and OK /
  half-press leave: the E-P1 behaviour, without the E-P1's one-row restriction.
- **Picture Mode row first:** the open item of Live Control must be Picture Mode. Unknown: where Live Control opens
  (the last item used, or the first) and the cell that holds its cursor (the E-P1 wrote 174 into the Live Control
  memory settings 387/391/430 before opening). That is the one U: probe F1 settles it.
- Space: hook + start routine about 80 B in route A **0x6E87AA00-0x6E87AA7F** (claimed here; #138 s12), so the probe
  needs no P1; the option row needs the settings page (route B, P1).

## 6. Earlier probe F1 proposal (not built)

Base `e-p3-no-ibis-v17`; marker L"%X.F"; R0 (route A); the start routine and the hook above with the option fixed
On. Camera steps: (1) live view, Fn: Live Control opens (pass) or not (the event swap does not reach the GUI: fail);
(2) note which item is selected on opening, after using Picture Mode in Live Control and after using WB; (3) MENU,
playback, a menu screen: Fn there acts as stock; (4) movie mode: note. Emulator (#175): boot reaches `:-)`; the slot
holds the hook after the segment-3 constructors; posting `0x0200000B` with gui_super = 2 delivers `0x02000004`.

## 7. Emulator results and camera questions

| Question | Result |
|---|---|
| Live Control's opening item and cursor | Starts at WB (11). Writing 169 to tags `3162` and `92B2` works only before the cursor is cached. |
| The enable u16 offset on the E-P3 (`0x605FD60C`) | Verified alongside the hook address by `emulator/e085/probes.test.mjs`. |
| gui_super value `0x02` on the E-P3 | Verified for shooting. CUSTOM passed through unchanged in the menu. |

The packed [combined 2.7 image](issue-201-e-p3-min-shutter.md) at
`02299b6` passed the full Fn replay with both assignment orders. After
a flash-only reboot the test filled all three video buffers with clipped
samples, enabled zebra and stepped from 21:9 through XPN and back to
21:9 using Fn2. Each press had to update the MOV setting, both entire
marks buffers and the LCD, including a magenta pixel at the centre.
A stale buffer, an obscured centre or the wrong crop failed. The replay
caught 42/42 targeted mutations. CRAP was 4 for `zebraCrops` and 3 for
`checkZebraCrop`. This replay used Live Control for Picture Mode.

The E-PL8 camera finding also reproduced on this E-P3 build. With SCP
enabled, Fn reached the grid (`4/3`) and RIGHT moved the cursor to ISO.
With Live Control, moving the cursor to Image Aspect first made Fn
reopen Aspect (`4/2`). RIGHT changed the crop instead of the film look.
The one-time flags at `0x60352CB2` and `0x6035257E` explain why rewriting
the saved cursor tags did not work on subsequent entries.

The [replacement candidate](issue-201-e-p3-min-shutter.md#direct-picture-mode-and-super-control-panel)
leaves both cursors alone. Its Fn callback pairs OK edges as before.
Each new key-down clears a pending request. The layout chooser at
`0x6F06F42B` consumes it once, checks setting 169 with the native SCP
availability predicate and posts argument 16 for event `0x9ABF`. The
dispatch at `0x6EA6CB70` passes ordinary layouts through to `0x6F06F37E`.
For argument 16 it reads GUI item 35, sets selector 16, builds the choices
at `0x6F0BA245`, writes the 36-byte item and enters `4/5`. Reusing the
incoming layout number here would select a different override.

The packed replay rejected `02299b6` at the cached Live Control row.
The replacement passed both button orders, a flash-only reboot and
the nine zebra changes. In a fresh session it left the cursor on
Aspect, opened Natural directly, selected Muted and confirmed with OK.
Ordinary OK returned to Aspect. INFO selected SCP. Fn opened Muted
directly, LEFT restored Natural and HALF returned to shooting. OK
restored the highlighted Aspect tile. The inspected Natural and Muted
choice rows match the native SCP OK control. A repeated Fn opened the
choices over XPN; RIGHT reached ART 1 and MENU kept ART 1 and XPN.

The E-PL8 screen went blank on Fn regardless of assignment. The owner
confirmed normal power-on afterwards. That does not establish whether
the body shut down. A [separate E-P3 replay](issue-175-e-p3-emulator-parity.md)
therefore keeps the default assignments and compares both keys with
stock at four timings. All four passed. This does not explain the blank
screen or establish that either E-P3 key works on a physical camera.

**Rollback control.** In M, assign Picture Mode (169) and Image Aspect
(392) in each order, press the aspect key five times and commit the
settings. Give stock 1.6 and the candidate independent copies of the
same eight flash pages, without saved RAM. Both reached `2/3` and
returned the saved order for IDs 72 and 74, Movie 66 and aspect 5.
On stock, MENU, MENU and HALF reached `3/2`, `2/3` and `2/3` without
refused I/O. Stock did not sanitise the new assignments or aspect.
This does not test shooting with those settings on stock. Restore
stock choices before reverting, as in the [camera checks](../releases/e-p3-v2.7-test.md).

The [constructor probe](issue-180-e-p3-interactive-emulator.md#constructor-and-card-probes)
uses an extended reset copy in virtual flash. It is not the fixed-address
camera build proposed in section 6. Physical button assignments, the
extended reset copy and persistence on a camera remain unverified.

## 8. Builds: reproduce and rebuild

| Build | Spec | SHA-256 pin | State |
|---|---|---|---|
| `e-p3-v27-fn1`, BODY 1.F | `builds/e-p3-v27-fn1.json` | not pinned | built, emulator only |
| Direct Picture Mode, BODY 2.7 | `builds/e-p3-v27.json` | `15818364612284a2136d85222a24190acfde8838e0779fabbe89f1c5042c2790` | built, emulator only; [hash and rebuild commands](issue-201-e-p3-min-shutter.md#builds-reproduce-and-rebuild) |

The firmware and card copy both hashed to
`adad1fda20d930dae587ed1d7dec552eedf93d68821daa0d1ddd68afa5fc5495`.
The 392 operations changed 17,146 MAIN bytes and 63 resource bytes
(17,217 file bytes). The named Fn, MakerNote, nine-capture and committed
IS replays passed, as did 10/10 boot and updater checks and 77/77 live
checks. The updater restored stock and rejected a damaged image.

Build from the spec with the om-emu submodule and `build/node/bin/node`:

```sh
python3 -I tools/fetch.py e-p3
python3 -I tools/make.py builds/e-p3-v27-fn1.json
```

Regenerate from `builds/e-p3-v27-ar1.json` using the MN10300 compiler in
`build/toolchain/bin`. The builder checks stock, the reviewed base spec,
the 333-byte linked hook and all operation ranges, then repacks the image
and verifies every changed byte. The picker tables copy their stock rows
from the original image. No decoded files are needed for this build.

```sh
python3 -I "research_notes/E-P3 button functions/build_fn.py" build/rebuild-fn1.json
cmp build/rebuild-fn1.json builds/e-p3-v27-fn1.json
python3 -I "research_notes/E-P3 button functions/test_fn.py"
python3 -I emulator/test_e085.py
```

The three builder tests and ten host gate tests passed. The tests detected
26/26 targeted builder mutations and 17/17 button gate mutations. Maximum
CRAP was 7 in the builder and 3 in `check_buttons`. Any changed constructor,
callback, picker pointer or Fn mode-controller record requires the named
replay in `emulator/e085/actions.test.mjs`. Regeneration matched the
checked-in spec byte for byte. On the built image the replay rejected
30/30 changes to installation, marker, old picker rows and new choices.
The isolated test on the loaded callback rejected the raw setter and
four damaged release paths. Maximum CRAP was 3 for the ten functions
in the booted test.

BODY 1.F still has the five-icon strip of BODY 1.A. Reversing the two
assignments in Button Function also worked. With Fn1 set to Image Aspect,
the code changed from 1 to 3 but the RGB screen did not change. Fn2 then
opened Picture Mode and the right column showed 16:9. The next build needs
an immediate shooting display update, checked separately from the saved
code. The camera test should use the combined build after the
extended reset check: exercise both assignments in both orders, retain
Movie REC, change Picture Mode and exposure mode, reboot, and check
the shooting icon, crop and saved file for each aspect. Restore both
stock assignments and verify that their original actions still work.
