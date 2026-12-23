# #144 [E-P3][2.7] Fn opens the film looks: spec (research, 2026-12-23; BLOCKED on camera probe F1)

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
| Live Control has a Picture Mode item and accepts ART entries | stock E-P3 behaviour | I (camera) |
| mcon record of setting 72 (value list), Fn dispatcher table, Fn picker list, rule table | not found by content scans (`fn_scan.py`: no record with the E-PM2 shape for id 72; the 32 x 8 B scan gives 797 noise candidates) | **U** |

## 4. TruePic VI key path found on the E-P3 (2026-12-23, second pass)

| What | E-P3 | Evidence | Label |
|---|---|---|---|
| Key events | APPEVENT `0x0200cccc` press / `0x0201cccc` release; **Fn = code 0x000B**, OK 0x0004, UP..RIGHT 0x0005-0x0008, MENU 0x0089, INFO 0x1205 | fovea `docs/key.md`, every code camera-seen on the E-PL3; the key task 0x6E70FB61 / injection 0x6E70FC4D twin 12 on the E-P3 (#138 s13) | V E-PL3, I E-P3 |
| Event hook | `appevent_call_hook1` 0x6E85BED5 (reset 0x6E85BEC5, setter 0x6E85BEF9), slot **0x605FD608** (#138 s3.6, E-PL3 0x605FD840 by data votes): in HIGHLEVEL_MAIN's event wait it calls the slot with d0 = event; **the d0 it returns replaces the event, 0 swallows it**; it runs only while the u16 next to the slot is not 0 (E-PL3 0x605FD844, E-P3 0x605FD60C by the same offset); cleared at boot by the reset, no stock code sets it | fovea `[callbacks.appevent_hook1]`, `[slots.appevent_hook1]`; E-P3 pairs | V E-PL3, I E-P3 |
| GUI super state | u8 `gui_super` **0x607147A8** (E-PL3 0x60702278, 4/4 votes); 0x02 = every live-view screen, 0x03 menu, 0x06 playback (fovea `FOVEA_GUI_SS_*`) | E086 map | V address, I values on the E-P3 |
| GUI tables | super 0x02's descriptor 0x6F1C077C (37 states, 87 rows, 160 actions; key rows for GUI events 0x9004-0x9032); SS_MENU_MAIN 0x6F1BB054 (#138 s14.2) | read | V |
| Fn GUI path | the Fn handler is not a dispatcher table on the E-P3 (no E-PM2-shaped hash); the GUI accessors getSetting 0x6EFBF7DF / setSetting 0x6EFBF7B4 take GUI ids (e.g. 15131, toggled 17/18 by the action at 0x6EFC7BC1) | read | V code, U meaning |

### 4.1 Correction (2026-12-24): the Fn value list exists

Section 3 says no mode-controller record of setting 72 was found; that search wrongly required a GUI pointer. It is
record **0x6EA16204**, 16 u16 values at **0x6EA151BE**: `2244 66 158 117 2131 125 32 2109 2261 2262 2263 2264 414
15135 51 2000` (2000 = Off, V; `mcon_scan.py 72`); setting 73 has the same values (0x6EA151DE), setting 74 eleven
(0x6EA151FE). `0x6EFC84D9`(event), called at 0x6EFC6A45 and compared with 2000 there, returns the function of a key
event (V call, I role). A new "PICTURE MODE" Fn value is therefore a real alternative to the event-hook design below; it
still needs the dispatcher, the picker and the rules, so the F1 design stands until those are read.

## 5. Design (fovea's camera-tested E-PL3 mechanism)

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

## 6. Probe F1 `e-p3-v27-fnprobe` (camera; ready to build)

Base `e-p3-no-ibis-v17`; marker L"%X.F"; R0 (route A); the start routine and the hook above with the option fixed
On. Camera steps: (1) live view, Fn: Live Control opens (pass) or not (the event swap does not reach the GUI: fail);
(2) note which item is selected on opening, after using Picture Mode in Live Control and after using WB; (3) MENU,
playback, a menu screen: Fn there acts as stock; (4) movie mode: note. Emulator (#175): boot reaches `:-)`; the slot
holds the hook after the segment-3 constructors; posting `0x0200000B` with gui_super = 2 delivers `0x02000004`.

The final build is specified once F1 answers (2): if Live Control reopens on its last item, the hook also writes
that cell (to be read from the code that F1 points at) to the Picture Mode item before returning the OK event.

## 7. Open item list

| U | Settled by |
|---|---|
| Live Control's opening item and its cursor cell | probe F1 step (2), then a static read |
| The enable u16 offset on the E-P3 (0x605FD60C) | emulator, then F1 |
| gui_super value 0x02 on the E-P3 | F1 step (3) |

## 8. Earlier notes (first pass)

1. The E086 pair map ran (2026-12-23, #138 s13): it carries fovea's menu names that have references (menulist_vtable
   0x6F1419B4, ss_descs 0x6F1AAA84, menu_cur_panel, custom_menu_items) but fovea names no Fn table; menu_matrix,
   menu_actions and menu_evmap have no referenced start and did not carry.
2. From the three readers of setting 72: follow the one in the GUI key path to the dispatcher (its table load).
3. Key codes: section 3.6 of #138 (Fn key code U; a key probe on the camera, or the E-P3 emulator's key injection
   0x6E70FC4D with the GUI running, if #175 gets the GUI to its first state).


