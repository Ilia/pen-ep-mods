# E-P3 2.7: combined camera checks

## Retest: `e18ed4b3`

Use the existing ART10-only card layout, English, IS OFF, Film name on
and Large JPEG + RAW. BODY still shows 2.7. Use a charged battery.
Stop on a blank screen, restart loop, failed save or stuck controls.

1. **ART10 and restart.** In A at 3:2, look for **CUSTOM 10** in the
   picker and on screen with shooting information visible. Take a shot
   even if the name is missing. Highlight **Film name** in Custom Menu D
   and press INFO. Note the **SD code** (expected **224**) or photograph
   the help box. Check ART9 still says Gentle Sepia. Reselect ART10,
   power off normally, restart and repeat the name, shot and SD code
   checks. Keep both file numbers and RAW + JPEG pairs.
2. **Movie standby.** Turn directly from A with ART10 to Movie. Pan
   before recording. Compare with Natural (select it in A first),
   then explicitly choose ART1, TRI-X 400 and ART10 in the Movie
   programme row. Note which lag. At Full HD, check 16:9 framing,
   record a short clip and check playback, sound and framing. Return
   to A and check that 3:2 is back.
3. **Min shutter** is still outstanding. Use the [same exposure
   comparison](#combined-camera-retest-a9c09a33) in step 3 below.

Keep the ten-file trial on hold until ART10 passes on its own.

### Checked on the computer, not on a camera

The [SD and Movie checks](../specs/issue-211-e-p3-ten-art-slots.md#first-live-view-request-and-both-movie-paths)
use simulated card delays and count display buffer changes. They
cannot establish the real card's timing, processing speed, LCD motion,
sensor framing, saved video or sound. The Movie change targets standby.
The [settings comparison](../specs/issue-211-e-p3-ten-art-slots.md#settings-first-request-and-movie)
matched at 62 paired checkpoints, including cancellation, reversal,
ART10 removal, both still crops, flash-only restart and all ten Movie
programmes with IS OFF on simulated slow SDXC.

<a id="next-camera-test-a9c09a33"></a>

## Combined camera retest: `a9c09a33`

**Failed after a repeat flash.** ART10 still showed Dramatic Tone and
Movie still lagged. Both RAW + JPEG pairs from before the repeat flash
kept the stock description. The [returned card and picker comparison](../specs/issue-211-e-p3-ten-art-slots.md#combined-camera-retest)
confirmed that the file was intact and both simulated pickers could
show CUSTOM 10. The cause on the camera is unknown. Keep the ten-file
trial on hold. The steps below record the test conditions.

Both the previous firmware and this trial display BODY 2.7. Identify
the updater by [its SHA-256](../specs/issue-211-e-p3-ten-art-slots.md#builds-reproduce-and-rebuild).
Use a charged battery. Keep the existing `LOOKS/ART10.LUT` as the only
look file. Use English, IS OFF, Large JPEG + RAW and Film name on.

1. **ART10 first.** In A at 3:2, check for **CUSTOM 10** in the picker
   and on the shooting screen with normal INFO. Take a shot even if the
   name is missing. Check ART9 still says **Gentle Sepia** in the picker.
   Select ART10 again, power off normally and restart. Check the name
   again and take a second shot. Note both file numbers and which boot
   showed the name. Keep the pairs for the description and crop checks.
2. **Movie.** Note the still crop. Select Natural in A before turning
   to Movie. Program Auto can retain an ART effect. At Full HD, compare
   the scene edges and pan speed in Natural and ART5 (TRI-X 400). Choose
   ART5 in the Movie programme row. Compare **before** pressing Record.
   Full HD should frame at 16:9. Record a short clip, check playback,
   framing and sound, then return to A and check the original still crop.
3. **Min shutter.** In A with Natural, 25 mm, f/4, Auto ISO, flash off
   and X-Sync 1/180, set Min shutter to 1/30. Find light giving about
   1/60 at ISO 400–800. Change only Min shutter to 1/180. Note both
   speeds and ISOs. Expect a faster shutter and higher ISO. If either
   hits ISO 3200, repeat in brighter light. Check 1/180 survives restart.

Stop on a blank display, restart loop, unresponsive controls or failed
save. Note the last action. The ten-file and removal trials come later.

## Grouped camera trials

**Display checks passed on camera: BODY 2.7, `10f901fb`, without `LOOKS`.**
The owner confirmed smooth, visible Battery % and Film name on LEICA M,
steady ORANGE & TEAL at 21:9 with and without the histogram, and both
labels disappearing with shooting information and returning on half-press.
This build [uses the camera's in-memory colours](../specs/issue-211-e-p3-ten-art-slots.md#both-enabled-labels-absent).

The owner also reported the other checks in the no-`LOOKS` group
worked, including the crop and control checks, restart, clean INFO,
burst response, playback, zoom and RAW Data Edit. No individual timings
were supplied. Keep IS OFF, English and Large JPEG + RAW.

**Movie fault:** With TRI-X 400 selected, the owner saw a severe
slowdown before starting a recording and unexpected framing. Compare
Movie standby on Natural and TRI-X 400 at the same movie quality.
Note the selected still aspect, the framing in Movie and whether
the original crop returns on leaving Movie. Full HD uses a 16:9
preview index even with a different still crop. Recording is unconfirmed.
The [Movie standby replay](../specs/issue-211-e-p3-ten-art-slots.md#movie-standby-on-tri-x-400)
showed five updates over two seconds on ART5 on stock and `10f901fb`,
versus 119–120 on Natural.

**Combined retest, `a9c09a33`:** The staged updater passed 51 firmware
replays, 10/10 boot and updater checks and 77/77 live-view checks.
The virtual update and rollback matched all four flash blocks in both
directions. The emulator showed 120 updates and 120 completed ART5
jobs in two seconds. With a simulated input, all 66 observed
timer calls after the recording flag changed took the stock path.
Both builds stopped before the encoder started, so check visible
motion, sensor framing and the saved clip on the camera.

**Min shutter remains unconfirmed.** The earlier comparison hit the
ISO 3200 ceiling.

**SD trial 1 failed: ART10 only.** On `10f901fb`, **CUSTOM 10** did not
appear. The [returned card](../specs/issue-211-e-p3-ten-art-slots.md#art10-only-card-trial)
had the correct file. Both ART10 shots, P1020949 and P1020950, kept
the stock description in both RAW and JPEG. On retest, check the name
on first selection and after restart, save a RAW + JPEG pair and check
that ART9 still shows **Gentle Sepia** in the picker.

**Checked on the computer:** The `E085_MOUNT_IMAGE` replay made the
card mount after the reader had exited on `10f901fb`. The
[bounded wait trial](../specs/issue-211-e-p3-ten-art-slots.md#bounded-mount-wait)
targets this timing window. The `E085_SDXC_IMAGE` check uses a virtual
exFAT volume with the same size and cluster size as the returned card.
Actual card timing is unknown. The [slow scan check](../specs/issue-211-e-p3-ten-art-slots.md#directory-scan-budget)
reproduced the missing label and stock descriptions at +0.5 ms per read.
`a9c09a33` loaded ART10 alone and all ten files at that delay. It saved
CUSTOM 10 in both descriptions in the single-file trial. At +1 ms even
stock firmware missed the shooting screen. With only the first read delayed, `a3c038a5`
loaded ART10 on both virtual boots and `10f901fb` missed it on both.
All 616 settings and six shooting-aid getters matched at four paired
checkpoints, including a reversed selection and a flash-only restart.
The [settings comparison](../specs/issue-211-e-p3-ten-art-slots.md#settings-bounded-mount-wait)
also matched at 16 checkpoints without `LOOKS` and 14 with ten files,
including MENU cancellation, all ten selections and restart.

The [combined settings comparison](../specs/issue-211-e-p3-ten-art-slots.md#settings-contract-for-movie-and-the-directory-scan)
matched `10f901fb` at all 46 paired checkpoints (92 complete reports).
This includes the two committed ART10 boots and Movie ART5 with 3:2
and 21:9 still settings. Four more pairs matched with the slow virtual
SDXC card, bringing the total to 50 pairs. Only the candidate loaded
CUSTOM 10 on both the first boot and restart, so check both on camera.
The emulator checked the aspect indices; compare the visible edges of
the scene on the camera.

**Later card trials:** Power off before changing files. Try all ten,
then remove ART10 and check fallback. Expect **CUSTOM 1** through **CUSTOM 10**
with all files present. With ART10 removed, expect **Dramatic Tone**
in the picker and no film label for that slot. CUSTOM 9 should still
work. See [Looks and files](#looks-and-files) for captures, first-shot
timing, movie, playback and RAW Data Edit.

### Evidence from previous trials

**Camera results before `9f615516`:** Both Fn buttons, Zebra, peaking levels,
peaking colours, Battery % and Film name worked. On `42ff492d` the owner confirmed
that Focus meter works, peaking stays aligned after Image Aspect changes
and Face Priority switches off in MF and returns in AF. The owner also
confirmed the camera is now stable.

**Earlier display faults on `42ff492d`:** The Battery % and Film name
lettering looked jagged. At 21:9 **ORANGE & TEAL** blinked. After a photo,
both labels remained when the other shooting information disappeared
with the LCD still on.
If ART becomes unstable, note the slot, elapsed time, last action and
whether only the picture stops or the buttons stop responding too.
If it recovers, note roughly how long that takes.

**Checked on the computer, not on a camera:** With LCD palette reads
forced to zero, `9f615516` showed only the scene in both label areas.
The decoded display check also found zero lettering pixels. `10f901fb`
passed both checks, including 3,015 ORANGE & TEAL pixels and 1,337
battery pixels on each LCD buffer. This models one cause of the
missing labels. We cannot measure the camera's palette readback in
the emulator.

On `42ff492d` the native
label test found doubled pixels and only three tones including the scene.
After review, both `42ff492d` and `e8cd7464` kept the labels after
the native mode tile cleared. On `9f615516` both labels cleared
together about 100 ms before the mode tile. Both showed seven tones
and matched pixel for pixel on normal INFO, after HALF wake and on
histogram INFO. A simulated stock redraw outside the
name made ORANGE & TEAL vanish on both earlier builds. `10f901fb`
kept the name steady on all three GUI layers and respected overlapping
icons. The emulator did not reproduce the spontaneous blink. The owner
confirmed the name stayed steady on the camera.

`10f901fb` and `9f615516` each [matched the settings on `42ff492d`](../specs/issue-211-e-p3-ten-art-slots.md#settings-full-resolution-labels-versus-the-installed-build)
at all 33 paired checkpoints, including the shot, timeout, half-press,
cancelled changes, all ten virtual SD looks and a restart. All 616
reported settings and six private shooting aids matched.

`10f901fb` passed 46 firmware replays, 10/10 boot and updater checks
and 77/77 live-view checks. The virtual update from `9f615516` and
rollback matched all four flash blocks each way. The trial files passed all three
virtual card layouts with palette readback disabled during shooting.
The camera must still confirm real card timing and saved corner shading.

The previous `42ff492d` updater passed
38 firmware replays, 10/10 boot and updater checks and 77/77 live-view
checks. On `7d67e18a`, an early timer
callback in the PRO-MIST replay stopped preview updates for about
4.25 seconds while camera requests continued. The positioned TFT test
also displaced peaking and Zebra. In the portrait padding test the
focus frame closed on a blank subject. Under the same forced timing
`42ff492d` refreshed on all 299 wakes. It passed the two-target test
at all nine ratios, ignored the unused columns and [matched the installed
settings](../specs/issue-211-e-p3-ten-art-slots.md#settings-contract-for-the-camera-corrections)
at 40 paired checkpoints, including all nine Fn2 transitions. The
simulated lens replay kept the same target at (362, 240) throughout.
The emulator controls the timer phase and supplies pixels. Physical
timing and the actual lens path still need confirmation.

**Earlier comparison:** The `7d67e18a` updater
passed 32 firmware replays, 10/10 boot and updater checks and 77/77
live-view checks. [The stored settings matched 1.Q](../specs/issue-211-e-p3-ten-art-slots.md#settings-1q-versus-the-combined-build)
at 16 checkpoints without look files and 14 more with all ten files.
Both runs included a restart from saved flash. The [combined ART and
Image Aspect replay](../specs/issue-211-e-p3-ten-art-slots.md#camera-follow-up-art-and-image-aspect)
also returned to shooting after three saves with all five aids on.
It did not reproduce the instability. With simulated delays, PRO-MIST
slowed and recovered on both stock and 2.7. The emulator cannot
measure the physical card's timing or the time the camera takes to
process an ART frame. The LCD replay draws the overlays on a flat
background, so a passing crop mask does not establish that peaking
lines up with the subject. [The lens-processing path](../specs/issue-211-e-p3-ten-art-slots.md#which-rectangle-does-peaking-sample)
uses different display offsets from the no-lens replay. A simulated
lens result cannot confirm which path the camera takes.

### Earlier trials

1. **BODY 1.V — built-in looks and aspects.** With a full battery, IS OFF,
   Natural, single drive and 4:3, confirm BODY 1.V and live view after
   restart. Use the menus. Shoot Natural at 4:3, TRI-X 400 at 5:4 and
   CINE 800 at 2:1. Check the frame, immediate review, playback, first
   MENU press and save after each. Return to Natural and 4:3. This
   version predates the direct Fn, wide review, SCP and owner-description
   corrections. Keep the default buttons and use test photos only.
   **1.V lettering revision:** the BODY line still says 1.V. In Live
   Control, move between 3:4 and 5:4. Compare the weight and height of
   the digits in the bottom strip and the badge on the right. Check 2:1,
   21:9 and 65:24, then press OK and check the shooting badge. Reopen
   Live Control and check the same ratio is still selected. Use LF + RAW
   for the shots above. Restart on TRI-X 400 and 5:4 to check persistence
   before returning to Natural and 4:3.
2. **Controls and live display.** [BODY 1.G](#body-1g-camera-sequence)
   failed. The [1.H retest](#body-1h-retest) confirmed both Fn actions.
   [BODY 1.J](#body-1j-display-trial) restored the overlays but exposed
   the Zebra faults. [BODY 1.X](#body-1x-closing-focus-frame) showed
   a second set of brackets and occasional flicker on camera.
   On [BODY 1.D](#body-1d-smooth-focus-frame) the owner requested
   different lettering and reported Film name moving on INFO.
   [BODY 1.Q](#body-1q-counter-style-labels) addresses both. The
   controls trials use built-in looks only.

### Settings check for each change (emulator)

For each affected feature, run the same scenario on the pinned baseline
and candidate. Match the starting banks, mode, language, scene, card
and keys. Record both pins, expected values and results with the feature.
Compare idle twice, the selection, MENU cancellation, OK and a fresh
boot from committed flash when applicable. Compare each transition and
each matching point across builds. Investigate any unexpected change,
including unnamed IDs and differences outside the current-value column.

From this worktree use `python3 -I ../firmware/camera/pen_camera.py`
with `snapshot e-p3` on complete `@S` to `@E` responses (616 rows,
five values each). Run `check before.json after.json` for no change.
For an intended change, add `--expect reviewed.json` with the exact
transition defined before testing the candidate. Use `diff` to investigate
mismatches. Check
Picture Mode (169), Slow Limit (269), ISO-AUTO (356), Image Aspect (392)
and IS (425) as relevant. Read 7040–7045 with the guest info getter:
the formatter omits those rows. If the full report is unavailable,
record actual getter assertions and the gap. Never invent report rows.
Keep the LCD, saved image and camera checks for each group.

### BODY 1.Q counter-style labels

**Camera result on combined BODY 2.7:** The owner confirmed Battery %
and Film name work as expected.

On the combined build confirm **BODY 2.7**. Keep IS **OFF**. Use A and 3:2. Turn on
**Battery %** and **Film name**.

1. Select **ORANGE & TEAL**. Compare both labels with the remaining-shot
   count at bottom right. Check readability over a light and a dark scene.
2. Press INFO for the histogram. The entire name should stay above **A**,
   clear of the graph. Half-press and release. Check for any jump or blink.
   Clean INFO should hide both labels. The next INFO should restore them.
3. On this same build, complete any outstanding [focus checks](#body-1d-smooth-focus-frame)
   including HALF, colour, AF restoration and restart. Use the new label
   positions above throughout.

**Checked on the computer, not on a camera:** On 1.D the linked tests
reproduced the jump with LEICA M and the shorter percentage. On
[1.Q](../specs/issue-201-e-p3-min-shutter.md#group-2-body-1q) the tests
cover ten sample names and percentages 1–100. This trial has seven
built-in film labels and no SD reader. The display doubles the
overlay pixels, so the edges differ from the native counter. The camera
check covers how the lettering looks and whether it stays steady.

The packed build passed all 28 replays, boot and updater 10/10 and
live view 77/77. All 113 five-aid updates kept the focus corners and
colours during HALF, including 14 without a native frame buffer.
In A mode, ORANGE & TEAL and 100% stayed pixel-identical through
histogram INFO, HALF and release. Clean INFO cleared both. No other
part of the six comparison screens changed from 1.D.

**Settings:** [1.D and 1.Q matched at 16 checkpoints](../specs/issue-201-e-p3-min-shutter.md#compare-settings-on-1d-and-1q),
including separate cancellation and confirmation for Battery % and
Film name. Both choices survived restart from the emulator's saved flash.

### BODY 1.D smooth focus frame

For the combined trial stay on **BODY 2.7**. These checks started with
[1.D](../specs/issue-201-e-p3-min-shutter.md#group-2-body-1d), SHA-256
starting `b854ef9a`. Keep IS **OFF**. Use M, 3:2 and manual focus.
Start with peaking and Zebra off.

1. Turn **Focus meter** off, then on. The faint inner brackets should
   give way to just the white corners. Check normal and histogram INFO.
2. Aim at printed text. Turn the ring slowly through focus and back.
   Then hold still near the sharpest point and half-press. Check whether
   the line ends flutter or the whole frame disappears. If the whole
   frame goes, note whether Battery % and Film name also go.
3. Repeat with peaking and Zebra on. Hold the shutter halfway and pan
   across a bright edge. Check that both colours stay visible as the
   edge moves. Check that Film name stays above M on histogram INFO.
   Return to AF and check the native target, target selection and Face Priority.
4. Power off and back on. Check that Focus meter, peaking and Zebra
   kept their settings.

**Checked on the computer, not on a camera:** The new centre check
found 154 stock pixels on 1.X. Its frame opened on a contrast change
from 255 to 245. The linked 1.D test holds the closed frame across that
sequence and one blank sample. On the packed 1.D image, the extra
pixels fell to zero. All four corners remained visible over 36 display
updates as the frame closed, opened and closed again. A separate 400 ms
half-press on 1.X and the first 1.D revision hid the entire frame for
eight display updates. Ordinary key presses also triggered the loss
in nine of twelve holds on the first 1.D. On the same twelve timings
the revised 1.D kept all four corners visible through all 449 updates,
including 58 without a native buffer. `withdrawnTarget` checks that
case on the packed image after cycling INFO. A separate five-aid test
on the preceding revision found both red peaking and magenta Zebra
turned black for three updates as the subject moved. The latest 1.D
passed `heldWidgets` with both colours intact on all 113 updates,
including six without a native buffer. Real lens response,
moving highlights and the timing of the physical LCD still need the camera.

**Settings:** [1.X and 1.D matched at 16 checkpoints](../specs/issue-201-e-p3-min-shutter.md#compare-settings-on-1x-and-1d).
MENU kept Focus meter off, OK turned it on and a restart from saved
flash kept it on. The comparison covered 616 native rows and all six
private settings. Physical power-off persistence still needs the camera.

### BODY 1.X closing focus frame

The owner found the 1.U `REL` label too large and too close to the
subject. 1.X uses the four corners as the meter. The owner saw a second
set of faint brackets inside them and intermittent blinking.
The rectangle indicates the highest recent contrast in the centre,
so use a fixed subject and keep the camera still.

1. Confirm **BODY 1.X**. Keep IS OFF. Select 3:2, MF and **Focus meter**
   in Custom A. Start with peaking and Zebra off. Turn on **Battery %**
   in Custom D. Look above MF for small white digits with an outline.
   Pan between light and dark areas. Check readability and that the
   scene shows through the digits without a black panel.
2. Aim at printed text. Focus slowly through sharp detail and back.
   Look for all four sides growing from the corners, meeting without
   gaps, then reopening as detail softens. Report a jump, delay or
   flicker. There should be no `REL` text or separate bar.
3. Turn peaking and Zebra back on. Enable **Film name** in Custom D
   and select ORANGE & TEAL. Look above the shooting mode letter,
   below the touch button. Check that the whole name is readable
   against a bright and a dark scene, with no panel or flicker.
   Cycle INFO. The name should move under the percentage for the
   histogram, disappear in clean view and return above the mode.
   If Myset or AE Lock appears there, check that neither is covered.
   Return to AF.
   Check that the frame clears and Face Priority returns.

**Checked on the computer:** The pinned 1.X passed all 28 replays,
10 boot and updater checks and 77 live checks. The new LCD check rejected
the old 1.U bar.
The 1.X overlay test checks both directions, a gap just below peak,
the joins at peak, settings changes and a 15-character film name.
The battery test rejected the old panel and checked all 100 readings
for a clear background and a thin outline. The film label test rejected
the old top-centre panel and checked all seven named looks, including
with Battery % off. The previous stacked layout failed the above-mode
check. The emulator tested the histogram and injected stock pixels on
all three display layers. Actual Myset and AE Lock positions need the
camera. [Settings matched 1.U at 16 checkpoints](../specs/issue-201-e-p3-min-shutter.md#compare-settings-on-1u-and-1x),
including MENU cancellation, OK and restart for each of the three aids.
Real lens response, motion and readability against a moving scene need the camera.

### BODY 1.U all ten ART previews

**Camera result:** The owner confirmed Zebra, peaking, peaking colours,
peaking levels and a responsive focus meter. The `REL` label's font
and position need correction. Both ART 10 RAW+JPEG pairs (0916 and 0917) have matching
effect and crop metadata. Continue on 1.U with the [focus and controls checks](#remaining-controls-on-1u).
Only repeat a preview or capture step below if it was missed.

This trial changes the preview timers for ART 5–10. Use the built-in
looks. The emulator can check firmware scheduling but cannot measure
the camera's image processing time, LCD smoothness or shutter response.

[Settings comparison](../specs/issue-201-e-p3-min-shutter.md#compare-settings-on-1r-and-1u):
1.R and 1.U matched at 14 checkpoints across all ten slots, a reversed
selection and a flash-only restart (616 rows plus six private getters).
Both returned to Natural after that restart.

1. Confirm BODY 1.U. Keep IS OFF. Use A, 4:3, single drive and the same
   scene with Zebra and peaking off. Pan past a vertical edge in Natural,
   then select ART 1 through 10 in order with OK. Pan after each selection.
   Compare motion with ART 1. Note the slot if the picture stalls, tears
   or loses its effect. Pay particular attention to Diorama and Dramatic Tone.
2. On ART 5–10, half-press, take one RAW+JPEG pair and check immediate
   review and playback. Check that the saved effect matches the preview.
   Report any delay or missing file with the slot and filename.
3. Compare the first shot of a short burst on ART 1, PRO-MIST, TRI-X 400
   and CINE 800. The [emulator timing comparison](../specs/issue-201-e-p3-min-shutter.md#art-5-and-6-burst-timing)
   found a later first request on TRI-X 400 and an earlier one on CINE 800.
   Note any noticeable shutter delay. Check that MENU responds after review.
   Return to single drive and Natural, then restart and check live view.

#### Remaining controls on 1.U

1. Keep IS OFF. The owner supplied the 1.U photo. Use the
   [closing frame check](#body-1x-closing-focus-frame) for its replacement.
2. Cycle INFO to clean view and back. Switch back to AF and check
   Face Priority returns to its original setting. Half-press and release,
   then check that MENU opens on the first press.
3. At 65:24, open Picture Mode via Fn. Check for a grey block above
   the icon, select Muted and confirm the aspect stays at 65:24.
   Restart normally and check the saved Fn assignments and aid settings.
4. Run the [25 mm Min shutter comparison](#body-1g-camera-sequence)
   below the ISO ceiling. Record both shutter speeds and ISO values.

### BODY 1.R PRO-MIST preview

Camera result: the owner confirmed the preview slowdown is fixed.
The first-shot comparison and the remaining controls are unconfirmed.

On 1.N, ART 1 was smooth and PRO-MIST was slow even with Zebra off.
The [preview replay](../specs/issue-201-e-p3-min-shutter.md#group-2-body-1r)
checks buffer changes and blend jobs. Only the camera can show whether
the processor keeps up, the soft effect looks right and the LCD stays
smooth while panning.

The [settings comparison](../specs/issue-201-e-p3-min-shutter.md#compare-settings-on-1n-and-1r)
matched 1.N at all six checkpoints. Both builds returned to Natural
when the emulator restarted from flash alone. It does not simulate
the normal power-off save.

1. Confirm BODY 1.R. Keep IS OFF. In A, 4:3, single drive, leave Zebra
   and the other aids off. In daylight, pan past the same detailed edge
   in Natural, ART 1, PRO-MIST and ART 1 again. Keep the shutter released.
2. On PRO-MIST, check that bright edges still look soft. Half-press,
   release, then shoot one RAW+JPEG pair. Check review, save, return to
   live view and the first MENU press.
3. Compare a short sequential burst on ART 1 and PRO-MIST. Does the
   first shot feel slower on PRO-MIST? The emulator measured a longer
   wait than on 1.N for that burst, but a similar wait to ART 1.
   Return to single drive.
4. Power off normally and restart. Note the selected Picture Mode.

### BODY 1.N blinking

Camera result: Zebra now stays steady. Turning it off did not help
the slow preview. The owner isolated that to PRO-MIST (ART 2);
ART 1 is smooth.

[Settings comparison](../specs/issue-201-e-p3-min-shutter.md#compare-settings-on-1k-and-1n):
1.K and 1.N matched across all 616 rows at seven checkpoints. Cancelling
High left Zebra off. Selecting High and restarting from flash kept High
and the other five overlay settings. The emulator checked these six
private values separately through the firmware getters.

Confirm BODY 1.N. Keep IS OFF. Use the same Zebra level and scene
that blinked on 1.K, with the other aids off and the shutter released.

1. Hold a large, clearly overexposed patch steady for ten seconds
   in daylight. Does the whole warning drop out, even briefly?
2. Pan to a darker area and back. Check that the marks follow the
   bright area, disappear in the dark and return without blinking.
3. Half-press for AF, then release. The native AF box should take
   priority. Check that Zebra returns when the box clears.

If it still blinks, note whether the entire warning disappears at
once or just the edges change. A short phone video would help.

### BODY 1.K Zebra trial

Camera result: the owner confirms Zebra and the level work. The
warning still blinks. Investigate that separately from coverage.

Keep IS OFF. Confirm BODY 1.K. Start in A, Natural, 3:2, with the
shutter released. Use normal shooting information. Turn off peaking,
focus meter, film name and battery percentage to isolate Zebra.

1. Set Custom D → Zebra to High. Aim at an evenly lit midtone.
   Check that the fixed pink strip on the right has gone.
2. Fill the view with a white wall or sheet of paper. Increase exposure
   until the whole centre is marked. Check whether the warning reaches
   all four edges. Move a bright edge left and right across the picture.
   Does the warning follow it? If a gap remains, photograph the LCD
   with the aspect badge visible.
3. Switch to 4:3, then 16:9. Check the warning reaches the edges of
   the picture and leaves the black bars clear. Turn Zebra off and
   check the marks disappear.

Note any blinking with Zebra alone. This trial changes where the
camera samples and draws marks, not when the display refreshes.

### BODY 1.J display trial

**Camera result:** The shooting photo shows 100%, PRO-MIST, the REL
meter, yellow edge marks and a vertical pink strip near the right edge.
The owner reports incomplete Zebra coverage and blinking overlays.
Picture Mode is unconfirmed. Hold the combined build.

**First isolation check on 1.J:** With the same scene and settings,
turn only Zebra off in Custom D. Return to shooting, with the shutter
released. Does the pink strip disappear?

Original sequence: keep IS OFF. Start with the shutter released and
normal shooting information visible.

1. Select A, 65:24 and Natural. Compare the top right of the flash and
   Fn Picture Mode selectors. The grey block above the icon should be
   gone. Choose Muted with RIGHT, press OK and check that 65:24 stays.
2. Set 4:3, MF and LEICA M. Enable Focus meter and Peaking in Custom A,
   then Battery %, Film name and Zebra in Custom D. In normal shooting
   check the percentage, name and meter. Frame a bright window and focus
   through a sharp edge. Check for stripes, coloured edges and meter
   movement. Cycle INFO to clean view and back. If anything is missing,
   photograph the normal shooting screen before opening another menu.
3. Return to AF, half-press and release. Check AF marks, the first MENU
   press and the return to shooting. Check that Face Priority returns to
   its previous setting. Check the saved choices on restart.
4. If still outstanding, use the [25 mm comparison](#body-1g-camera-sequence)
   to check Min shutter below the ISO ceiling. Save a RAW + JPEG pair.

### BODY 1.H retest

**Camera result:** Both Fn actions work. The photo shows a grey block
above the Picture Mode icon. Focus meter, Peaking, Zebra, Battery % and
Film name are present in the menus but do not work in shooting. The
below-ceiling Min shutter comparison is still outstanding.

Original sequence: keep IS OFF on this body. Use a charged
battery, English, P, single drive and the normal INFO display.

1. Check **Setup → Firmware → Body 1.H**. Assign Picture Mode to Fn1
   and Image Aspect to Fn2. Restart without moving the mode dial. From
   shooting with the shutter button fully released, press Fn2 once:
   the aspect should advance. Press Fn1 once: the Picture Mode choices
   should open immediately. Swap the assignments and try both again.
2. In MF, turn on **Focus meter** and **Peaking** in Custom A. Turn the
   focus ring past a sharp edge. Check that the meter responds and
   **Peaking level** changes how much of the edge lights up. Switch to
   AF and check that the original Face Priority choice returns.
3. In Custom D enable **Battery %**, **Film name** and **Zebra**.
   Select a film and frame a bright highlight. Check the name, percentage
   and stripes. Cycle INFO to the clean display and back. Half-press,
   enter MENU and return. Check for stuck marks and a missed first press.
4. Check **Min shutter** in Custom E using the [25 mm comparison](#body-1g-camera-sequence)
   if it is still outstanding. Save a RAW + JPEG pair. Check immediate
   review, playback and the first MENU press. Restart and check the saved
   button assignments, aids and speed.

Stop on a hang, restart, blank display or failed save. Note the last
action and the filename if there is one.

### BODY 1.G camera sequence

**Result:** The owner confirmed startup and stability, crops, SCP and
review. Both buttons worked with stock assignments but neither new
assignment acted. Peaking, zebra and the focus meter did not appear.
Face tracking turned off in MF. Min shutter was present but the owner
reported no effect. Battery percentage, film name and the return to AF
are unconfirmed. The owner requested sentence case for the new rows.

**Checks on the installed 1.G, no update required:** With the shutter
released, try both shortcuts before and after turning P → A → P. In MF
with Focus meter on, cycle INFO back to the normal display. Check whether
Battery % and the film name on an ART look appear there.

At 25 mm and f/4 the owner saw 1/60 s at the ISO 3200 ceiling for both
Min shutter settings. For a comparison below the ceiling, use A, f/4,
Auto ISO, flash off, X-Sync 1/180 and the same 25 mm lens. With Min shutter
at 1/30, find a brighter scene giving about 1/60 s at ISO 400–800.
Change only Min shutter to 1/180. Record both shutter speeds and ISOs
on half-press or in playback.

### Checked on the computer, not on a camera

On 1.K, `E085_REFRESH_IMAGE` reproduced 23 blank overlay updates
in 105 commits with fixed bright video. Adding missed sensor wakes
raised the total to 43 blanks in 150 commits. The same replay on 1.N
interrupted four redraws and showed **zero blanks in 150 commits**.
Both buffers refreshed and the warning cleared on grey. The emulator
varies sensor timing relative to the LCD. It cannot measure the
camera's timing.

On 1.J, `E085_ZEBRA_IMAGE` checks a grey 3:2 scene with dark and bright
row padding, then highlights on both sides. Bright padding produced
a pink strip in the emulator. An emulator-only change to the horizontal
sampling removed the strip and kept both highlights. The camera check
matters because the emulator supplied the video samples.

`E085_ZEBRA_COVERAGE_IMAGE` isolated a second problem on 1.J. With
the entire 3:2 scene overexposed, Zebra covered only 592×408 of the
720×480 LCD before the stock icons. Even clipping every padding sample
only increased this to 624×408. Both checks passed on the packed
1.K updater. Zebra reached 720×480 at 3:2 and padding no longer
affected any of the [nine aspects](../specs/issue-201-e-p3-min-shutter.md#group-2-body-1j).
The camera must confirm where the picture ends and any black bars start.

On 1.H the new [display checks](../specs/issue-201-e-p3-min-shutter.md#group-2-body-1j)
reproduced the grey block and, with simulated LCD bus address readback,
the loss of all five aids. Packed 1.J passed both checks among 23
feature replays, 10 boot and updater checks and 77 live checks.
Virtual updates between 1.H and 1.J matched all four flash blocks
in both directions. The emulator
cannot tell us which address bits the physical controller returns or
when the LCD scans those pixels. The camera checks above cover that gap.

The [pinned BODY 1.H build](../specs/issue-201-e-p3-min-shutter.md#group-2-body-1h)
passed 21 feature replays, 10 boot and updater checks and 77 live checks.
Virtual updates between 1.G and 1.H matched all four flash blocks both ways.

The [ten-slot BODY 2.7 candidate](../specs/issue-211-e-p3-ten-art-slots.md#builds-reproduce-and-rebuild)
passed 25 feature replays, 10 boot and updater checks and 77 live checks.
The emulator saved one Natural ORF and all ten named RAW + JPEG pairs.
With a truncated ART10 file, restart retained the selection and restored
the stock description. Virtual updates between 1.H and 2.7 matched all
four flash blocks both ways. The emulator cannot establish SDXC timing,
hardware cache behaviour, real sensor output or power-off persistence.

`E085: both Fn shortcuts before the first dial change` reproduces both
missed actions on 1.G. The earlier replay turned the dial first.
The [live mechanism checks](../specs/issue-201-e-p3-min-shutter.md#mechanism-state-during-live-view)
reproduce both missed actions even after a dial change, plus the missing
meter, peaking and zebra. They run the camera's own state transition
from a live exposure request. All three checks passed on packed 1.H.
The physical state, lens response and LCD
timing remain unmeasured. In the [Auto ISO comparison](../specs/issue-201-e-p3-min-shutter.md#metering-a-uniform-scene)
the faster menu setting raised both shutter speed and ISO in A and P.
Both settings allowed slower speeds at the ISO ceiling. The lab uses
synthetic light, no lens and an ISO 1600 ceiling.

### Original 1.G sequence

Use a charged battery, English, IS OFF, Natural, 4:3, single drive and
Large JPEG + RAW. Stop on a blank screen, a missed first MENU press,
a hang, restart or failed save. Note the last action and filename.

1. Check **Setup → Firmware → Body 1.G** and restart. Before reassigning
   anything, try Fn1, Fn2 and a half-press in M. Check that the meter
   responds and the display returns. Open and close MENU.
2. In P assign **Picture Mode** to Fn1 and **Image Aspect** to Fn2.
   With the cursor on another setting, press Fn1 once. The choices should
   appear immediately. Check 3:4, 5:4 and the wide ratios on the Super
   Control Panel. Swap the buttons and try again.
3. Shoot a round object at 4:3 Natural, 21:9 TRI-X 400 and 65:24 CINE 800.
   Compare its shape in live view, immediate review and playback. Check
   zoom and the first MENU press after each save. Keep the pairs for
   checking crops and names on the computer.
4. In Custom A try **FOCUS METER** and **PEAKING** in MF. Focus on a
   sharp edge. Face Priority should show OFF and restore your eye choice
   in AF. In D try **ZEBRA**, **FILM NAME** and **BATTERY %**. Change
   crop, cycle INFO, enter MENU and return. Check for stuck marks.
5. In E set **MIN SHUTTER** beside ISO-Auto. Check A and P as light falls.
   Restart on 5:4 and check the saved speed, buttons, framing and aids.
   Keep IS OFF throughout on this camera.

### Evidence

On 28 December the owner
confirmed BODY **1.P** and live view after a power cycle with the
[P1 probe](../specs/issue-138-e-p3-baseline-site-map.md#8-new-build-spec-probe-tests)
on the fixed-IS-OFF 1.7 base. This confirms the marker was readable.
It does not establish execution in the added range, card timing, task
stack headroom or cache visibility for the SD reader.
The owner then reported that **1.I** worked in the IS OFF trial.
The [1.V image](../specs/issue-203-e-p3-vignette.md#builds-reproduce-and-rebuild)
retains those seven IS edits and has no custom SD reader or live overlays.
The owner reported good startup and aspect behaviour on 1.V. The photo
shows a [font mismatch](../specs/issue-145-e-p3-aspect-ratios.md#body-1v-camera-report)
in Live Control. The returned card still had 17 RAW+JPEG pairs, all
4:3 with the default ImageDescription. None verified a new crop. The
owner requested a separate lettering trial on the same 1.V base.

On 29 December the owner reported stable operation and available crops.
The [1.V lettering trial](../specs/issue-145-e-p3-aspect-ratios.md#body-1v-lettering-revision)
returned eight new RAW+JPEG pairs. All 16 files decoded. All crop codes,
rectangles and film descriptions matched. The card also retained all 34
earlier files byte for byte. The owner confirmed on the camera that the
corrected crop digits match the original Olympus font.

The [1.G controls build](../specs/issue-201-e-p3-min-shutter.md#group-2-body-1g)
passed 17 feature replays, 10 boot and updater checks and 77 live checks.
The emulator showed Body 1.G and the corrected SCP digits. It opened no
LUTs with six valid files present. The physical LCD, real-light exposure,
focus response, power-off persistence and save timing need a camera check.

On 28 December the archived six-slot image passed all 21 emulator
replays, 10/10 boot and updater checks and 77/77 live checks. Its
SHA-256 is `15818364612284a2136d85222a24190acfde8838e0779fabbe89f1c5042c2790`.
Both local copies matched that hash after the probe passed.
The six-slot and first ten-slot builds also display 2.7. Both are
superseded. Use the [combined build](#grouped-camera-trials) for this trial.

On the camera-tested 1.7 base, the Firmware screen allocates 936 bytes
at `0x6F0027AC` and writes the value at offset 928. The proposed `1.P1`
needs ten bytes including the UTF-16 terminator. Use `%X.P` at
`0x6EA7F000` instead: `1.P` and `2.7` each fit in eight bytes.

## Detailed checks for the final 2.7 trial

These are the full release checks. The [combined camera retest](#combined-camera-retest-a9c09a33)
records the narrower scope of the failed `a9c09a33` trial.

Use English. Start with the standard controls, Natural, 4:3, single
frame, IS OFF and a charged battery. Keep IS OFF on a body with a faulty
stabiliser. Save the card's existing `LOOKS` folder on the computer and
start without it. Keep the photos. Use Large JPEG + RAW and record the
first filename of each group so that the files can be matched to the
settings later.

## Startup and controls

1. Check **Setup → Firmware → BODY 2.7**. Record the other component
   versions and compare them with stock. Stop if startup or the BODY
   line is wrong. The label alone does not verify the rest of the build.
2. Before changing the default assignments, point the camera at a
   steady light in M. Keep the shutter speed, aperture and ISO fixed.
   Open the Fn1 panel, press Fn2, move right then left and half-press.
   Open and close MENU. Repeat Fn1, Fn2 and half-press. Check Fn2 on
   its own and leave with a half-press. Repeat with Fn1. Stop if either
   button blanks the display and the camera stops responding. Record
   the button, assignment and layout. Compare the exposure scale with
   stock, including the sign and value after the panel closes.
   In P, assign **Picture Mode** to Fn1 and **Image Aspect** to Fn2.
   Select a look with Fn1, then select Natural again. Try OK, MENU and
   half-press to leave the picker. Swap the assignments. Check the
   original button functions are still available and the movie button
   has not changed. Repeat with Live Control and the Super Control
   Panel. One press must open Picture Mode choices. A highlighted tile
   alone fails. First leave the cursor on Image Aspect or ISO. Press
   Fn twice, leaving the choices each time. RIGHT must change Picture
   Mode, and ordinary OK must reopen the previous row or tile.
3. Open the aspect list from the menu, Live Control and the Super Control
   Panel. Check the digits on both highlighted and unselected tiles.
   Cycle both ways through the ends. Check a single Fn press takes
   one step in P/A/S/M. Try it with the shutter half down, in ART, iAUTO,
   SCN, movie, playback and a menu. None should advance the aspect.
4. Save a shot at each ratio. Include edge detail and a centred target.
   Check the boxed ratio icon, masks, AF box and touch position. Compare
   a circle in live view, the immediate post-shot display and playback
   separately. Check zoom. Repeat with the film label and zebra enabled
   and look for marks left in the previous crop.
   Repeat XPN and 21:9 with multiple exposure if available. Compare the
   shape of the circle during the intermediate review and in the final
   image. Opening and leaving a control without a change must keep the frame.
   Leave 5:4 selected and power-cycle. Check the frame and both swapped
   assignments before pressing OK.

| Order | 4:3 | 16:9 | 3:2 | 6:6 | 3:4 | 5:4 | 2:1 | 21:9 | XPN |
|---|---|---|---|---|---|---|---|---|---|
| Large JPEG | 4032×3024 | 4032×2272 | 4032×2688 | 3024×3024 | 2272×3024 | 3776×3024 | 4032×2016 | 4032×1728 | 4032×1488 |

## Focus, exposure and live display

1. Select a particular eye in Custom A. Check that the icon, Live
   Control and Custom A agree. Change S-AF to MF with a face in frame.
   Expect OFF, a grey row, no face box and no editable eye selection.
   In Live Control try RIGHT and OK. In Custom A check whether the
   cursor skips the grey row in both directions. Do not edit the
   adjacent setting. Return to AF and verify the same eye is selected.
   Repeat for the other eye, nearest eye, face only and Off. Compare
   S-AF+MF and C-AF with stock. Check a spare Myset saved and recalled
   in MF preserves the original eye choice on returning to AF.
2. In A turn on **Focus meter** and **Peaking**. Try Red, Yellow and White,
   then Low, Normal and High on the same detail. Check that the corners
   grow into a rectangle as focus improves. Try a flat wall and a crop border.
   Neither aid should remain in AF. Check native MF Assist and zoom.
   Power off in MF with peaking enabled. After a cold start, move a
   sharp edge across the frame before touching any controls. Check
   that the marks follow the edge, the meter responds and Face Priority
   still shows OFF. Return to AF and check the saved eye and AF box.
3. In D turn on **Zebra**, **Film name** and **Battery %**. Move a bright detail
   through focus. Magenta takes priority over a coincident edge in MF
   and still appears in AF. Try all levels and Off. Check the percentage
   near the upper left at startup and after MENU. If a native low
   battery warning appears, it should take priority.
4. Cycle INFO including Image only, open Live Control, MENU and playback,
   then return to shooting. Look for stuck marks, an obscured label or
   damage to the green or orange AF boxes. Repeat after sleep and restart.
5. Check [Min shutter](../specs/issue-201-e-p3-min-shutter.md#camera-checks)
   beside ISO-Auto in E. Compare A and P with stock under falling light.
   Record focal length and the Auto ISO ceiling. X-Sync stays in F. Check
   cancellation, both list ends and the saved speed after a real power-off.
6. On a working stabiliser only, compare IS OFF and I.S. 1/2/3 with
   stock after restart. Record any blink, error or unexpected movement.

## Looks and files

1. At 4:3 compare ART 1–6 in the Picture Mode picker and on the ART dial:
   LEICA M, PRO-MIST, ORANGE & TEAL, EVERYTHING, TRI-X 400 and CINE 800.
   Check the label, preview and a single shot of each. Check Natural
   and an unmodified ART slot as controls.
2. Select sequential drive where stock allows it. Take a short burst in
   each slot. In ART 6 release promptly once and hold HALF through the
   end of the burst once. Check review, return to live view, first MENU
   press and every file. Record save times and any missed input.
3. Power off. Try just the prepared `LOOKS/ART10.LUT`. Check the slot
   shows **CUSTOM 10** and a RAW + JPEG pair saves. Check ART9 still
   shows Gentle Sepia. Power off and try [all ten files](../specs/issue-211-e-p3-ten-art-slots.md)
   from `LOOKS/ART1.LUT` to `LOOKS/ART10.LUT`. Use distinctive names and
   matched vignette gains in 2, 5 and 6. Restart. Record whether the
   custom names appear on first entering shooting. A late reader should
   leave all built-ins selected for that boot. Record that as a missed
   load. Names must not change when reopening MENU or after HALF.
   Save one RAW + JPEG pair per slot. Check names, captures and corners
   on a flat subject at L/M/S. Alternate slots 2, 5 and 6 for 20 shots.
   The test files deliberately darken the corners in those three slots.
   Compare preview and saved shading. Check for progressive darkening,
   stale effects or mixed-up names.
4. Restart with ART10 selected and its file absent. Expect Dramatic Tone
   and the stored camera settings, with the other custom slots intact.
   Check a short movie, playback, zoom and a redeveloped RAW file.
5. On the computer check JPEG dimensions and the full-frame ORFs. For
   XPN the ORF should report `AspectRatio` 7,1 and `AspectFrame`
   (0,768,4031,2255) within the 4032×3024 active area. For 21:9 expect
   8,1 and (0,648,4031,2375). Open the files and check the actual detail
   at the edges. The emulator does not encode the sensor image.
6. Compare `ImageDescription` in each JPEG/ORF pair against the active
   name. Test an owner description separately: it should survive both
   outputs. Include a bracket where the selected Picture Mode differs
   from the shot. Check RAW `0x052F` even if `0x0529` is clear. Compare
   the supported WB, matrix and wheel fields in `ImageProcessing/0x0635`
   with the supplied look. ART7–10 keep their native colour stages.
   Compare brightness and corner shading in the actual images.

Restore the original `LOOKS` folder. Before returning to older firmware,
set Natural, 4:3, stock button assignments and IS OFF. Check any Mysets
that could recall new values.
