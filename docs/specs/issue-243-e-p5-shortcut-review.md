# E-P5 Fn and Magnify shortcut review

[The shortcut draft](https://github.com/Ilia/pen-ep-mods/pull/232)
at `1f0949a671ce0e2047337358d1ecd4f8ceb39665` reproduces the isolated
BODY 1.Q inputs. The base `06f7ba8` alone cannot reproduce them.

## Identify the tested version

All six changes relative to `06f7ba8` match the local experiment
byte for byte. I checked all 20 entries of the archived 29 December
`sources.sha256`: the six files below, 13 build specs including the
regenerated one, and one stock peaking test. The latter matches
`a0cb6ac` and belongs to separate controls, not the 1.Q build.

| Change | Purpose |
|---|---|
| `research_notes/E-P5 integration/{build,test}_shortcuts.py` | Verify the stills and selector inputs by hash, use the first two edits once, reject overlapping edits and set BODY 1.Q. |
| `emulator/{check,test}_e108.py` | Add 12 button cases to the 44 stills checks and point all image variables at the same container. |
| `emulator/e108/description.mjs`, `emulator/check_pen.test.mjs` | Require the description branch on 1.Q, including a negative control with the branch removed. |

## Builds: reproduce and rebuild

| Spec | SHA-256 of E1089999.BIN | State |
|---|---|---|
| `builds/e-p5-v27-selector.json` | `425f040998ded22ee2a7fc38e3d4ab8342758540839ebefdd43bcd3f3170f72d` | BODY 1.O, isolated shortcut control |
| `builds/e-p5-v27-shortcuts.json` | `9eb2315109bc6349ebe3f26f395622405ca26d470ea8d8099173220c60190abf` | BODY 1.Q, emulator only, unpinned |

With `om-emu` at `291b4ab96180655dbcd89f1fb5f1491a1bc18c8e`:

```sh
python3 -I tools/fetch.py e-p5
python3 -I emulator/gen_e108.py
python3 -I tools/oe.py unpack firmware/OLY_E_108_1800_0000_0000.BIN
python3 -I 'research_notes/E-P5 button functions/build_selector.py' builds/e-p5-v27-selector.json
python3 -I 'research_notes/E-P5 integration/build_shortcuts.py' builds/e-p5-v27-shortcuts.json
python3 -I 'research_notes/E-P5 integration/test_shortcuts.py'
python3 -I emulator/test_e108.py
python3 -I tools/make.py builds/e-p5-v27-selector.json builds/e-p5-v27-shortcuts.json
python3 -I emulator/check_e108.py --shortcuts build/e-p5-v27-shortcuts/card/DCOLYMP/E1089999.BIN
```

The 480-operation generated manifest matched the archived file exactly:
`e7f67b00089de96e2f1e95f65a4ee2736b0b815a93d76f9fba013fbcf79b4682`.
The two builder and four runner tests passed. On both archived
`reports/E108-2026-12-{29,30}/combined.tap` runs I rechecked the eight
groups with the draft's `verify` and matched the final image digest.
Both passed all 56 names with zero failures, skips, cancellations or
TODOs. These are repeated runs, not 112 distinct checks.

## Settings and controls

The stock Button Function menu lacks these two assignments. Use the
standalone selector for the new interactions and stock 1.8 for common
inputs. The assignment test cancels a highlighted new choice before
committing either order. It checks Fn and Magnify plus Movie and four
other assignments. The bank writer gets the RAM snapshot once; fast
and ordinary restarts get only its flash pages.

The selector test opens on Natural, moves to Muted and reopens there.
**MENU cancels an assignment, but does not undo a direct selection.**
After LEFT and two MENU presses the selected mode is Natural. The
other button changes 4:3 to 16:9 and back. Selecting ART 2 writes one
JPEG, checks the recorded effect and description, then reopens on
ART 2. Both button orders pass. This is a picker, not the proposed
one-ratio-per-press feature.

I verified the archived capture and expectation hashes, then repeated
the shared reader checks from the code directory:

```sh
python3 -I firmware/camera/pen_camera.py snapshot e-p5 "$capture" > "$snapshot"
python3 -I firmware/camera/pen_camera.py check "$stock" "$candidate"
python3 -I firmware/camera/pen_camera.py check "$before" "$after" --expect "$expected"
```

Use `firmware-210/build/settings-e108-suite/{stock,selector,combined}-<step>.txt`
and `firmware-210/build/settings-e108-1.8/stock-<before>-<after>.diff.json`.
All eight 821-row reports per image matched stock. Both candidates
matched all seven stock expectations: idle repeat unchanged, English
1009, ART 5 rows 111/262/295/363, cancellation unchanged, confirmation
271, fast restart third fields of 111/271, ordinary restart unchanged
from confirmation. Saved/live ART 5 variant 1 and 16:9 were restored.
This common-input test does not exercise shortcut assignment.

### Fresh shortcut reports

I ran the Button Function sequence from `fn-assign.test.mjs` through
the first cancellation (ten Down presses, MENU), then reopened the
picker and used the two assignment orders in `fn-selector.test.mjs`.
I used `getmodeinfo` at the CPU 0 idle hook as in
`board/210:bodies/e-p5/SETTINGS.md`, with the shared reader above.
All 16 paired 1.O/1.Q reports matched across all 821 rows. The 32
within-image transitions matched these expectations in both orders:

| Checkpoint | Only permitted change from preceding state |
|---|---|
| Cancel, relative to stock English | None |
| Assign and exit | 47/49: 15132/2268 → 111/271 or 271/111 |
| Flash only, fast for Fn Picture Mode, ordinary for Magnify Picture Mode | None |
| Picture Mode, RIGHT, OK | 111: 2 → 3 |
| Picture Mode, LEFT, MENU, MENU | 111: 3 → 2 |
| Image Aspect, RIGHT, OK | 271: 1 → 3 |
| Image Aspect, LEFT, OK | 271: 3 → 1 |
| Picture Mode, six RIGHT presses, OK | 111: 2 → 101 |

Only the first two fields changed in the listed rows. At each step
the live and stored mode agreed, both variant bytes were zero,
Movie stayed 44 and the other assignments stayed 2255/2075/85/16.
The image hashes matched after rebuilding both controls.

The standalone selector retains stock ART 5 speed. Its earlier
full-speed timing assertion failed even though the separate control
matched stock cadence. BODY 1.Q passes the faster preview requirement.
Keep the speed distinction when integrating. Check real button timing,
return from review and persistence on the final camera build.
