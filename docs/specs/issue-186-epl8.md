# E-PL8 2.7 · Live-view battery percentage (#186)

### Takeaway

Use the **existing channel 4 samples**, not the public battery level. First measure them on the target pack. Keep the stock icon until both calibration and an ordinary-icon-only draw gate are proven. [Acceptance](https://github.com/Ilia/pen-ep-mods/issues/186) · [E-P1 reference](issue-42-battery-percentage.md). Development trials below; no camera result.

### Cited findings

High confidence for the instructions below, not for physical units. Reproduce with [fetch](../../tools/fetch.py), [unpack](../../tools/oe.py) and the [E126 address profile](../../emulator/check_pen.mjs):

```sh
python3 -I tools/fetch.py e-pl8
python3 -I tools/oe.py unpack firmware/OLY_E_126_1100_0000_0000.BIN
cd build/OLY_E_126_1100_0000_0000
shasum -a 256 b0.bin b1.bin
../toolchain/bin/mn10300-elf-objdump -D -b binary -m am33-2 --adjust-vma=0x7d971020 --start-address=0x7d9c7500 --stop-address=0x7d9c75b8 b0.bin
```

[MAIN](../../build/OLY_E_126_1100_0000_0000/b0.bin) SHA256 `14c68eba790445f4b33692a80eafd10b1265eb6633c1e180b6089c8c225fedbd`. Repeat disassembly at each PC below; subtract `0x7d971020` for file offsets.

| MAIN PCs | Evidence and consequence |
|---|---|
| `7d9c7521–753e`, `7d9c7a26–7a46` | Both pass 4 to `7d9c819d`. The first saves the result in a3 and only calls `7d9c7acd` if stack byte +12 is 2. The second saves it in d3 and calls that check with d0=u16 sample, d1=0 or 1. **Sampling only the check can miss updates.** |
| `7d9c7acd–7b04` | Tests mode, compares against 240 and calls `7d9c7a0b/11`; paths include 256 and 512. At `7d9c7a52–7a9b` the caller updates source state, sends a notification and can set level 100 for 256. Do not interpret every 100 as a full pack. |
| `7d9c758d–75b7`, `7d9c78b4–7900` | Arithmetic shift by 2 then low byte into quantiser. Threshold bytes +3/+4/+5, type and record byte +1 affect choice of 1/50/75/100; caller can reuse cached level. |
| `7dc1f125–f151` (string pointer at file `2ae109` → `35fad3`, `api_system_Get_BatteryLevel`), `7d9c86f7–8730` | Getter reads u16 `a0a9463a`, API returns low byte. `7e216340` maps 0/1/50/75/100 to 0/1/2/3/4. Adjacent `7dc1f120` just returns 100. `a0a9463c` is separate source state. |
| `7d9c83d4–8425`, `7d9c8700–871f` | Conditional restore via `7d9c6c18` key 4978 (`1372` hex), conditional call to `7d9c6cef` in setter, separate read of 12618 (`314a` hex), zero initialisation elsewhere. A cached value need not be fresh. Never write these keys. |

[b1](../../build/OLY_E_126_1100_0000_0000/b1.bin) SHA256 `a15bd6e4284dc90f8157c42237792f9eb533322f45fe8428c20bf18977044566`: UTF-16LE `@A004@ Warning Level` just before `0x5411a4` (Battery Empty), help at `0x54c3da` mentions the warning threshold. MAIN `0xb2e1b4` warningEmptyBattery, `0xb2f832` displayBatteryEmptySubAppStateMisc and `0xcf3ec6` EVT_GUI_TIM_10S_BATTERY are tracing leads, not the normal icon or proof of a sampling period.

### Inferences · development and tests

1. Trace both return paths, cadence and source classification before selecting a tap. Capture only completed readings in private volatile memory with sequence, age and source; preserve registers, flags, return and timing. No new ADC calls, blocking, storage writes or warning interception. Compare normal and warning icon submissions across startup, timeout and half-press. Require the shared [overlay controls](https://github.com/Ilia/pen-ep-mods/issues/189) to confirm current LCD ownership and successful text placement before skipping just the ordinary icon. Any uncertainty restores stock immediately.
2. Diagnostic first: record pack model, age, temperature, warning setting, elapsed active time, raw samples, stock steps and first blink through a controlled discharge. Mark flash recharge, AF, burst, sleep and restart. Repeat on a separate cycle; fit a monotone lookup against remaining time under repeatable load, validate on held-out data and publish error by band. Do not copy E-P1 thresholds. Reject zero, `ffff`, stale, wrong-source or out-of-domain data. Wait for a stable window, discard brief downward spikes before enforcing a non-increasing session estimate. Reinitialise on restart or pack change. Never let filtering delay a stock warning.
3. Emulator: use [check_pen](../../emulator/check_pen.mjs) `enter/until` with `7d9c78b4`, frame 16, a0 pointing to six bytes `{0,5,0,170,160,150}`, d0 around each threshold. Compare stock and candidate returns, stack and memory; test type 18 separately with mapped cache. Replay both sample paths with service results injected, record event order and writes. Exercise first sample, invalidation, charge dip and recovery, sustained fall, warning during dip, sleep, restart and switch-off. Assert 0–100 or stock, no suppression on failed draw, and identical stock state. Negative control: skip the warning override. The existing E126 runner covers peaking only.
4. Camera: compare stock and candidate with the same pack and warning setting at full, mid and low, cold boot and warm restart. Check flash recycling does not permanently lower the estimate. Verify warning timing, blink and normal shutdown independently of INFO, disabled state and face detection. No percentage in menus, playback, movie, HDMI, saved JPEG or ORF. Switch English → Japanese → both Chinese packs → English; use private digit glyphs, no fixed pack pointers ([language fault](https://github.com/Ilia/pen-ep-mods/issues/178)). Record screen video, readings and hashes. Reject flicker, false full at boot, stale digits, altered power behaviour or obscured alerts.

### Gaps

Physical scale, pack identification, sample freshness, icon ownership and normal-versus-warning branch remain unproven. If the icon cannot be isolated, stop at the diagnostic; an estimate alongside the icon does not meet replacement acceptance.

## Builds: reproduce and rebuild

### LCD development stages

| Spec | SHA-256 | State |
|---|---|---|
| `builds/e-pl8-v27-adc-1.json` | `dd22f677dc83742a7636d608fe6dbf6740abb8ef87e177cfbbbb68b5a9e22575` | Built, emulator only |
| `builds/e-pl8-v27-integration-5.json` | `abfc27db2ef03d1c1e0df82346a3668849cb98c92710a14aa8c98f5b4a8cb685` | Failed camera startup — do not flash |

Run at the repo root with the pinned EXIF stage, crops and Fn specs, jq,
Node, om-emu and `build/toolchain/bin/mn10300-elf-{gcc,as,ld,objcopy}`.
The generators check stock and base digests, padding and displaced instructions.
Make verifies original ranges, overlap, the pin and guest replay. Skip the
HUD/ADC generators and jq to build directly from the committed specs.

```sh
python3 -I tools/fetch.py e-pl8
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
