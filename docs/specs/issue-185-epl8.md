# E-PL8 2.7 · MIN SHUTTER beside Auto ISO (#185)

[Acceptance](https://github.com/Ilia/pen-ep-mods/issues/185) · E126 1.1 · research only. **Test stock without flash first.** The exposure diagnostics distinguish the flash limit from the calculated threshold. They do not establish that one controls the other. Only expose the same stored value in Custom E if the camera demonstrates that relationship.

## Reproduce

```sh
python3 -I tools/fetch.py e-pl8
python3 -I tools/oe.py unpack firmware/OLY_E_126_1100_0000_0000.BIN
d=build/OLY_E_126_1100_0000_0000
shasum -a 256 "$d"/b[01].bin
node emulator/check_pen.mjs 126 < "$d/b0.bin"
build/toolchain/bin/mn10300-elf-objdump -D -b binary -m am33-2 --start-address=0x53eaac --stop-address=0x53eb81 "$d/b0.bin"
```

Decoded b0 SHA-256 `14c68eba790445f4b33692a80eafd10b1265eb6633c1e180b6089c8c225fedbd`, b1 `a15bd6e4284dc90f8157c42237792f9eb533322f45fe8428c20bf18977044566`. Hex addresses are file offsets. Add `0x7d971020` to b0 offsets for guest PCs. The runner's E126 peaking smoke check passed; exposure probes below ran separately.

## What the settings mean

[Manual pp. 92, 106, 140–141](https://download.omsystem.com/pages/inst/epl8/manual_epl8_ENU.pdf#page=92): E → ISO-Auto Set controls High Limit and Default (1600/200); ISO-Auto selects P/A/S or All. F → flash X-Sync and Slow Limit default to 1/250 and 1/60. The automatic-flash table gives P/A a slow limit and S/M no lower limit; separately sold external flash has a 1/200 caveat. This does not document ambient Auto ISO. English b1 UTF-16LE: `0x541860` Slow Limit and `0x541884` X-Sync. both follow `@A016@ `; `0x541a44` ISO-Auto and `0x541a56` ISO-Auto Set. Preserve the flash label and glyph.

**Verified b0 data; setting names inferred from ranges, defaults and grouping.** Read little-endian id at +0, pointer at +4, byte count +12, width +14. Subtract MAIN base from pointers. Compare u32 entries at `0x327bcc + 4×id` (load `0x279d0e`).

| Candidate | ID | Record → list | Observed values and indexed default |
|---|---:|---|---|
| High Limit / Default | 112 / 172 | `0x33b740`, `0x33b754` → `0x339c36` | 23 words `0x600..0xd00`; defaults `0x900`, `0x600` |
| X-Sync | 114 | `0x33b77c` → `0x339c64` | 7 words 2048,1962,1877,1792,1706,1621,1536; default 2048 |
| Slow Limit | 174 | `0x33bcf4` → `0x339e34` | 40 signed words 2048 down through 1536, 1280 and 0 to −1280; default 1536 |

The pairs 114/174 and 112/172 occur at `0xca1572` and `0xca1586`. A three-word group 114,174,113 at `0xa9b788` is read by `0x6e115e..79`, calling `0x6df90c` until zero or three entries. This is a lead for F, not proof of a menu renderer. The lists resemble Q8 exposure units (256 per stop); **visible choices may be filtered**. E126 record `0x33c140` for 273 instead points to a signed −256…256 list. Do not transplant E-P1's ID 273, 1/180 ceiling or extended-speed code.

**Verified still diagnostics:** `exp_cal_still[mode]` at `0x5fe04a`, reference `0x53ea3f`. Byte reads +7/+8/+9 label `strobe`, `stb_slow`, `stb_fp` respectively. `stb_slow` is not the signed shutter value. The following guest probes pair loads with their actual diagnostic labels:

| Start PC offset | A2 displacement | Label pointer offset |
|---|---:|---|
| `0x53eb1d` | 16 | `0x5fe10c` stb_sync |
| `0x53eb4e` | 20 | `0x5fff69` iso_limiter |
| `0x53eb5f` | 22 | `0x5fe129` iso_standard |
| `0x53eb70` | 24 | `0x5fe146` shutter_stb_limit |
| `0x53ee71` | 50 | `0x5fdfad` tv_th (separate diagnostic context) |

**Executed:** with [check_pen.mjs](../../emulator/check_pen.mjs) E126 memory setup, for each row `enter(base + offset, 36)`, set A2 to `ctx`, store `0xff80` as a halfword at `ctx + displacement`, run until `base + 0x6771`. All five produced signed D0 = −128 and A0 = base + listed label. This tests field widths and identities, not exposure calculation. Do not assume the last A2 is the mode object.

## Gate 1: stock camera measurement

1. Record lens, firmware, menu photos, offered speeds, current settings and reset defaults. Remove flash, select flash off, fixed wide focal length (e.g. 14 mm), tripod, constant non-flickering light, single still, A f/4, zero compensation, Auto ISO Default 200 and High Limit 6400 if offered. Hold X-Sync at 1/250. Pick two available F limits such as 1/60 and 1/125. Alternate low/high/low with three frames per setting at each light level from bright to dim. Repeat in P and at a long focal length.
2. Save originals and run `exiftool -FileName -ExposureTime -ISO -FNumber -FocalLength -Flash -ExposureCompensation *.JPG`. Compare matched shots **inside** the ISO range: at fixed aperture a one-stop faster plateau should roughly double ISO. Track aperture too in P. Find where the shutter slows after ISO reaches its ceiling. Repeat with X-Sync lowered, manual ISO, S and M (both ISO-Auto policies). Distinguish focal-length floor, sync cap and ISO saturation from no effect.
3. If neither plateau moves reproducibly in unsaturated wide-angle P/A, or only flash changes, **stop the alias**. Record negative results and investigate a separate ambient policy before adding a label. A ceiling-limited or always-bright series is inconclusive. [E-P1 exposure study §8 and owner result](issue-76-min-shutter-auto-iso.md) reports a positive stock test on that body only; [menu contract M4](issue-89-menu-contract.md) covers placement and scrolling.

## Development and regression gates

1. Trace each F and E change separately through the setting getter, persistence and mode-fill writes at +16/+20/+22/+24. Locate the writer of `tv_th` and consumers in P/A. Determine actual flash-present, enabled, firing and slow-sync states independently. Test the E-P1 hypothesis of a focal floor capped by sync against stock guest output; reject it on divergence.
2. After Gate 1, add a row beside ISO-Auto Set using the proven native value, validator and save path. Prefer a second view retaining F with help explaining shared flash behaviour. Prove duplicate binding works; otherwise stop for a placement decision. Allocate a separate label, check localisation, group counts, cursor states, scrolling and disabled rows. No new default, broadened range or exposure override.
3. Replay stock and candidate guest mode fill and exposure calculation over every reachable speed, short/long lenses, bright/plateau/ceiling light levels, Auto/fixed ISO, PASM, flash off/on/slow sync. Compare threshold, output Tv/Av/ISO, memory writes and registers exactly at identical settings. Exercise both menus, cancel, endpoints, reset and restart; require one underlying commit and no X-Sync or ISO-setting drift.
4. Repeat Gate 1 after upgrade with a non-default stored value. Verify both rows agree after writes either way, restart and reset. Compare actual fired flash in P/A and S/M, ordinary and slow sync, supplied and external units where available, with stock at the same settings. Inspect EXIF, exposure, clipping and dark bands. Fail on altered sync, divergent rows, lost preference, missing menu tail, changed manual exposure or inconsistent ambient results. Mark unavailable flash coverage pending.

## Builds: reproduce and rebuild

No build, pin or E126 camera result. Attach stock series, builder invocation, spec, hash, differential results and camera evidence before review.
