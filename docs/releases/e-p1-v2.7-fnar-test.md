# E-P1 · Fn cycles IMAGE ASPECT · camera trial

`build/e-p1-v27-fnar/card/DCOLYMP/E0689999.BIN` · BODY 2.6

SHA-256 `f059e2c7ea0a10d623f4189636a654e9a2d00a32369dbb47e1530c542741b475`

This trial includes the [crop-edge change](e-p1-v2.7-crop-test.md).
One flash can check both features. Start with 4:3, Natural, IS off,
a stock Fn assignment, a full battery and stock recovery ready.
Use the [E-P1 installation procedure](../../README.md).

1. In P, open Custom Menu B → Fn FUNCTION. Check all 12 choices are
   reachable. IMAGE ASPECT should have a 4:3 icon and appear between
   PICTURE MODE and OFF. Check its name, selection highlight and help
   area. Take a phone photo if the label, icon or paging looks wrong.
2. Assign IMAGE ASPECT. Starting at 4:3, tap and release Fn once per
   step. Expect **16:9 → 3:2 → 6:6 → 5:4 → 2:1 → 21:9 → XPN → 4:3**.
   The mask and INFO icon should change immediately without opening
   the Picture Mode picker. Check for double steps or hangs on a long
   press. Verify the menu and Live Control agree.
3. At XPN, power off and on. Confirm the aspect and assignment persist.
   Run the [crop checks](e-p1-v2.7-crop-test.md), including the OFF and
   yellow/NORMAL wall photos, near-edge detail and L JPEG + RAW shots.
   Confirm images play back, ORFs remain full frame and the saved JPEGs
   agree with the selected crop.
4. Check A/S/M and try Fn from menu, playback, magnify, half-press,
   Live Control, iAUTO, SCN, ART and movie. Record any unexpected change,
   mode or freeze. Reassign PICTURE MODE and check Fn → Right → OK.
   Check FACE DETECT and OFF still behave normally. Run the
   [regression checklist](../camera-checklist.md).
5. **Before switching firmware**, restore a stock Fn assignment
   (e.g. FACE DETECT), 4:3, Natural and IS off. Older builds do not
   understand Fn value 396.
