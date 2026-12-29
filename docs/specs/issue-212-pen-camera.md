# Compare PEN settings reports

Use `camera/pen_camera.py` with Python 3.10+ to check which settings changed
between two runs on the same model. It reads local files and writes JSON to
standard output. It does not acquire reports from a camera.

## Run from the repository root

Start with two plain text reports from the same formatter, one before and one
after the action. Use a fresh output filename for each snapshot: the shell
opens a redirected file before the reader can validate its input.

```sh
python3 -I camera/pen_camera.py info e-p3
python3 -I camera/pen_camera.py snapshot e-p3 before.txt > before.json
python3 -I camera/pen_camera.py snapshot e-p3 after.txt > after.json
python3 -I camera/pen_camera.py diff before.json after.json
```

`diff` returns **0** for identical settings, **1** for differences and **2** for
invalid input. Each change includes the numeric ID, its name if mapped
(`null` otherwise), and both complete value lists. A difference in any column
counts. Model checks cannot tell two physical cameras of the same model apart.

For Python tests importing `camera.pen_camera` from the repository root,
use `setting(load(path), "Picture Mode")` with a `pathlib.Path`. This returns
the whole row without the ID. An unmapped name raises `KeyError`. Call
`diff(before, after)` with the validated results of `load` or `snapshot`.

## Report contract

Supply just the `getmodeinfo` response: one `@S` line, one `@D` line for each
ID, then `@E`. For example, `@D169,2,2,2,2,0` is one E-P3 row. No prompts,
timestamps or extra commands. The reader rejects truncated, repeated or
unexpected rows, even when the end marker survives. It rechecks the same
rules on JSON input (`body` and `settings`, keyed by decimal ID strings).
It does not accept a binary emulator bank dump or EPM2Mod's full JSON export.

| Model | Stock | Inclusive IDs | Rows | Values after ID | Picture Mode | Image Aspect |
|---|---|---|---:|---:|---:|---:|
| E-P1 | E068 1.4 | 0–430, 1000–1026 | 458 | 11 | 174 | 396 |
| E-P2 | E070 1.3 | 0–451, 1000–1027 | 480 | 11 | 175 | 398 |
| E-P3 | E085 1.6 | 0–580, 1000–1034 | 616 | 5 | 169 | 392 |
| E-P5 | E108 1.8 | 0–785, 1000–1034 | 821 | 5 | 111 | 271 |
| E-PL8 | E126 1.1 | 0–851, 1000–1016 | 869 | 5 | 111 | 270 |

These are stock formatter ranges. Only the E-P3 formatter has also run in
the emulator for this comparison. Physical USB access and power-off
persistence remain unverified. A settings comparison cannot establish which
processing the camera applied to a JPEG.

## Evidence and limits

- [E-P1 and E-P2 stock loops](https://github.com/Ilia/pen-ep-mods/issues/212#issuecomment-8203267894):
  values 1 and 2 are current and user values. Value 3 comes from the simple
  getter. Keep 4–11 uninterpreted. ID 175 is Auto ISO High Limit on E-P1 and
  Picture Mode on E-P2. See also [E-P1 Fn and aspect](issue-66-aspect-fn.md)
  and [the E-P2 port](issue-127-e-p2-address-table.md).
- [E-P3 emulator output](https://github.com/Ilia/pen-ep-mods/issues/212#issuecomment-8203299872)
  and [E-PL8 stock loops](https://github.com/Ilia/pen-ep-mods/issues/212#issuecomment-8203273402):
  current, user, two bank reads and a zero-initialised field for the lower
  range. The upper range has zero placeholders. User values do not prove a
  completed flash save. E-PL8 ART variants, effects and hue have separate
  [control IDs](issue-209-epl8.md).
- [E-P5 settings and native peaking](https://github.com/Ilia/pen-ep-mods/issues/212#issuecomment-8203238841):
  the E108 stock app formatter compares the incremented indices against 785
  and 1034 at `0x7E34CEC8` and `0x7E34CF0A`, with inclusive branches. The
  second formatter agrees at `0x7E3DB8D2` and `0x7E3DB914`. Keep column
  meanings provisional. Peaking Settings is 570 here and 566 on E-PL8.
- Upstream references: [Camera API](https://cfu288.github.io/EPM2Mod/docs/reference/camera-api)
  and [Camera shell](https://cfu288.github.io/EPM2Mod/docs/dev/camera-shell).
  Their 736-row profile belongs to E-PM2.

## Reproduce the host checks

From `camera/`:

```sh
uv run --no-project --python 3.12 --with pytest --with coverage coverage run --branch --source=pen_camera -m pytest -q test_pen_camera.py
nice -n 15 uv run --no-project --python 3.12 --with pytest --with mutmut mutmut run --max-children 2
```

The tests generate synthetic reports with stock row counts. For an emulator
check, compare two captures of the same idle state first. Then change one
menu selection, compare again and inspect every changed row, including
unknown IDs. Check the final file separately for image-processing changes.
