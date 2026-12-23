# E-P1 2.7 alpha (overlays15): camera test (not a release)

Card file: `build/e-p1-v27-overlays15/card/DCOLYMP/E0689999.BIN` · BODY 2.6

SHA-256 `80d7ae7800ba1984040a28ee32ad7ff049825746d746cbe4c7bb3562548204d2`

`overlays14` (camera test pending) plus **#113: the look decides the vignette in ART 2 (PRO-MIST) and ART 5 (TRI-X 400) too**, as it already
does in ART 1, 3, 4 and 6. Nothing else changed (58 bytes, all in the two post-pass ends and their gate). A look without a vignette takes
exactly the stock route, so if your card's ART 2 / ART 5 looks have no vignette these two slots behave as in overlays14. The vignette is in
photos only, never in live view. Bursts stay blocked with film looks.

Test looks (in git, `research_notes/E-P1 art vignette/looks/`; remake with `python3 -I make_looks.py OUT_DIR` there):
- `vig/`: `ART2.LUT` VIG PRO-MIST, `ART5.LUT` VIG TRI-X, `ART6.LUT` VIG CINE: plain curve and the **stock Pin Hole vignette** (strong, corner
  about 5 % of the centre).
- `none/`: `ART2.LUT` FLAT PRO-MIST, `ART5.LUT` FLAT TRI-X: the same plain curve, **no vignette**.

**First** copy your own `LOOKS/ART2.LUT`, `ART5.LUT` and `ART6.LUT` off the card; put them back at the end. Copy one set into `LOOKS/` and
power-cycle to load it (check the name in the Fn picker). Tripod, a flat, evenly lit wall filling the frame, RAW+JPEG, L, 4:3, single frame.

| # | Do this | Pass if |
|---|---|---|
| 1 | MENU > Setup > FIRMWARE | BODY **2.6** |
| 2 | `none/` set. One shot each in ART 2 and ART 5, then one in ART 6 | Photos as in overlays14: ART 2 glow, ART 5 grain and black and white, **no dark corners beyond the lens's own**; rec view and playback normal; save time (shutter to card lamp off) of ART 2 / ART 5 about as before |
| 3 | `vig/` set. One shot in ART 6 (the reference vignette), then ART 2, then ART 5 | **ART 2 and ART 5 show the same strong dark corners as ART 6** in the photo, in rec view and in playback; ART 2 keeps its glow, ART 5 its grain and stays black and white; no freeze |
| 4 | Stopwatch, `vig/` set: three shots each in ART 2, ART 5 and ART 6, shutter to card lamp off | Write the times down (ART 2 and ART 5 are expected to be slower than without the vignette; how much is what this measures). No freeze, no reset |
| 5 | `vig/` set: sequential drive, then hold the shutter in ART 2 and in ART 5; then P with the TRI-X look (Picture Mode) | **One photo per press** (bursts stay blocked) |
| 6 | `vig/` set: RAW+JPEG at L, then M and S, in ART 2 and ART 5 | Every JPEG and ORF opens; dark corners at every size |
| 7 | Order: ART 5, ART 2, ART 6, ART 1, ART 2, ART 5, ART 1, ART 3, ART 4; then 20 shots alternating ART 2 / ART 5 / ART 6 | Each slot its own look; ART 1 in colour; **no stray patterns or blotches** in the glow (ART 2) or the grain (ART 5) after a vignette shot; no freeze |
| 8 | Live view in ART 2 and ART 5 with the `vig/` set | As before: no vignette in live view, same smoothness |
| 9 | Playback: the new photos, zoom in on a corner of an ART 2 and an ART 5 photo; power off and on | Thumbnails and zoom normal; the looks still loaded after the restart |
| 10 | On the computer (card in the Mac) | `photo_check.py`: 0 errors. `vig_measure.py` on the step 2 / 3 JPEGs: ART 2 and ART 5 with `vig/` within 0.05 of ART 6's corner / centre; with `none/` near the lens-only value; ART 5 colour spread 0-2 |
| 11 | Hold OK at power-on with the card in | The updater starts |

Step 10 commands:

```sh
cd tools && uv run --no-project --python cpython-3.12-macos-aarch64-none --with pillow --with rawpy python -I photo_check.py "/Volumes/NO NAME/DCIM"
cd tools && uv run --no-project --python cpython-3.12-macos-aarch64-none --with pillow python -I "../research_notes/E-P1 art vignette/vig_measure.py" "/Volumes/NO NAME/DCIM/100OLYMP/"*.JPG
```

If step 3 or 7 freezes or leaves a truncated file: pull the battery, note the slot and the shot number, put the `none/` set (or no file) in ART 2 /
ART 5 and carry on with the other steps; the slots without a vignette take the stock route.

**Before flashing anything else:** your own looks back in `LOOKS/`, Fn on a stock function, Image Aspect 4:3, Picture Mode Natural, IS off. If it
freezes: pull the battery; recovery as in `e-p1-v2.7-overlays6-test.md`.

## Checked on the computer, not on a camera

11 of 11 host checks on the exact card file (`python3 -I tools/make.py builds/e-p1-v27-overlays15.json`), among them the new #113 replay: the
image's own post-pass code, gates, vignette module, map builder and apply at 4032 x 3024, ten stills in a row. ART 2 / ART 5 with a vignette:
corner / centre 0.047 and 0.501 for tables with corners 47 and 512 (overlays14: 1.000, ignored); the preview is made after the vignette. Without
a vignette: the same memory and preview as overlays14, five instructions more (the gate). A Pin Hole still after ART 2 / ART 5 rebuilds its map
(the key differs), a second one reuses it. Not modelled: the D-cache (step 7), the burst machinery (step 5), the save time (step 4), the hardware
jobs. Details: `docs/specs/issue-113-art-2-5-vignette.md`, "As built".
