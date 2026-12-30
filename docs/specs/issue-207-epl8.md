# E-PL8 2.7 integration

The [revision 4 SD loader passed on camera](../releases/e-pl8-v27-sd-bank-test.md#revision-4-art4-control).
The camera selected card data in all six slots across restarts and
fell back independently for invalid and missing files. The fourteen-slot
trial corrected [ART2/4 descriptions](issue-199-epl8.md), but
[ART11/12 JPEG rendering failed](issue-209-epl8.md#first-ordered-set).
[Removing those two files restored both images](issue-209-epl8.md#no-flash-control).

**Do not flash `e-pl8-v27-crops-sd-exif`.** The owner reported a
boot loop with the ART5 test card. That trial shares SD and EXIF
changes with Integrations 5 and 6, but omits their custom Fn and HUD.
The owner confirmed normal startup after official 1.1 recovery. The
[boot loop investigation](../releases/e-pl8-v27-sd-exif-test.md#startup-investigation)
remains open.

The [SD transfer trace](../releases/e-pl8-v27-sd-exif-test.md#direct-and-buffered-reads)
shows direct sector transfers into MAIN on the withdrawn trial. Buffered
reads avoid those transfers, but CPU writes and late publication remain
separate concerns. Neither lab control is a camera candidate.

The [private SD bank](../releases/e-pl8-v27-sd-exif-test.md#native-bank-results)
passed twelve native guest boots on the ORF revision, including the
English Picture Mode and file-size boundary tests. The guest selected
all six files at 1 ms per queued read and kept built-ins at 5, 50 and
150 ms through stream restart. The first packed trial skipped all LUTs
when exFAT used slot 40. [Revision 2](#private-sd-bank) checks the
number of available blocks and preserves the filesystem's allocation.
The owner reported [no reset with the original ART5 file](../releases/e-pl8-v27-sd-bank-test.md#camera-result-with-art5-only)
on revision 2, but the custom name did not appear.

**Do not flash the direct Fn trials.** The combined build booted, but
the owner saw a blank screen and apparent shutdown on Fn regardless of
assignment. The owner confirmed the camera powers back on normally.
This is a separate symptom from the earlier startup failures. The owner
reinstalled [crop display Trial 4](../releases/e-pl8-v27-crops-test.md)
and confirmed normal operation.

**Do not flash Integration 5 or 6.** Stage 6 caused a continuous boot loop
without either battery hook. The owner confirmed another successful stock
1.1 restore. The cause of the two failures is unknown.

Native boot investigation: with a blank FAT16 card, stage 6 entered the
album loader at 106 ms, the mode hook at 274 ms and the plane hook at
300 ms. Without a card, historical stage 5 reached the battery hook at
3.83 ms, then mode and plane hooks at 274/284 ms without entering the
album loader. On the first stage 6 plane return the general registers,
SP and MDR matched entry. These are guest observations only.

The normal 900 ms snapshot precedes the first periodic watchdog refresh.
Extending the stage 6 blank-card run to 7200 ms reached MAIN +`725f9`
at about 4, 3005 and 6006 ms. The service calls SRAM `47001bb0` and
uses system controller registers `98e00090/94` and `98e000a4`. The
lab returns zero for the busy register and does not model watchdog
expiry. This run did not reproduce the camera reset. Frame processing
stalled at 59 as it does on stock.

For stage 5 the owner reported that the update finished
but the body did not respond to power-on, even after a battery reset with
the SD card removed. The owner confirmed that holding OK at power-on
with the stock 1.1 card restored the body. Cause unknown.

The boot lab preloads MAIN `[0,0xefe0)`. Integration 5 puts the HUD
and battery code at `+0x7400` and state at `+0x83f4` and `+0x83fc`.
In a no-card native boot experiment, restoring just `[0x7400,0x8400)`
to stock `ff` bytes before reset caused a fault at `0x7d9784a0`
(`+0x7480`, the startup battery hook). Integration 3 reached 40 processed
frames at 900 ms under the same conditions. This tests a missing-code
hypothesis, not what the physical loader actually copied. Hold the other
HUD builds pending verification of loader coverage and runtime ownership.

Development image 1 combines the four additional ratios, two Fn actions
and the first film processing and Picture Mode trial. It is incomplete.
The separate [label probe](issue-208-epl8-flash-test.md) is the camera
update test.

## Builds: reproduce and rebuild

### Private SD bank

For the [fourteen-slot extension](issue-209-epl8.md) use
`python3 -I tools/fetch.py e-pl8`, `python3 -I tools/epl8_sd_bank.py --art14`
to regenerate the spec and `python3 -I tools/make.py builds/e-pl8-v27-crops-sd-14.json`
to pack it. For revision 2 use `python3 -I tools/epl8_sd_bank.py --art14-passes`
and `python3 -I tools/make.py builds/e-pl8-v27-crops-sd-14-2.json`
with the [same prerequisites](issue-209-epl8.md#builds-reproduce-and-rebuild).
For revision 3 use `python3 -I tools/epl8_sd_bank.py --art14-single`
and `python3 -I tools/make.py builds/e-pl8-v27-crops-sd-14-3.json`.
For revision 4 use `python3 -I tools/epl8_sd_bank.py --art14-live`
and `python3 -I tools/make.py builds/e-pl8-v27-crops-sd-14-4.json`.

| Spec | SHA-256 | State |
|---|---|---|
| `builds/e-pl8-v27-crops-sd-14-4.json` | `dba50ebab97b06988f271a1d9bf2adf0fe9b3467739f5b20901bfb5926c4d29f` | On camera: [11 pairs, 22 matching descriptions](issue-209-epl8.md#revision-4-camera-result). [Variants consistent; ART11–14 still differ with matching LUTs](issue-209-epl8.md#revision-4-rendering). Five builder checks, 30 bounded tests and [native checks including the menu rerun](issue-209-epl8.md#revision-4) passed. [Owner confirmed missing-file fallback](issue-209-epl8.md#revision-4-hue-and-fallback). |
| `builds/e-pl8-v27-crops-sd-14-3.json` | `964d7394b2d64414911217f581962937b78d466da003a52a6722371aa12fb37c` | Superseded (`a249330`): direct jobs bypass the shot builders. Packed replay, four builder checks, 26 bounded tests and seven native starts passed. |
| `builds/e-pl8-v27-crops-sd-14-2.json` | `66db8ec6837e4261e0d31a66d7939c7a62ba316a81bdf246fb59028761a5eb52` | On camera: [ART11/12 recovered at 0.508/0.504 of stock, Vintage I named in both formats, II/III stayed stock](issue-209-epl8.md#revision-2-result). |
| `builds/e-pl8-v27-crops-sd-14.json` | `3f4bf3600fb56269c3e556056062b2ceb0b12809faa18130be46a2c20cf23b6a` | On camera: [ART11 black, ART12 nearly black, both RAW images intact](issue-209-epl8.md#first-ordered-set). Stock fallback passed. ART13 I pending. |
| `builds/e-pl8-v27-crops-sd-bank-4.json` | `81158031a0054f1dd7f1b8f2c5747aeb0b74ceab5cffbecb1fa7dbcbc85b4593` | [Startup loader passed](../releases/e-pl8-v27-sd-bank-test.md#revision-4-art4-control). ART2/4 metadata failed with both ratios. |
| `builds/e-pl8-v27-crops-sd-bank-3.json` | `3c3361ac2b02b9edccc24cad0106b46b32e003d5792a20b6a184ef5a84a3b446` | On camera, [ART5 accepted but both pairs kept TRI-X 400](../releases/e-pl8-v27-sd-bank-test.md#revision-3-art5-only). |
| `builds/e-pl8-v27-crops-sd-bank-2.json` | `74e01f44aef695afe5a19e0a82dd8a38b7c7847730b7a53f2945ae5cc5655e81` | On camera, ART5 boot and playback passed. [SD name and dark curve failed; ART2 description still stock](../releases/e-pl8-v27-sd-bank-test.md#camera-result-with-six-files). |
| `builds/e-pl8-v27-crops-sd-bank.json` | `4288c5d397e2b98dbf108b9540c4302374f6ef64d38c39eedcf7cc09d2783bc1` | Superseded (`330d05e`): [no reads on exFAT](../releases/e-pl8-v27-sd-bank-test.md#sdxc-and-exfat). Lab only. |

For revision 4, from the root with Node, om-emu and the pinned ORF
revision spec, skip the generator for the checked-in spec:

```sh
python3 -I tools/fetch.py e-pl8
python3 -I tools/epl8_sd_bank.py
python3 -I tools/make.py builds/e-pl8-v27-crops-sd-bank-4.json
```

For revision 3 use `f6cad01` for the same fetch, generator and packed
tests, with `python3 -I tools/make.py builds/e-pl8-v27-crops-sd-bank-3.json`.
For revision 2 use `03f2ac9` for the same fetch, generator and packed
tests, with `python3 -I tools/make.py builds/e-pl8-v27-crops-sd-bank-2.json`.
For the first bank use `330d05e` for the same fetch, generator and
packed tests, with `python3 -I tools/make.py builds/e-pl8-v27-crops-sd-bank.json`.

The generator uses `build/toolchain/bin/mn10300-elf-{as,gcc,ld,nm,objcopy}`
and `emulator/epl8/sd-bank.mjs` to link `emulator/epl8/sd-bank.S` and
`tools/epl8_sd.{S,c}`. It checks the stock and parent pins, MAIN hash,
padding and original targets. It compares all three decoded blocks after
repacking. Make verifies the container, intended edits and output hash,
then replays the reset prefix, built-in films, crops, peaking and EXIF.
The separate native test needs both this updater and the [ORF revision](#orf-description-revision)
under `build/`. It links a second copy for comparison and probe addresses
and executes the packed candidate.

```sh
python3 -I tools/test_epl8_crops.py CropTrials.test_sd_bank
node --test emulator/epl8/sd-bank.test.mjs
E126_PACKED_BANK=1 node --test --test-concurrency=1 --test-name-pattern='E126 native SD bank' emulator/epl8/sd.test.mjs
```

### ORF description revision

| Spec | SHA-256 | State |
|---|---|---|
| `builds/e-pl8-v27-crops-exif-2.json` | `c560da58907b56ec20bd0fd3046343fa972dc324294c9863ed130f1426596326` | On camera, [three XPN JPEG and ORF pairs passed](../releases/e-pl8-v27-crops-exif-test.md#orf-revision-camera-result). Current stock-Fn baseline without SD loading. |

Skip the generator for the pinned spec. Regeneration uses the first
built-in EXIF spec and `build/toolchain/bin/mn10300-elf-{as,gcc,ld,objcopy}`.
It checks stock and parent digests, reproduces the original hook from
`tools/epl8_exif.{S,c}` and verifies the new code fits the padding.
Make checks the pin and replays the ORF transition and serialiser.

```sh
python3 -I tools/fetch.py e-pl8
python3 -I tools/epl8_exif.py --orf
python3 -I tools/make.py builds/e-pl8-v27-crops-exif-2.json
python3 -I tools/test_epl8_crops.py CropTrials.test_orf_description
node --test emulator/epl8/exif.test.mjs
nice node --test --test-concurrency=1 --test-name-pattern=crops-exif-2 emulator/epl8/boot.test.mjs
```

### Isolated startup controls

| Spec | SHA-256 | State |
|---|---|---|
| `builds/e-pl8-v27-crops-exif.json` | `c30735abbe80b573add83479fcd22bd6e9e6998a6e145ccaaf997dfad0f5fd5d` | On camera, [JPEG names passed, ORFs kept stock](../releases/e-pl8-v27-crops-exif-test.md#first-camera-result) |
| `builds/e-pl8-v27-crops-sd-probe.json` | `530380c4e413e91e8e0079db21e52df69b5242d18e30202df8d8974a8ebd84ba` | Built, [emulator only](../releases/e-pl8-v27-sd-exif-test.md#read-and-discard-control) |

Each starts independently from the badge build. Skip `jq` and the probe
generator to use the checked-in specs. `jq` checks both parent pins and
the shared film operations. It keeps six private labels and two EXIF
operations, omitting the loader, its state and the menu pointers.
`tools/epl8_sd_probe.py` uses `build/toolchain/bin/mn10300-elf-{as,ld,objcopy}`
and `tools/epl8_sd_probe.S`. It checks the stock and badge spec hashes,
album calls and padding, and selects only the read call and code.
Make checks the stock ranges, overlap and result pin and runs Node with
om-emu. The build and test commands run from the project root.

```sh
python3 -I tools/fetch.py e-pl8
jq -es 'if .[0].sha256=="f671ed6963680e9ded0307a44f93a15c82b70e0dc3a35bf2cab6347af38af5ae" and .[1].sha256=="56fc29863fe68ca3179416379a20b9d1afaa900773aff5cab4be542f93114d81" and .[0].ops[141:189]==.[1].ops[:48] and (.[1].ops|length)==72 then .[0] + {name:"e-pl8-v27-crops-exif",description:"#199: built-in EXIF names on the #207 crop badge build, stock album calls and Fn",ops:(.[0].ops + [.[1].ops[52:][] | select(.block==0)]),sha256:"c30735abbe80b573add83479fcd22bd6e9e6998a6e145ccaaf997dfad0f5fd5d"} else error("unexpected badge or EXIF parent") end' builds/e-pl8-v27-{crops-film-2,exif-1}.json > builds/e-pl8-v27-crops-exif.json
python3 -I tools/make.py builds/e-pl8-v27-crops-exif.json
nice node --test --test-concurrency=1 --test-name-pattern=crops-exif emulator/epl8/boot.test.mjs
python3 -I tools/epl8_sd_probe.py
python3 -I tools/make.py builds/e-pl8-v27-crops-sd-probe.json
python3 -I tools/test_epl8_crops.py CropTrials.test_sd_probe
node --test --test-reporter=spec emulator/epl8/sd-probe.test.mjs
```

### SD looks and EXIF with stock Fn

| Spec | SHA-256 | State |
|---|---|---|
| `builds/e-pl8-v27-crops-sd-exif.json` | `f302eb94ba621fb56d5240fd05e51639f666481e4f60a08c0103b8a925c5d12f` | Withdrawn: [camera boot loop](../releases/e-pl8-v27-sd-exif-test.md). Local replay only. |

```sh
python3 -I tools/fetch.py e-pl8
jq -es 'if .[0].ops[141:189]==.[1].ops and .[2].ops[:48]==.[1].ops and (.[2].ops|length)==72 then .[0] + {name:"e-pl8-v27-crops-sd-exif",description:"#207: camera-tested crop badges and stock Fn with SD looks for #196 and EXIF names for #199",ops:(.[0].ops + .[2].ops[48:]),sha256:"f302eb94ba621fb56d5240fd05e51639f666481e4f60a08c0103b8a925c5d12f"} else error("unexpected film base") end' builds/e-pl8-v27-{crops-film-2,film,exif-1}.json > builds/e-pl8-v27-crops-sd-exif.json
python3 -I tools/make.py builds/e-pl8-v27-crops-sd-exif.json
node --test --test-name-pattern='crops-sd-exif' emulator/epl8/{boot,sd}.test.mjs
```

Skip jq for the checked-in spec. Reproduction uses the pinned specs,
Python, Node and om-emu. The jq command checks the shared film operations
and appends only the 22 [SD](issue-196-epl8.md) and two [EXIF](issue-199-epl8.md)
operations. Make checks the stock bytes, pin and replay. The three decoded
blocks matched the badge build plus those operations exactly: 1,361 MAIN
bytes, 48 resource bytes and no third-block changes. The startup crop
report remains open. This build does not change display geometry.

### Crop display Trial 4 with six looks and stock Fn

| Spec | SHA-256 | State |
|---|---|---|
| `builds/e-pl8-v27-crops-film-2.json` | `f671ed6963680e9ded0307a44f93a15c82b70e0dc3a35bf2cab6347af38af5ae` | On camera, badge passed. [XPN live view briefly looks squashed at power-on](../releases/e-pl8-v27-crops-test.md#brief-distortion-on-power-up), then corrects itself. |
| `builds/e-pl8-v27-crops-film.json` | `f7e765afbc381a1116b2f17e56bae3188c93ede93ba1057243b09cd0ace34534` | On camera: seven RAW+JPEG pairs decoded. Right-hand badge blank on 2:1 in the direct aspect selector. |

```sh
python3 -I tools/fetch.py e-pl8
jq -s '.[0] + {name:"e-pl8-v27-crops-film",description:"#207: crop display Trial 4 with six built-in looks and stock Fn for #195 and #197",ops:map(.ops) | add,sha256:"f7e765afbc381a1116b2f17e56bae3188c93ede93ba1057243b09cd0ace34534"}' builds/e-pl8-v27-{crops-display-4,film}.json > builds/e-pl8-v27-crops-film.json
python3 -I tools/make.py builds/e-pl8-v27-crops-film.json
node --test --test-name-pattern='e-pl8-v27-crops-film:' emulator/epl8/boot.test.mjs
```

Skip jq for the checked-in spec. The command appends 48 operations from
the [film trial](issue-195-epl8.md) to the 141 operations of the
[camera-tested rollback](../releases/e-pl8-v27-crops-test.md). Make
checks the original bytes, updater digest and guest replay. No assembler
is needed. [Camera test](../releases/e-pl8-v27-film-test.md).

For the badge revision, `python3 -I tools/fetch.py e-pl8`, optionally
`python3 -I tools/epl8_crop_badge.py` from the exact first crop + film
spec, then `python3 -I tools/make.py builds/e-pl8-v27-crops-film-2.json`.
[Checks and camera procedure](../releases/e-pl8-v27-crops-test.md#right-hand-badge-after-ok-on-the-aspect-tile).

### Direct Fn and built-in looks

| Spec | SHA-256 | State |
|---|---|---|
| `builds/e-pl8-v27-crops-fn-film.json` | `7c6ede3b24741da73b37b05f69067d2681b5183eb1a639e4eb129fba7a0594e9` | Camera switched off on Fn press — withdrawn |
| `builds/e-pl8-v27-crops-fn-2.json` | `9333590200e3074a83ec9986f1e8bf18ebee47eba06b839e1f317663e8f1721f` | Suspended: same direct path, emulator only |

```sh
python3 -I tools/fetch.py e-pl8
python3 -I tools/epl8_fn_direct.py
python3 -I tools/make.py builds/e-pl8-v27-crops-fn-2.json
jq -s '.[0] + {name:"e-pl8-v27-crops-fn-film",description:"#207: direct Fn selector and corrected crops with six built-in looks for #200, #195 and #197",ops:map(.ops) | add,sha256:"7c6ede3b24741da73b37b05f69067d2681b5183eb1a639e4eb129fba7a0594e9"}' builds/e-pl8-v27-{crops-fn-2,film}.json > builds/e-pl8-v27-crops-fn-film.json
python3 -I tools/make.py builds/e-pl8-v27-crops-fn-film.json
```

Skip the generator and jq for pinned specs. The generator checks E126
1.1 and the exact crop + Fn spec, assembles `tools/epl8_fn_direct.S`
with `build/toolchain/bin/mn10300-elf-{as,ld,objcopy}`, and checks size
and padding. The film build adds just the 48 operations of the pinned
film trial. Make checks expected bytes, output digest and guest replay.
Both spec/updater pairs are archived locally under `build/epl8-stages/`.
[Startup evidence and camera checks](../releases/e-pl8-v27-fn-test.md).

### Trial 4 plus Fn: isolate the button assignments

| Spec | SHA-256 | State |
|---|---|---|
| `builds/e-pl8-v27-crops-fn.json` | `059aaf0e782eee5c1c161d8ec0c456efefa7105019a0f2bf55252216339de8ca` | On camera: boot and Fn aspect worked. Picture Mode stopped at the SCP tile. |

```sh
python3 -I tools/fetch.py e-pl8
python3 -I tools/epl8_crop_fn.py
python3 -I tools/make.py builds/e-pl8-v27-crops-fn.json
```

The optional generator verifies stock 1.1 and the exact display-4 and Fn
specs. No compiler needed. Relative to display-4 the only changes are
1,706 MAIN bytes across the 18 original Fn operations. The first edit is
at `+33b118`. These same Fn operations were in both failed integrations.
[Startup and camera checks](../releases/e-pl8-v27-fn-test.md).

### Stage 6: no battery hooks

| Spec | SHA-256 | State |
|---|---|---|
| `builds/e-pl8-v27-integration-6.json` | `2ddeab8e7e9d416861bec99090de365b0797588e0fc92e248f0216547a36ce8b` | Boot loop on camera, stock restored — do not flash |

From the repo root with the MN10300 tools listed below and pinned Integration 3:

```sh
python3 -I tools/fetch.py e-pl8
python3 -I tools/epl8_hud.py --integration-6
python3 -I tools/make.py builds/e-pl8-v27-integration-6.json
node --test --test-name-pattern='integration-6|Reject Integration 5' emulator/epl8/sd.test.mjs
node emulator/epl8/boot.mjs build/epl8-integration6-nocard.png --candidate e-pl8-v27-integration-6 --native
node emulator/epl8/boot.mjs build/epl8-integration6-native.png --candidate e-pl8-v27-integration-6 --native --card blank FULL MENU MENU HALF
```

Skip the generator to use the pinned spec. It verifies the parent, padding,
displaced instructions, stock reset prefix and both stock battery callers.
Only four MAIN ranges differ from Integration 3: two HUD jumps, 827 bytes
at `+0x3d800` and the pending word at `+0x3e7fc`. No ADC or HUD.CFG.
The guest requested `0xe0800` bytes from `0x4030f000`. Even after filling
`[0x687d,0xe000)` with `0xa5` in RAM before reset, the 827 bytes matched
the file at the first HUD plane hook at 284 ms. This verifies simulated
loading, not the cause of the physical failure. Native runs processed
40 frames without a card and 98 with the menu restart.

Stage 6 is withdrawn. The commands above are for local reproduction only.

| Spec | SHA-256 | State |
|---|---|---|
| `builds/e-pl8-v27-integration-1.json` | `e08696648d4d71d48733386871b84058e68ba80099fbcfa24b7cae6cc5b4a0eb` | Built, emulator only |
| `builds/e-pl8-v27-integration-2.json` | `36b2e8933bed915b11a64a02a3715de0d17adf96e3cdd5cc28bb216e4006df89` | Built, adds [SD trial 2](issue-196-epl8.md), emulator only |
| `builds/e-pl8-v27-integration-3.json` | `03670e36ada50a1a420a3234345f4aa561aeadf940959a02243ab03f028ecb1c` | Built, adds [EXIF trial 1](issue-199-epl8.md), emulator only |

The Mac mini holds separate read-only copies of the spec and card file in
`build/epl8-stages/<name>/<first 12 SHA-256 digits>/`. Each stage uses
the same card filename. Only the [label probe](issue-208-epl8-flash-test.md)
is ready for the first camera update test.

### LCD development stages

| Spec | SHA-256 | State |
|---|---|---|
| `builds/e-pl8-v27-hud-1.json` | `bb8a5b8ddd5e6918767389d3c2df3432f85d0f3b8e2f50246d4cfd0db5b1cd88` | Built, emulator only |
| `builds/e-pl8-v27-integration-4.json` | `f5670e14bdf8887e9a399a4a9bbfb75802f5cd6b40ff6f647a079f6ed562ad8f` | Built, emulator only |
| `builds/e-pl8-v27-adc-1.json` | `dd22f677dc83742a7636d608fe6dbf6740abb8ef87e177cfbbbb68b5a9e22575` | Built, emulator only |
| `builds/e-pl8-v27-integration-5.json` | `abfc27db2ef03d1c1e0df82346a3668849cb98c92710a14aa8c98f5b4a8cb685` | Failed camera startup — do not flash |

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

### Stage 3

The EXIF spec includes SD stage 2 and film processing. With jq, Node,
om-emu and the three pinned specs, rebuild with:

```sh
python3 -I tools/fetch.py e-pl8
jq -s '.[0] + {name:"e-pl8-v27-integration-3",description:"#207: partial integration with shot-local film description for #199",ops:map(.ops) | add,sha256:"03670e36ada50a1a420a3234345f4aa561aeadf940959a02243ab03f028ecb1c"}' builds/e-pl8-v27-{crops,fn,exif-1}.json > builds/e-pl8-v27-integration-3.json
python3 -I tools/make.py builds/e-pl8-v27-integration-3.json
node --test --test-name-pattern=integration-3 emulator/epl8/sd.test.mjs
```

Skip jq for a pinned build. Make checks stock ranges, overlaps and pin.
All 144 metadata fixtures and both FAT16 regressions passed. Native boot
processed 98 frame ends but captured no photo. See the EXIF trial for
camera checks and the limits of the serialiser fixtures.

### Stage 2

Stage 2 uses the SD spec **instead of** the film spec because it already
contains the film operations. The same stock, tool and make checks apply:

```sh
python3 -I tools/fetch.py e-pl8
jq -s '.[0] + {name:"e-pl8-v27-integration-2",description:"#207: partial integration with SD look names and processing for #196",ops:map(.ops) | add,sha256:"36b2e8933bed915b11a64a02a3715de0d17adf96e3cdd5cc28bb216e4006df89"}' builds/e-pl8-v27-{crops,fn,sd-2}.json > builds/e-pl8-v27-integration-2.json
python3 -I tools/make.py builds/e-pl8-v27-integration-2.json
node --test emulator/epl8/sd.test.mjs
```

The guest accepted six LUT1 files, displayed all six English names through
Fn, and retained built-ins independently for missing, short, oversized and
unterminated inputs. Native boot processed 98 frame ends across menu restart.
No new photo writes occurred. See the SD trial for unapplied fields.

### Stage 1

From the repo root with the three pinned source specs, jq, Python, Node
and the pinned om-emu checkout:

```sh
python3 -I tools/fetch.py e-pl8
jq -s '.[0] + {name:"e-pl8-v27-integration-1",description:"#207: partial emulator integration only: crops, Fn and film trial",ops:map(.ops) | add,sha256:"e08696648d4d71d48733386871b84058e68ba80099fbcfa24b7cae6cc5b4a0eb"}' builds/e-pl8-v27-{crops,fn,film}.json > builds/e-pl8-v27-integration-1.json
python3 -I tools/make.py builds/e-pl8-v27-integration-1.json
node --test emulator/epl8/boot.test.mjs
node emulator/epl8/boot.mjs build/epl8-int-live.png --candidate e-pl8-v27-integration-1 --native --card blank FULL MENU MENU HALF
```

Skip jq for a rebuild from the committed spec. Make checks stock bytes,
overlaps, the output digest and guest routines. The combined MAIN digest
`1a0acf140a0b38a6d5dda72a943371e0c79436f1d0d369fdf167c03b3cafb924`
must give the same size and geometry digest as the four-crop build.

## Emulator and camera checks

* Before staging and merging each E-PL8 change, [compare settings](../../emulator/epl8/README.md#compare-settings-before-staging-or-merging)
  against stock or the last accepted build. Include cancel, confirm,
  restart and fallback where relevant. [Revision 4 matched stock at
  all 14 checkpoints](issue-209-epl8.md#revision-4-settings-regression)
  including saved ART variants, Add Effects and hue. Repeat on the
  integrated candidate alongside image, startup and recovery tests.
* Assign Fn in Custom B. Both banks must show IDs 1, 3, 2, 4, 9, 5, 6,
  8, 7, 1, 3. The four new ratios produce identical shooting HUD pixels,
  so a screenshot alone cannot establish that the selection changed.
* Assign Picture Mode instead. In English, compare all six M Live Control
  frames to the standalone film trial. See [film evidence](issue-195-epl8.md)
  and [Fn limitations](../releases/e-pl8-v27-fn-test.md).
* Native boot processed 98 frame ends and completed requests 0, 25, 25.
  The virtual card recorded no extra writes for a photograph.
* No camera result. Before review, finish the remaining features and run
  each issue's checks on the combined image. After the label probe and
  stock restore, compare each crop and look in PASM, both Fn assignments,
  reboot, playback, JPEG and RAW against the separate trials.
