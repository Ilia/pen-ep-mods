# E-P3 2.7: saved-photo vignettes for six film slots

[Custom vignettes](https://github.com/Ilia/pen-ep-mods/issues/203) use the
stock E085 Pin Hole processing stage, including its separate preview call.
The [film research](issue-142-e-p3-film-looks-art.md#26-the-still-vignette-2026-12-24-all-v-unless-marked-read-from-the-bytes)
identifies the capture, RAW edit, bracketing and buffer-planning sites.

The original research location overlapped the new aspect icons. The
relinked stubs and data occupy `[0x6EA7F600, 0x6EA7FA40)`, after the
PRO-MIST getter. The segment-1 reset copy ends at `0x6EA80000`.
`0x6EA7F728` holds six pointers, indexed by stored Picture Mode minus
100. Only 100–105 may use this array. Storage for the six 128-byte
tables starts at `0x6EA7F740`. The loader must finish writing a table
before publishing its pointer, before the first shot of the session.

- ART 1–5 start with no custom vignette. When a pointer is present, the
  shot and RAW edit paths enable the stock effect master and pin-hole
  flag. With master off they clear the four inactive effect flags.
  ART bracketing reads the user's settings for each exposure.
- ART 6 always runs the stock pin-hole stage. Its private table at
  `0x6EA7F9C0` starts with the E-P1 CINE 800 curve. An all-1024 table
  gives a flat field.
- The two still calls at `0x6E8DED23` and `0x6E8DEE43` choose the table
  from the shot record. Other modes and unset slots use `0x6E93BBA4`.
  Live view keeps that original table.

## Emulator evidence

Run `python3 -I "research_notes/E-P3 art vignette/vignette_ops.py"` to
inspect the linked addresses. The ten Python tests run the hooks on
synthetic shot records and inspect both map calls. The separate E085
guest replay runs the native map builder at `0x6E744090` using supplied
scratch memory. It checks all 12,288 entries in both 128×96 maps.
The top-left sample was 49 with the stock table and 697 with CINE 800.
The maximum was 1,031 in both. The builder adds seven to the interpolated
gain. Constant tables of 256 and 1,024 produced uniform maps of 263 and
1,031 in all six slots. Those tests supply tables directly in RAM.
The bracketing replay starts at `0x6E8E2D44` with a real register-save
frame, supplies two settings reads and checks all six effect bytes, the
return address, stack and saved registers for modes 99–110 with each
master state. The stock and CINE 800 references come from the unmodified
entry `0x6E74421A` with the two tables in turn at the stock address.

The packed 1.V image passed all six named replays: both Fn assignments,
seven named and two fallback photos, both Drive selections in all ten
ART slots, nine MakerNote sizes, nine aspect captures and menu wraps,
and committed IS. The staging log recorded zero skips, 10/10 boot and
updater checks and 77/77 live checks. The Drive replay selected the
mode and checked preview cadence. It did not fire a burst.

The additional sequential replay at `0a2e7f5` passed separately on the
same packed 1.V image. ART 1–6 saved 7, 4, 7, 6, 4 and 4 files, with
1, 2, 1, 2, 2 and 2 pause/resume pairs respectively. Both sets of
counts matched stock. All 32 files matched the expected dimensions and
descriptions. Earlier files remained byte-identical. The emulator does
not encode the JPEG scan. Run the additional check with:

```sh
E085_EXIF_IMAGE=build/e-p3-v27-vignette/OLY_E_085_1600_0000_0000.BIN build/node/bin/node --test --test-reporter=tap --test-name-pattern='^E085: sequential capture saves each exposure in the six film slots$' emulator/e085/session.test.mjs
```

The builder regenerated the spec byte for byte. Ten host tests passed
with 98% coverage and maximum CRAP 9. A stale output file initially
masked an inverted CLI argument check. With the no-argument path and
fresh output checked, the tests killed all 52 targeted mutations:
14 builder, 14 operations and 24 assembly.

## Builds: reproduce and rebuild

| Build | Spec | Firmware SHA-256 | State |
|---|---|---|---|
| BODY 1.V | `builds/e-p3-v27-vignette.json` | `56f4469a0234eeba4a80836ffc49fd7c3278687787569c40f8e4a16ae9c3e2af` | on camera, not pinned; startup and aspect behaviour passed, Live Control font mismatch, looks and files pending |
| BODY 1.V lettering revision | `builds/e-p3-v27-vignette-font.json` | `7673c1b96e14b9e9e4fb39cf9d1bd28a66470aa6a6efa0ae4dc777cc875090f0` | on camera, pinned; [rebuild and eight saved pairs](issue-145-e-p3-aspect-ratios.md#body-1v-lettering-revision) |

From the repository root, with om-emu and `build/node/bin/node`:

```sh
python3 -I tools/fetch.py e-p3
python3 -I tools/make.py builds/e-p3-v27-vignette.json
```

To regenerate the spec, install the MN10300 binutils in `build/toolchain`.
The builder uses stock E085 1.6, `e-p3-v27-colour.json` and
`e-p1-no-ibis-peaking-films-v21.json` from `builds/`. It verifies both spec
digests, stock bytes at all six sites, the linked image, the occupied
ranges and the repacked firmware. The 507 operations retain the 1.C
edits except for the BODY marker. The 47-byte scale calculation is copied
locally from stock MAIN. Spec SHA-256:
`a6db143ee878530f51d3535f9f4977a855751930ae4d7d63ad8cc069566463df`.

```sh
python3 -I "research_notes/E-P3 art vignette/build_vignette.py" build/rebuild-vignette.json
cmp build/rebuild-vignette.json builds/e-p3-v27-vignette.json
```

## Camera evidence

On 29 December the owner reported stable operation. All six built-ins
saved readable RAW+JPEG pairs. The two LEICA M JPEGs and TRI-X 400 were
monochrome. TRI-X 400 showed stronger contrast and visible grain. CINE
800 saved a 4032×2016 colour JPEG. These were ordinary scenes, so they
cannot isolate the vignette from the lighting or lens shading.

The [first grouped trial](../releases/e-p3-v2.7-test.md) uses 1.V
with built-ins only. The uncached card read matched the hash above.
The seven IS edits match 1.I. The MOV wait, DISPLAY store, task 82
termination, through-start and both reader locations match stock.
The camera can therefore test the built-in CINE 800 vignette before
adding either live overlays or the custom SD reader.

After reset-copy verification and SD loader integration, compare flat
fields with vignette off and strong in each slot. Check ART 2 glow and
ART 5 grain, alternating slots, sequential shooting, save completion,
review, playback and RAW edit. Also check the original Add Pin-Hole
Effect with no card override. A map comparison cannot show whether the
processor applied it to a photograph.
