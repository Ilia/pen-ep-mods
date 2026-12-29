# E-P5 settings checks for every candidate

Run these alongside the E108 feature and recovery checks. A matching
report cannot prove how a photo looks or that a real power cycle works.
Keep the build's hardware checks on its camera sheet.

1. Record the stock and candidate hashes, emulator revision, start mode,
   starting settings and identical key sequence. List the settings each
   action should change and the neighbours that must stay put. A label
   change should produce **no** stock-versus-candidate differences.
2. Take two idle readings as a control. For both images, compare settled
   states before editing, after moving a selection and cancelling, after
   confirming a different value, and after restart. Compare corresponding
   checkpoints across images **and** transitions within each image. Check
   the highlighted item changed before accepting a cancellation result.
3. Check Picture Mode (111), the selected ART variant and Image Aspect
   (271) together. Compare the actual live mode and variant too. Watch
   neighbouring settings, the other ART variants, Peaking Settings (570)
   and MF Assist Peaking (571). Review every changed row, including
   unmapped IDs and changes outside the first column. Document incidental
   stock behaviour instead of silently ignoring rows.
4. For persistence, give the guest bank writer the complete MODE (128 KiB)
   and EEROM (64 KiB) once. Start a fresh machine with **only** its flash
   pages, no RAM snapshot. Verify the saved choice and the first live
   state. See `emulator/e108/banks.test.mjs` at `06f7ba8`.

## Offline reader

Use the shared `camera/pen_camera.py` from the coordinator's checkout.
From the code directory, with fresh output filenames:

```sh
reader=firmware/camera/pen_camera.py
python3 -I "$reader" info e-p5
python3 -I "$reader" snapshot e-p5 stock.txt > stock.json
python3 -I "$reader" snapshot e-p5 candidate.txt > candidate.json
python3 -I "$reader" diff stock.json candidate.json
# The label-only build must match stock at each checkpoint.
python3 -I "$reader" check stock.json candidate.json
```

For E108 1.8 a complete `getmodeinfo` response has `@S`, 821 rows
(0–785 and 1000–1034, five signed values each), then `@E`. Diff exit
0 means equal, 1 means inspect differences, 2 means invalid input.
Never fill missing rows, convert a binary bank into a report or treat a
truncated report as a pass. If the formatter cannot run, assert the
firmware getters and saved/live state in the emulator. Record the missing
coverage, values observed and results in that build's test notes.
