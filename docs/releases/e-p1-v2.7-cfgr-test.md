# E-P1 2.7 stage `cfgr` (`e-p1-v26-cfgr`): ALL RESET also clears the stored configuration, camera test (not a release)

Build spec: `builds/e-p1-v26-cfgr.json` (pinned). Card file: `build/e-p1-v26-cfgr/card/DCOLYMP/E0689999.BIN`, sha256 `0be44ae032c6eb075f9d301e86fdb4d629ad590f5370ae9f8c51b8b13de8d7d9`.
Issue #92. **Test after `cfg` passed** (`e-p1-v2.7-cfg-test.md`). It is `cfg` plus one change: the stock ALL RESET function now also zeroes the two header words of the store
(both slots), then carries on exactly as stock. The unit and the self-test are the same bytes as `cfg`.

**What it writes.** As `cfg` (settings-table indices 4936-4999, RAM), plus, only when you do ALL RESET: two stores (the two slot headers := 0). The ALL RESET call at 0x6F38D507 (7 bytes) calls
a 34-byte stub that runs the reset and then jumps into the stock function with the same registers.
**To reset the stored values (the answer to "how do I clear it"):** flash this build and do MENU > Reset > ALL RESET; the next start shows 2.2 again.

## Before flashing

As `cfg`. Full battery; recovery card ready. If the camera freezes: **pull the battery**.

## Steps

| # | Do | Pass if |
|---|---|---|
| T0 | Flash, power on, wait, read FIRMWARE; switch off, on, read | 2.2 (or 2.7 if the earlier `cfg` record is still there), then 2.7 |
| T6 | Change a few ordinary settings (ISO, white balance, a Custom Menu item). Do **ALL RESET**. Check the ordinary settings are back to default, as with a stock ALL RESET. Switch off, on, wait, read | ordinary settings reset exactly as stock; FIRMWARE shows **2.2** (the marker is gone: the store was cleared) |
| T6b | Switch off, on, read; again | **2.7**, **2.7** (the store works again after the reset) |
| T6c | Save RESET1, MYSET1 and recall them (no ALL RESET); switch off, on, read | **2.7** (those save and recall only settings 0-430, the store is left alone: intended) |
| T6d | Do ALL RESET twice in a row; switch off, on, read | 2.2, no freeze |
| R | `docs/camera-checklist.md` rows 1-13; OK-held updater; menus; 10 RAW+JPEG shots then `tools/photo_check.py` | all pass |

## If something goes wrong

If ALL RESET freezes or the menu does not come back: **pull the battery**, flash the recovery card (stock file, hold OK at power-on). The hook sits only in the ALL RESET call; every other path is
untouched.

## Result

2026-12-10, owner, by the numbered photos of the chat table: 1 power-on **2.2**; 2 off / on **2.7**; 3 battery pull **2.7**; 4 after ALL RESET, off / on **2.7** (expected 2.2);
5 two more cycles **2.7**; 6 ALL RESET twice, off / on **2.7** (expected 2.2). No freeze reported.

- **The store works** (the questions of `cfg0` and `cfg`): the value written on the first start survives power-off and a battery pull. T1, T2, T5 pass.
- **The ALL RESET hook did not clear it** (T6, T6d fail). Open: which menu item was used, and whether the ordinary settings (ISO, WB, a Custom item) went back to default:
  if they did, stock reset ran but did not go through the hooked call at 0x6F38D507 (a reset path other than 0x6F38D4DC, or the clear is undone); if they did not, the item used is not ALL RESET.
