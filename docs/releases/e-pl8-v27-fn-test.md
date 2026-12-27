# E-PL8 Fn trial — development only

## Direct Picture Mode and six built-in looks — withdrawn

**Do not flash either direct-selector build.** The combined build booted.
The owner reports a blank screen and apparent shutdown on Fn regardless
of the assignment. Avoid Fn and its assignment menu. Changing assignments
is not a workaround. The owner confirmed the camera powers back on
normally. Whether the body lost power and why the screen went blank
remain unknown. The isolated build shares the shortcut and has not been
camera-tested. The owner restored `e-pl8-v27-crops-display-4` and
confirmed normal operation. [Rollback image and reproduction](e-pl8-v27-crops-test.md#display-trial-4-immediate-photo-review).

The owner confirmed that the original crop + Fn build booted and Image
Aspect worked. In A with XPN and Large Fine + RAW, Picture Mode opened
the Super Control Panel with Pin Hole (ART6) highlighted. The emulator
reproduced this: one more OK opened the choices. Queuing two OK pairs
together still left the panel open.

The failed camera trial is `builds/e-pl8-v27-crops-fn-film.json` (SHA-256
`7c6ede3b24741da73b37b05f69067d2681b5183eb1a639e4eb129fba7a0594e9`).
For isolation, `builds/e-pl8-v27-crops-fn-2.json` (SHA-256
`9333590200e3074a83ec9986f1e8bf18ebee47eba06b839e1f317663e8f1721f`)
has the same button change and stock looks. Both retain the corrected
crops. [Exact rebuild commands](../specs/issue-207-epl8.md#builds-reproduce-and-rebuild).

### Suspended camera checks

1. Start with a charged battery. Check ordinary boot and restart. If
   startup fails, use the proven stock 1.1 hold-OK recovery.
2. In A with XPN, check the first live frame before pressing anything.
   With ordinary OK highlight a tile other than Picture Mode. Return to
   shooting. Assign Custom B → Button Function → Fn → Picture Mode.
3. Tap Fn once. Expect the horizontal choices at the bottom of the
   screen, already on the current look. Move one step, confirm with OK,
   reopen with Fn and check the name. Normal OK should still open the
   previous tile. Try both Super Control Panel and Live Control. Report
   any intermittent return to the full panel. MENU can keep a change;
   use OK to confirm and check the saved setting.
4. On the film build in English, select variant I of ART1–6: LEICA M,
   PRO-MIST, ORANGE & TEAL, EVERYTHING, TRI-X 400, CINE 800. Shoot the
   same scene in RAW+JPEG at fixed exposure and WB, including a Natural
   control. Check preview, review, playback, restart and the selected
   look. Try P, A, S and M. Keep the card files for comparison.
5. Switch Fn to Image Aspect. Check one step per tap and all nine
   ratios. Restore a stock assignment before reverting firmware.

### Guest evidence

```sh
python3 -I tools/test_epl8_crops.py CropTrials.test_direct_fn
node --test emulator/epl8/fn-direct.test.mjs
node --test --test-name-pattern='Direct Fn:|Direct film:|Crop Fn:' emulator/epl8/boot.test.mjs
```

Both builds matched the Trial 4 startup snapshots at 900 and 7,301 ms
with and without a blank virtual card. On the film build the watchdog
times matched too. The direct selector and matrix hooks did not run at
idle. These runs cannot establish physical boot.

Both layouts reached the same Flat selector pixels as physical-key
replay of OK on the highlighted tile. Ordinary OK retained a different
tile across Fn use. The six English names appeared in order in M.
After OK, Fn reopened CINE 800. A native restart with the saved banks
and XPN seeded showed ART6 with its Japanese stock label (only English
is patched) and 640×214 framing after MENU return. The emulator checks
the film tables, not the rendered photos. MENU cancellation remains open.

## Trial 4 plus Fn

`builds/e-pl8-v27-crops-fn.json` combines the camera-tested crop baseline
with just the 18 operations from `builds/e-pl8-v27-fn.json`. Its SHA-256 is
`059aaf0e782eee5c1c161d8ec0c456efefa7105019a0f2bf55252216339de8ca`.
The updater is `build/e-pl8-v27-crops-fn/card/DCOLYMP/E1269999.BIN`.
It uses stock Picture Modes. The earlier integrations' boot failures
are still unexplained.

```sh
python3 -I tools/fetch.py e-pl8
python3 -I tools/epl8_crop_fn.py
python3 -I tools/make.py builds/e-pl8-v27-crops-fn.json
python3 -I tools/test_epl8_crops.py CropTrials.test_fn_trial
node --test --test-name-pattern='Crop Fn:|Picture Mode on Trial 4' emulator/epl8/boot.test.mjs
```

### Startup comparison

Run `node emulator/epl8/boot.mjs build/fn.png --candidate e-pl8-v27-crops-fn --native`
with 16 `WAIT` arguments, then repeat with `--card blank` before the waits.
The reference is `e-pl8-v27-crops-display-4`. At 900 and 7,301 ms the
LCD hashes, diagnostics and processed frame counts (40 then 59) matched
the reference in each configuration. With the blank card both had 90
reads and 685 writes. The guest stopped at 59 frames while idle as usual.

Temporary traces at `+8c348d`, `+6b55f8`, `+37cec0` and `+37cf80`
showed no Fn dispatch or availability hook during either idle startup.
All 18 ranges matched the candidate through both RAM aliases at all 17
samples. Watchdog service at `+725f9` matched the reference around 4,
3,005 and 6,006 ms. The emulator shares the RAM aliases, simulates the
controller and uses FAT16. It cannot prove physical boot or exFAT behaviour.

The native guest stepped through all nine live rectangles and wrapped
from saved XPN to 4:3 after restart. With an 880 ms simulated hold, Fn
stepped once on release in shooting and did nothing in the menu. Picture
Mode matched the Fn-only selector pixels before and after reboot.

With XPN seeded in both saved banks, both trial 4 and this build reported
4:3 in `live.through` until returning from MENU, then 640×214 XPN. The
lab injects saved settings during startup. Check the first live image on
the camera before pressing any button.

### Camera check

1. Start with a charged battery. After the update, check ordinary startup,
   shutdown and restart before changing Fn. If startup fails, use the tested
   stock 1.1 hold-OK recovery and report what the body did.
2. In M, open Custom B → Button Function → Fn → Image Aspect.
   Return to shooting. Tap Fn through 4:3 → 16:9 → 3:2 → 1:1 → 3:4 →
   5:4 → 2:1 → 21:9 → XPN → 4:3. Check one step per press, mask and
   icon, a held press, then reboot in XPN. Check review and playback.
3. Assign Picture Mode instead. With Live Control enabled, press Fn,
   change the look, confirm with OK and restart. Check another Fn press
   opens on the saved look. Check the normal OK screen too. MENU can
   retain a highlighted change; check the setting before shooting.
4. Restore a stock Fn assignment before switching firmware.

## Original Fn-only trial

The two assignments share setting 47. The guest translates key 11 into
`0x0100002e/2f` via key class 15. Normal release reaches MAIN +0x8c348d,
not the alternate callback at +0x8c815c. The trial preserves nonzero
stock dispatch results and handles unclassified Fn releases for the
two appended assignments. The availability check at +0x6b55f8 delegates
all other pairs to the original function. The stock list has 25 entries.

In the emulator, choose Custom B → Button Function → Fn. From Live Guide,
nine DOWN presses select Image Aspect, ten select Picture Mode. Confirm
with OK and back out with MENU three times. The regression starts each
case with fresh banks, then boots again with the guest's saved settings.

* Image Aspect reads the current list from record 270 and uses the native
  setter at +0x8bbcab. Six taps produced five distinct frames, wrapped to
  4:3 and saved 16:9 in both banks. One tap after reboot produced 3:2.
* Picture Mode sets Live Control cursors 294 and 262 to 111 and sends
  the OK pair through the queue. The guest displayed the adjacent mode,
  saved it with OK and resumed from it on reboot. MENU after a change
  retained the new value; it **did not cancel**. The control strip may
  still be drawing at the first snapshot.

Before camera review, check cancellation, held and unmatched releases,
restricted states and other assignments. No physical key or capture test
has run. After a successful label probe and stock restore, use the camera
checks in [Image Aspect](../specs/issue-184-epl8.md) and
[Picture Mode](../specs/issue-200-epl8.md). Restore a stock assignment
before reverting. This trial contains stock aspect ratios and stock looks.
