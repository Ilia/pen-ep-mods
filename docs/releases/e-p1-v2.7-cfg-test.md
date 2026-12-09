# E-P1 2.7 stage `cfg` (`e-p1-v26-cfg`): the configuration store, camera test (not a release)

Build spec: `builds/e-p1-v26-cfg.json` (pinned). Card file: `build/e-p1-v26-cfg/card/DCOLYMP/E0689999.BIN`, sha256 `6f04b6e5a32b8261a127843f3cf954f200308ac1c5f441cb07289a39ffd707e3`.
Issue #92. **Test this only after `cfg0` showed 1, 2, 5, 1** (`e-p1-v2.7-cfg0-test.md`): if the camera does not save our write, this build proves nothing.

**What it is.** The store itself: two slots with a checksum and a version, in the spare tail of the camera's saved settings (indices 4936-4999 of table 0x85D4). It has no menu row and
no visible feature; to prove it works it stores a marker (field 29) and counts starts (field 28) and shows the result as the FIRMWARE digit: **BODY 2.2** = the marker was written and read back,
**2.7** = the marker was found from an earlier start (it survived power-off), **2.3** = the store failed, **2.0** = no live-view pass yet.

**What it writes.** Only indices 4936-4999 of the settings table in RAM (64 entries, 256 bytes), 64 stores per start (32 for the marker the first time, 32 for the counter). Nothing on the SD card,
no flash write of its own, no setting or menu changed. **To reset the stored values:** flash `e-p1-v26-cfgr` and do ALL RESET (see its plan); a `cfg0` run will show 4 while a `cfg` record is stored.
Flashing the stock file or 2.6 afterwards is safe: they never read these entries.

## Before flashing

As `cfg0`: on 2.6 set Image Aspect 4:3, Picture Mode Natural, IS OFF; full battery; recovery card file ready (`build/stock-recovery/card/DCOLYMP/E0689999.BIN`, hold OK at power-on).
If the camera freezes: **pull the battery**. Read N after the shooting screen has shown live view for 3 seconds.

## Steps

| # | Do | Pass if |
|---|---|---|
| T1 | Flash, power on, wait, MENU > Setup > FIRMWARE | **BODY 2.2**, normal start, normal menus |
| T2 | Switch off with the switch, on, read | **2.7**. Repeat three more times: always 2.7 (kept, never 3) |
| T4 | 20 power cycles (switch off, on, read), at least once with a photo taken in between | every start 2.7, no 2.3 / 2.0 after live view; start-up time not longer than `e-p1-v26-s0` (phone video at 240 fps if you like) |
| T5 | After a 2.7 start pull the battery, power on, read | 2.7 (or 2.2 if the camera lost the last save: write down which). Never 2.3, never a freeze |
| R | `docs/camera-checklist.md` rows 1-13; 10 RAW+JPEG shots then `tools/photo_check.py`; OK-held updater; menus, Custom Menu A / B, Fn assignment, MYSET / RESET save and recall, playback | all pass; every setting you had before is unchanged |

Not on the camera: T3 (a corrupt slot) and the "stop after k stores" interruption are proven in the simulator by cutting after every one of the 32 stores and flipping every bit of both
slots (`research_notes/E-P1 cfg store/README.md`); no camera option was built for them.

## If something goes wrong

Freeze or black screen: **pull the battery**, flash the recovery card (stock file, hold OK at power-on). The stored entries are only in the settings table; stock and 2.6 ignore them.
