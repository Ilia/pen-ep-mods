# E-PL8 display trials: stages 4 and 5

**Do not flash stages 4 or 5.** Stage 5 failed to start on camera. Stage 4
shares its unverified code location. For [stage 6](../specs/issue-207-epl8.md)
use only the film-name checks below. The local test copies are under
`build/epl8-stages/<build name>/<first 12 SHA-256 digits>/card/DCOLYMP/`.

## Stage 4: film name

The full shooting HUD reads setting 111 at MAIN +`9c7c7e`. In M the
guest supplies 8 through 13 for the first six ART positions. A single
request is consumed at +`2c4ac1` before publishing the OSD at `9c00004c`.
The trial recognises only `bd63da00` and `bd6c0e00`, stride 896. It checks
two white pixels of the ART glyph, then requires the entire destination to
be transparent. It draws up to 15 characters at (168,14), 12×16 per
character. Lowercase is folded to uppercase. Unsupported glyphs suppress
the label. The private UTF-16 bank comes from SD stage 2, not language RAM.

Select LEICA M with `OK UP`, seven RIGHT presses and OK. INFO four times
should hide the name on histogram, image-only and level pages, then show
it again. Enter and exit MENU. Check the name and all adjacent stock icons.
Repeat for the other five slots, a stock neighbour, long and short SD names,
other languages and every dial mode. Verify the displayed variant against
the actual saved photo. The HUD reader alone cannot establish applied
processing. Check for stale marks, especially on half-press, warning,
playback, Live Control, recording, sleep and HDMI transitions. Check timing
on both buffers. No explicit erase is attempted on a buffer owned by stock.

## Stage 5: calibration

The two additional taps at MAIN +`56508` and +`56a0d` copy channel 4
after the original conversion. They replay the displaced instructions.
The lab returned 512 at startup, then at roughly one-second intervals.
`ADC 0512` is a raw reading, **not a percentage**. The trial uses the
most recent reading in 1…1023, without an age check, at (52,14). Stock
power decisions and warnings remain in charge. Record pack, time, raw
values, rest and load, first blink and shutdown over two discharge cycles
before deriving a percentage. See [battery measurements](../specs/issue-186-epl8.md).

For this trial only, put exactly seven ASCII bytes in `LOOKS/HUD.CFG`
on the shooting card before startup. No BOM or newline. First digit:
film name. Second digit: channel 4. `HUD1:00` hides both, `HUD1:10`
shows the name alone, `HUD1:01` the reading alone and `HUD1:11` both.
Missing or malformed input keeps both enabled. Restart to reload.
These are two card switches, not three saved camera menu settings.
Native peaking visibility on clean INFO remains open.

## Emulator

Run `node --test --test-name-pattern='integration-[45]' emulator/epl8/sd.test.mjs`.
Compare exact guest frames and verify empty INFO and return from MENU.
The lab renders stock OSD over a blank video plane. In native mode,
MAIN +`2c40cb` cycles register `9c000038` through `bccc4dc0`, `bce44dc0`,
`bcfc4dc0` and `bd144dc0` approximately every 16.7 ms. The sampled bytes
were zero. This does not establish luma format, pitch or frame lifetime.
