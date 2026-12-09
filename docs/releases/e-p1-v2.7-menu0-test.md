# E-P1 2.7 menu contract stage 0 (`e-p1-v26-menu0`): camera test (not a release)

Build spec: `builds/e-p1-v26-menu0.json` (pinned). Card file: `build/e-p1-v26-menu0/card/DCOLYMP/E0689999.BIN`, sha256 `33bb5df0d24840ecdcb45ea44feb2adb127595e782c5a204267e477d397e8831`.
Issue #89. Design and numbers: `docs/specs/issue-89-menu-contract.md`, `research_notes/E-P1 menu contract/README.md`.

**What it is.** The camera finds every menu element through one pointer table (4,708 entries, full). This build copies that table to a bigger place in the part of the firmware
that is loaded after the 2.6 limit (camera-proven by `e-p1-v27-probe1`: it boots and the tail is readable), so later features can add menu rows. To prove the camera really reads the new
table, the PEAKING row of Custom Menu A is now the new element number 4708 (an exact copy of the old one). **Nothing should look or work differently.** It is `e-p1-v26-sa-both2`
(the 2.6 PEAKING LVL + ZEBRA build you tested) plus this change; FIRMWARE still shows BODY 2.6.

**What it writes.** The firmware image only: the new table and the copy of the PEAKING row in 0x6F4C9000-0x6F4CFFFF (about 20 KB), two table cells (0x6F3ECA80, 0x6F3ECA84), one 4-byte
size (0x6F1BB0C3, how much of the firmware is loaded at power-on), and the PEAKING row's pair in the item table (0x6F461818, 2 bytes). **No setting, no RAM state, no flash write of its own, nothing on the SD card.**
Your saved settings are exactly as before; flashing 2.6, `sa-both2` or stock afterwards is safe. There is nothing to reset.

## Before flashing

On 2.6: Image Aspect 4:3, Picture Mode Natural, IS OFF. Full battery. Recovery card file ready on the computer: `build/stock-recovery/card/DCOLYMP/E0689999.BIN` (hold **OK** at power-on
with it on the card to go back to stock). The card must hold only `DCOLYMP/E0689999.BIN`. Do not touch the SD card otherwise. **If the camera freezes at any step: pull the battery**, write down the step.

## Steps

| # | Do | Pass if |
|---|---|---|
| M0-1 | Flash, power on | normal start, normal time, live view comes up. MENU > Setup > FIRMWARE shows BODY 2.6 |
| M0-2 | Open every menu once: Shooting 1/2, Playback, Custom A to K, Setup; Live Control (OK); Fn picker | all as on 2.6: same rows, same labels, no blank row, no garbage text |
| M0-3 | Custom Menu A: PEAKING row: OFF / R / Ye / W. Set each, switch off, on, check it kept | all four work and are kept (the row is now a copy; peaking itself behaves as before) |
| M0-4 | Same menu: PEAKING LVL (LOW / NORMAL / HIGH) and ZEBRA (OFF / LOW / NORMAL / HIGH) | as on 2.6 |
| M0-5 | MF with peaking on: red / yellow / white marks as on 2.6; AF with FACE DETECT on (your 2.6 rc4 behaviour) | unchanged |
| M0-6 | 5 photos JPEG + RAW, then `tools/photo_check.py` on the files | 0 errors |
| M0-7 | Hold **OK** at power-on with the updater card file for 2.6 or stock (the hold-OK updater) | works as before |
| R | `docs/camera-checklist.md` rows 1-13; Fn button with each value; DIAL FUNCTION menu; Picture Mode menu; movie button; playback | unchanged |

## If something goes wrong

Black screen or freeze at power-on: **pull the battery**, flash the recovery card (hold OK at power-on). That is the case "the camera does not read the new table or the longer load"
(spec D1, option B). If only the PEAKING row misbehaves (blank, wrong values) and everything else is fine, report which step: that is "element number 4708 is not accepted" (spec U).
