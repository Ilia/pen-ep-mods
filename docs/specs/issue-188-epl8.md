# E-PL8 2.7 · Active film name in live view (#188)

### Takeaway

Resolve the **applied** look once for both display and capture. Use owned names independent of the loaded language. E126 has separate ART and picture-mode diagnostics, but their values are not yet a verified slot map. [Acceptance](https://github.com/Ilia/pen-ep-mods/issues/188) · [E-P1 reference](issue-17-film-name-screen.md). Development trials below; no camera result.

### Cited findings

Reproduce using [fetch](../../tools/fetch.py), [unpack](../../tools/oe.py) and [MAIN profile](../../emulator/check_pen.mjs):

```sh
python3 -I tools/fetch.py e-pl8
python3 -I tools/oe.py unpack firmware/OLY_E_126_1100_0000_0000.BIN
cd build/OLY_E_126_1100_0000_0000
shasum -a 256 b0.bin b1.bin
../toolchain/bin/mn10300-elf-objdump -D -b binary -m am33-2 --adjust-vma=0x7d971020 --start-address=0x7e986028 --stop-address=0x7e986048 b0.bin
xxd -s 0x5410d0 -l 128 b1.bin
```

[b0](../../build/OLY_E_126_1100_0000_0000/b0.bin) SHA256 `14c68eba790445f4b33692a80eafd10b1265eb6633c1e180b6089c8c225fedbd`. High confidence: file offsets are PCs minus `0x7d971020`. Repeat disassembly for these pairs:

* `0x7e986028` reads **u8 a3+83** followed by label pointer at file `0x101500d` → `0x1023a06` `#artfilter_mode`; `0x7e986038` reads **u16 a3+84**, pointer `0x101501d` → `0x1023a19` `#picture_mode`. Both call `0x7ded409f`. These adjacent fields are the best first trace, not established settings IDs.
* `0x7e98728b` reads u8 a3+182 (`0x1016271` → `0x1024c86` `#ArtFilterMode`); `0x7dd9f547` also reads +182 before `ArtFilterMode` (`0x42e530` → `0x5a380f`). Separately `0x7e9876d7` reads u8 a2+277 (`0x10166bd` → `0x1025054` `#ArtFilter`). Different bases and possibly different lifetimes. Do not overlay one structure on another. `0xa76b34` onwards includes `PICTURE_MODE_RAW/LSF` etc.; searching “pictureMode” also finds file quality.
* [b1](../../build/OLY_E_126_1100_0000_0000/b1.bin) SHA256 `a15bd6e4284dc90f8157c42237792f9eb533322f45fe8428c20bf18977044566`. UTF-16LE at `0x541106` is `Pop Art`, then `Soft Focus`, `Pin Hole`; `0x541e4e` is `Picture Mode`, then `Picture Mode Settings`. `Pop Art` also occurs at `0x4fbf52` and `0x51dd60`. `OlympusLanguage` records at `0x47aa82/0x47aad0` have `jpntft/enutft` at +32. Text presence proves neither active language nor slot order.
* [E-P1 screen spec](issue-17-film-name-screen.md) uses a modified getter for `0xc011`, picture mode `0x9481` and a non-sequential six-slot map. [Language fault](https://github.com/Ilia/pen-ep-mods/issues/178) reports 10/12 Japanese and 12/12 Simplified Chinese screen faults in emulation with fixed English pointers. That evidence is E-P1 only.

### Inferences · development and tests

1. Trace backwards from each diagnostic to the object producer, then forwards to live colour application and the still capture snapshot. Compare stock ART variants, ordinary Natural, each built-in and card slot in ART and P/A/S/M. Record `{dial, actual mode, picture mode, variant, applied recipe ID, generation}` before preview, after confirm and after cancel. Require unique correspondence with the actual recipe, not a highlighted menu row or last ART selection. Reject unsupported modes even if stale slot bytes match.
2. Have the look loader publish a bounded, immutable `{valid, slot, generation, length, bytes}` after complete validation and application. Use private built-in strings; copy card names before closing the card. Resolve a failed card load to the built-in name **only if that recipe actually took over**. Otherwise invalidate. No filesystem or language service in the render loop. Share with [EXIF](https://github.com/Ilia/pen-ep-mods/issues/199), which snapshots independently of display enablement.
3. Use [overlay switches and clean INFO](https://github.com/Ilia/pen-ep-mods/issues/189) for ownership and suppression. Measure glyph advances against the remaining row after battery/meter reservation. Clip at a complete glyph with a visible truncation mark, never wrap into AF or warnings. Treat `@A004@`, `%` and `&` as literal data, not menu tokens or format strings. Clear the entire previous owned rectangle on shortening, invalidation or transition. Refuse unsupported encoding or unavailable glyphs safely.
4. Emulator gate: use [check_pen](../../emulator/check_pen.mjs) bounded fixtures; break before `0x7ded409f`, vary +83 and +84 independently including a high byte, confirm value and label registers. Then replay captured producer inputs through the actual resolver and renderer, with guarded source and destination buffers. Test every slot × dial, stock neighbour codes, missing card, interrupted publication, concurrent replacement, 0/1/15/16/31/32 and maximum loader lengths ±1, unterminated and invalid multibyte text. Poison language RAM and change packs mid-frame. Assert no pack reads, exact expected glyphs or blank, unchanged guards and zero stale pixels. Deliberately swap two IDs and ensure a mismatch fails. Stock E126 `check_pen` only covers peaking.
5. Camera: photograph menu and corresponding LCD for each slot, dial and card override. Test long→short, rapid changes, cancel, card replacement after power-off, stock ART and stock PASM, iAUTO, scene, movie, clean INFO, half-press, face detection, magnify, menu, playback, HDMI and restart. Repeat English → Japanese → Simplified and Traditional Chinese → English with switch on and off. Expect the applied name or documented safe blank, no crash or stale name, no occluded alerts or burned-in text. Compare JPEG+ORF metadata to the shutter-time name, not the next frame. Save hashes, photos and failing inputs.

### Gaps

No verified E126 getter, code-to-slot table, live object lifetime, text renderer or safe rectangle yet. Block drawing until the applied recipe and overlay ownership are independently demonstrated; a diagnostic print routine is not a frame hook.

## Builds: reproduce and rebuild

### LCD development stages

| Spec | SHA-256 | State |
|---|---|---|
| `builds/e-pl8-v27-hud-1.json` | `bb8a5b8ddd5e6918767389d3c2df3432f85d0f3b8e2f50246d4cfd0db5b1cd88` | Built, emulator only |
| `builds/e-pl8-v27-integration-4.json` | `f5670e14bdf8887e9a399a4a9bbfb75802f5cd6b40ff6f647a079f6ed562ad8f` | Built, emulator only |
| `builds/e-pl8-v27-adc-1.json` | `dd22f677dc83742a7636d608fe6dbf6740abb8ef87e177cfbbbb68b5a9e22575` | Built, emulator only |
| `builds/e-pl8-v27-integration-5.json` | `abfc27db2ef03d1c1e0df82346a3668849cb98c92710a14aa8c98f5b4a8cb685` | Failed camera startup — do not flash |
| `builds/e-pl8-v27-integration-6.json` | `2ddeab8e7e9d416861bec99090de365b0797588e0fc92e248f0216547a36ce8b` | Boot loop on camera, stock restored — do not flash |

[Stage 6 build and test commands](issue-207-epl8.md#stage-6-no-battery-hooks).

Run at the repo root with the pinned EXIF stage, crops and Fn specs, jq,
Node, om-emu and `build/toolchain/bin/mn10300-elf-{gcc,as,ld,objcopy}`.
The generators check stock and base digests, padding and displaced instructions.
Make verifies original ranges, overlap, the pin and guest replay. Skip the
HUD/ADC generators and jq to build directly from the committed specs.

```sh
python3 -I tools/fetch.py e-pl8
python3 -I tools/epl8_hud.py
python3 -I tools/make.py builds/e-pl8-v27-hud-1.json
jq -s '.[0] + {name:"e-pl8-v27-integration-4",description:"#207: partial integration with shooting HUD name for #188 and #189",ops:map(.ops) | add,sha256:"f5670e14bdf8887e9a399a4a9bbfb75802f5cd6b40ff6f647a079f6ed562ad8f"}' builds/e-pl8-v27-{crops,fn,hud-1}.json > builds/e-pl8-v27-integration-4.json
python3 -I tools/make.py builds/e-pl8-v27-integration-4.json
python3 -I tools/epl8_adc.py
python3 -I tools/make.py builds/e-pl8-v27-adc-1.json
jq -s '.[0] + {name:"e-pl8-v27-integration-5",description:"#207: partial integration with channel 4 calibration and HUD.CFG for #186 and #189",ops:map(.ops) | add,sha256:"abfc27db2ef03d1c1e0df82346a3668849cb98c92710a14aa8c98f5b4a8cb685"}' builds/e-pl8-v27-{crops,fn,adc-1}.json > builds/e-pl8-v27-integration-5.json
python3 -I tools/make.py builds/e-pl8-v27-integration-5.json
node --test --test-name-pattern='integration-[45]' emulator/epl8/sd.test.mjs
```

[Display tests and limitations](../releases/e-pl8-v27-hud-test.md): the
M shooting screen showed the film name, cleared on picture-only INFO and
restored the name. The calibration trial showed raw ADC 0512 in the lab.
All four card switch combinations produced distinct frames. No calibrated
percentage, in-camera switches, native peaking gate or physical test yet.
