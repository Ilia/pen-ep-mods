# E-P2 port of E-P1 2.7 (#127, for #128 #131-#136): state 2026-12-24

Branch board/127 (from board/49). Started as the parked 2.6 port of board/e-p2-v26 (76dbfde); retargeted to E-P1 2.7
(`builds/e-p1-v27-overlays14.json`). Read-only on both stock files. Specs: `docs/specs/issue-127-e-p2-address-table.md` (section 0 is the
current table) and `issue-128/131/132/133/134-*.md`.

## Files

| File | What |
|---|---|
| `port_ep2.py` | core: op numbering (xpn21 ints resolve to identical 2.7 ops; `("v27", j)`), id maps (settings by prm tag, texts by string, elements by alignment, images by decoded pixels), address registry, placement, `reloc` (relocation with call-form checks), `twin` / `find2` / `located`, data translation, whole-build checks, CLI `--areas --check --out --name` |
| `area_base.py`, `area_is.py`, `area_exif.py` | version marker; stabiliser follows IS (#128); film name in EXIF (#132) |
| `area_film.py`, `area_filmhook.py` | film looks, Picture Mode 8-13, bursts, SD loader (#131); the film-only live-view trigger |
| `area_vig.py`, `src/vig_ep2.S`, `src/vig_ep2.ld` | the looks' vignette in all six art slots; **called by `area_film`, never named in `--areas`** (refused as ported twice) |
| `area_aspect.py` | aspect ratios (#134), 246 E-P1 ops by rule |
| `area_fn.py` | **to write** (#133, recipe in its spec) |
| `sdk_map.py`, `menu_map.py` | shared C layer and #89 / #50 rows mapping (#127 s0.2, s0.3) |
| `fn_facts.py` | the 11 E-P2 facts of the Fn design, asserted |
| `refs.py` | research aid: the stock addresses an op refers to |
| `test_port_ep2.py`, `crap.py` | tests (56) and CRAP |

## Run

```sh
python3 -I port_ep2.py --areas area_base,area_is,area_film,area_exif,area_aspect --check     # 357 ops, sha256 34b7bb4f...
/Users/ilia/Source/firmware/camera/code/.pen-heavy-tools/heavy.sh uv run --no-project --python cpython-3.12-macos-aarch64-none \
  --with pytest --with coverage python -m coverage run --branch --source=. -m pytest -q test_port_ep2.py
```
Needs the links of #127 s0 (`firmware/*.BIN`, `build/toolchain`, `build/OLY_E_0{68,70}_*`, `build/xmap-e068-e070.i32`) and
`build/ep2-port/anchors.pkl` is a cache (rebuilt when missing).

## Not ported (with reasons in the area files)

Op 101 (no E-P2 code), face-frame area rows (no E-P2 table), three
help-picture blanks (already blank), five image records / entries (merged into the block-0 icon design). Live-view features (peaking,
zebra, face detect, overlays, SDK image, #89 / #50 rows) belong to the live-view agent (board/129).
