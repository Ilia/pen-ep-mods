# E-P1 2.7 stage C0 (`e-p1-v26-cfg0`): does a stored value survive power-off? Camera test (not a release)

Build spec: `builds/e-p1-v26-cfg0.json` (pinned). Card file: `build/e-p1-v26-cfg0/card/DCOLYMP/E0689999.BIN`, sha256 `f445236c574f831eb50e1e55ed2a717d51ece046161f3cce1993e5989ff0372a`.
Issue #92. Design and numbers: `docs/specs/issue-92-config-persistence.md`, `research_notes/E-P1 cfg store/README.md`.

**The question.** The camera already keeps a 5,000-entry table in its own saved settings, and 690 entries of it are never used. Does a value that our
code writes into two of those entries (no menu action) come back after you switch the camera off and on? If yes, the whole settings store (#92) and
everything that uses it (OVERLAYS, FOCUS RING, Auto ISO limits) can live there. If no, a "save now" call is needed first.

**What it writes.** Only two entries of the camera's settings table in RAM (indices 4936 and 4999), once per start, after live view has run once. It never
touches the SD card, never writes flash itself, and changes no setting you can see. **To undo it:** nothing to undo (boot 3 below puts both entries back to 0);
flashing the stock file or 2.6 afterwards is safe (those never use these entries).

## Before flashing

On 2.6 first set **Image Aspect 4:3**, Picture Mode Natural, IS OFF (this build is 2.5-based: no 5:4 / 21:9 / XPAN, no PEAKING LVL / ZEBRA, no FACE DETECT change).
Full battery. Recovery card file ready on the computer: `build/stock-recovery/card/DCOLYMP/E0689999.BIN` (stock 1.4); hold **OK** at power-on with it on the card. The card must hold
only `DCOLYMP/E0689999.BIN`. **Do not touch the SD card otherwise.** If the camera freezes at any step: **pull the battery**, write the step down.

How to read the result: MENU > Setup > FIRMWARE shows **BODY 2.N**; N is the digit in the tables. The probe runs once per start, on the first live-view pass: if N is **0**,
live view has not run yet: leave the menu, wait 3 seconds on the shooting screen, open FIRMWARE again.

## Part 1: the answer (four starts)

| # | Do | Pass if |
|---|---|---|
| C0-1 | Flash, power on, wait for live view, read N | **1** |
| C0-2 | Power off with the **switch**, power on, wait, read N | **2** (the value was kept with no menu action). **If 1: stop, send me the result: it means the camera does not save our write; no more steps needed** |
| C0-3 | Switch off, on, read N | **5** (kept again; the probe clears its two entries) |
| C0-4 | Switch off, on, read N | **1** (back to the start) |

## Part 2: edge cases (after C0-1 shows 1 again; repeat the cycle as needed)

| # | Do | Pass if |
|---|---|---|
| C0b | After a start that shows **1**, **pull the battery** instead of switching off, put it back, power on, read N | Either **1** (the write was lost: the data-loss window) or **2**; record which. Anything else (3, 4, hang) fails |
| C0c | After a start that shows 1: MENU > Reset / ALL RESET, switch off, on | **2** (stock ALL RESET does not clear the spare entries); record |
| C0d | After a start that shows 1: save RESET1 and MYSET1, recall them, switch off, on | **2** |
| C0e | Every start | never **4**. If you ever see 4: stop (some stock value lives in the spare entries) |
| C0f | After a start that shows 1: flash the stock file (or 2.6), power on once, flash `cfg0` again, read N | record N: 2 = a reflash keeps the entries, 1 = a reflash wipes the saved settings |
| R | Take 10 RAW+JPEG shots, run `tools/photo_check.py` on the files; open menus, playback, Custom Menu A / B, the Fn button, PEAKING; OK-held updater once | all as 2.5: nothing changed, 0 photo errors |

## If something goes wrong

Freeze or black screen: **pull the battery**, then flash the recovery card (stock file, hold OK at power-on). The updater runs before any of this code. The two entries are only
in the camera's settings table, never on the card.
