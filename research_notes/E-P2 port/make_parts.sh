#!/bin/sh
# E-P2 2.7 classic half (#128 #131 #132 #133 #134 #135): regenerate the part build specs and the merged classic spec, byte for byte.
#   sh "research_notes/E-P2 port/make_parts.sh" [OUTDIR] [PART...]      parts: is film exif aspect fn fdmf classic (default all)
# OUTDIR defaults to builds/. Needs the links of #127 s0 (firmware/*.BIN, build/toolchain, build/OLY_E_0{68,70}_*, build/xmap-e068-e070.i32).
# Medium jobs: run it through .pen-heavy-tools/calm.sh. Then `python3 -I tools/make.py builds/<spec>.json` (the E070 gate) through heavy.sh.
set -eu
cd "$(dirname "$0")/../.."
OUT=${1:-builds}; [ $# -gt 0 ] && shift
PARTS=${*:-is film exif aspect fn fdmf classic}
P="research_notes/E-P2 port/port_ep2.py"
D="Part of the E-P2 2.7 candidate"
port() { name=$1; areas=$2; desc=$3; python3 -I "$P" --areas "$areas" --name "e-p2-v27-$name" --no-pin --out "$OUT/e-p2-v27-$name.json" --desc "$desc" | tail -2; }
for part in $PARTS; do case $part in
is)     port is area_base,area_is "#128: E-P2 2.7 part: the stabiliser follows the IS setting (IS OFF = not started, no blink), BODY 2.6 test marker. $D (docs/specs/issue-128-e-p2-stabiliser-is.md)." ;;
film)   port film area_base,area_film,area_filmhook "#131: E-P2 2.7 part: six film looks in ART 1-6 and Picture Mode 8-13, bursts blocked with a look, looks from LOOKS/ARTn.LUT, the look's vignette in all six slots; film-only live-view trigger (area_filmhook). $D (docs/specs/issue-131-e-p2-film-looks.md)." ;;
exif)   port exif area_base,area_film,area_filmhook,area_exif "#132: E-P2 2.7 part: the film look name in EXIF ImageDescription, over the #131 film build. $D (docs/specs/issue-132-e-p2-film-name-exif.md)." ;;
aspect) port aspect area_base,area_aspect "#134: E-P2 2.7 part: IMAGE ASPECT 5:4, 2:1, 21:9 and XPN as on E-P1 2.7 (live-view frame, crop, playback, strip, icons). $D (docs/specs/issue-134-e-p2-aspect.md)." ;;
fn)     port fn area_base,area_film,area_filmhook,area_fn "#133: E-P2 2.7 part: Fn FUNCTION > PICTURE MODE opens a one-row PICTURE MODE Live Control (stock modes and the six film looks), Fn FUNCTION > IMAGE ASPECT steps the aspect (#66 / #134); film looks 8-13 also in the stock Live Control PICTURE MODE row; over the #131 film part. $D (docs/specs/issue-133-e-p2-fn-film-looks.md)." ;;
fdmf)   python3 -I "research_notes/E-P2 face detect MF/build_fdmf2_e070.py" "$PWD/build/fdmf-scratch" --write "$OUT/e-p2-v27-fdmf.json" ;;
classic)
  base=$(mktemp -t e-p2-base); trap 'rm -f "$base"' EXIT
  printf '%s' '{"name":"e-p2-stock-base","stock":"OLY_E_070_1302_0000_0000.BIN","stock_sha256":"c2b0adb18a84a8e45d1c8b646d1b59b0a59479bd6202477a89ab7effc6c51df7","ops":[]}' > "$base"
  python3 -I tools/merge_specs.py --base "$base" --name e-p2-v27-classic --description "#128 #131 #132 #133 #134 #135: E-P2 2.7 candidate, classic half (no SDK C code): stabiliser follows IS, six film looks in ART 1-6 and Picture Mode with bursts blocked, looks and their vignette from the card, film name in EXIF, Fn opens PICTURE MODE / steps IMAGE ASPECT, aspects 5:4 / 2:1 / 21:9 / XPN, face detection off and greyed in MF. Still carries the film-only live-view trigger (area_filmhook) and the BODY 2.6 test marker of area_base: the final combine replaces both with the SDK's live-view hook (which must call SD_BODY 0x6F1B300C) and start-up stub. Merged by tools/merge_specs.py over stock. Not camera-tested, not pinned." \
    "$OUT/e-p2-v27-classic.json" "$OUT/e-p2-v27-is.json" "$OUT/e-p2-v27-film.json" "$OUT/e-p2-v27-exif.json" "$OUT/e-p2-v27-aspect.json" "$OUT/e-p2-v27-fn.json" "$OUT/e-p2-v27-fdmf.json" | tail -1 ;;
*) echo "unknown part $part" >&2; exit 2 ;;
esac; done
