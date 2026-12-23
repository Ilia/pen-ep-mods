# #144 [E-P3][2.7] Fn opens the film looks: spec (research, 2026-12-23; IN PROGRESS, not ready)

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

## 4. Design direction

Same user-facing behaviour as the E-P1 with the E-PM2's TruePic VI mechanism: a new Fn value "PICTURE MODE" whose
handler opens Live Control positioned on the Picture Mode item (the E-P3's Live Control already lists picture modes
and the ART-entry films). One-row Live Control (E-P1's descriptor swap) only if the E-P3's Live Control descriptor
is found and swappable the same way; otherwise the full Live Control at the Picture Mode row (decision D1).
Pieces, each to be located on the E-P3: the picker list record, the mcon value list of 72 (a new code), the rule
maps (code chosen as Preset MF's was: treated as an existing code by every rule), a dispatcher slot -> handler (a stub
in route A or B of #138 s12 that calls the stock "open Live Control" path with the Picture Mode item preselected),
the Button Function value record, the English texts.

## 5. What settles the U (next steps)

1. The E086 pair map ran (2026-12-23, #138 s13): it carries fovea's menu names that have references (menulist_vtable
   0x6F1419B4, ss_descs 0x6F1AAA84, menu_cur_panel, custom_menu_items) but fovea names no Fn table; menu_matrix,
   menu_actions and menu_evmap have no referenced start and did not carry.
2. From the three readers of setting 72: follow the one in the GUI key path to the dispatcher (its table load).
3. Key codes: section 3.6 of #138 (Fn key code U; a key probe on the camera, or the E-P3 emulator's key injection
   0x6E70FC4D with the GUI running, if #175 gets the GUI to its first state).

Until then this issue stays In progress (no card move).
