# E-P1 · INFO/key diagnostic probe · camera test

`builds/e-p1-v27-cleanp.json` · BODY 2.6

SHA-256 `163a0cee9bc4bf8fab9903f1d31dd59bf25c1d6da74e2a252e7295c88f080cd4`

This is a diagnostic probe, **not the final CLEAN VIEW feature**. It logs
keys and displays camera state. It does not toggle CLEAN, write a stored
setting, or include the crop/Fn trial. Use a separate 4:3, Natural, IS-off,
stock-Fn configuration, a full battery and stock recovery. Follow the
[E-P1 installation procedure](../../README.md).

## Displayed rows

Ten white rows start at x=8, y=40. Each is a letter and four hex digits:

| Row | Value |
|---|---|
| K | low 16 bits of the last key event |
| P | u16 `0x602435F2` |
| T | u16 `0x60240464` |
| D | u16 `0x60243E4C` |
| E | u16 `0x60243E48` |
| F | u16 `0x60243E4A` |
| S | info 154 |
| M | info 40 |
| I | info 4 |
| J | info 11 |

K identifies the key code, not the press/release half of the event. Rows
redraw when a value changes. MF with peaking enabled yields to peaking as
in stage 0; that is expected, not a freeze.

## Checks

1. **Start-up:** FIRMWARE shows BODY 2.6. P mode, AF, face detection off:
   all ten rows are readable, steady and do not obscure the image.
2. **Keys:** press INFO, Fn, OK, each arrow, playback, MENU, delete and
   the shutter half/full. Record K for each. Repeat INFO with short and
   long presses. Every button must retain its normal action.
3. **INFO table:** press INFO through the complete cycle three times.
   For every style, record all ten values and what the stock OSD shows:
   shooting information, histogram, grid, level and battery icon. Mark
   any image-only style. We need at least one repeatable row that
   distinguishes every pair of styles.
4. **Modes:** repeat the table in A/S/M, ART, iAUTO, MF and AF as
   applicable. Note differences. With MF + peaking, peaking owns the
   plane; return to AF to see the rows again.
5. **INFO SETTING:** change the native INFO/LV-INFO choices and repeat.
   I and J should reflect the configuration; the style identifiers
   should remain repeatable.
6. **Contexts:** try MENU, playback, Live Control, half-press, magnify,
   movie, a JPEG+RAW shot and return to live view. No stale probe pixels,
   hang, overlay in a saved image or changed setting.
7. **Recovery:** hold OK at power-on with the card and confirm the
   updater runs. Restore the previous firmware afterward.

Send the button codes and the INFO table, with photos of any ambiguous
style. The final trigger cannot be designed until those observations
show whether a native word identifies the image-only style.
