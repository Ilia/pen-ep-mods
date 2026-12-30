# E-P5 settings checks for every candidate

Run these alongside the E108 feature and recovery checks. A matching
report cannot prove how a photo looks or that a real power cycle works.
Keep the build's hardware checks on its camera sheet.

1. Record the stock and candidate hashes, emulator revision, start mode,
   starting settings and identical key sequence. List the settings each
   action should change and the neighbours that must stay put. A label
   change requires **exact equality** of all five values in every row
   between stock and candidate at each checkpoint. No exclusions.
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

## Capture from the E108 emulator

Use a fresh lab for each image. `emulator/e108/live.mjs` provides
`start` and `checkLive`; `emulator/e108/menu.mjs` provides `press`.
On stock 1.8 and the English label build, the app `getmodeinfo`
formatter is at `0x7E34CE45`, with saved register mask `0xF0` and
64-byte frame. Recheck this address and frame if MAIN changes.

At each checkpoint, stop on the CPU 0 idle hook. Save the registers
and console position. Use the `emulator/e085/lv.mjs` `callAt` pattern
with `callBytes` from `emulator/e085/frames.mjs`, scratch `0x30000`,
stack `0x3F000`, a return hook at `0x30007` and an instruction limit of
10 million. Require a normal return, restored SP and no extra virtual
card writes. Remove the hook and restore the registers and scratch
bytes. Save only the new console text, without rewriting rows.

For ART 5, check the saved pair at `0x6042E294` / `0x6041D7DF`
and live pair at `0x605EA1E3` / `0x605EA1E5` against the intended
mode and variant. Read the aspect byte through the pointer at
`0x603B9F2C + 8 * 0x308`. Use the variant for the selected ART slot,
not a single generic variant row for every mode.

## Offline reader

Use the shared reader on main from the code directory, with fresh
output filenames:

```sh
reader=firmware/camera/pen_camera.py
python3 -I "$reader" info e-p5
python3 -I "$reader" snapshot e-p5 stock.txt > stock.json
python3 -I "$reader" snapshot e-p5 candidate.txt > candidate.json
python3 -I "$reader" diff stock.json candidate.json
# The label-only build must match stock at each checkpoint.
python3 -I "$reader" check stock.json candidate.json
# For a feature with an intended change, review the baseline first.
python3 -I "$reader" check before.json after.json --expect reviewed.json
```

For E108 1.8 a complete `getmodeinfo` response has `@S`, 821 rows
(0–785 and 1000–1034, five signed values each), then `@E`. Diff exit
0 means equal, 1 means inspect differences, 2 means invalid input.
`check` must exit 0. For intentional transitions, specify the exact
reviewed changes in advance. Never generate them from candidate output.
Never fill missing rows, convert a binary bank into a report or treat a
truncated report as a pass. If the formatter cannot run, assert the
firmware getters and saved/live state in the emulator. Record the missing
coverage, values observed and results in that build's test notes.
