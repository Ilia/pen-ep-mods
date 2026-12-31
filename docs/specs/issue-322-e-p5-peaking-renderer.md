# E-P5 live peaking: colour and sensitivity experiment

**Emulator only.** The first attempt failed at the live effect selector.
Setting Red High (11) requested White (2) at `0x7E70202A`, but the
display chose Black (189). The second input sentinel `0xC0666666`
was unchanged. A third conversion at `0x7E3AA605` reads the setting
independently of the button and MF Assist.

## Builds: reproduce and rebuild

| Spec | Firmware SHA-256 | State |
|---|---|---|
| `builds/e-p5-v27-edges.json` (first attempt) | `05e48972ed2b1f54f032e3808a71362d2b5de6b1bb71eda036ef281cd80ce8f5` | Unpinned, superseded; failed live routing |

For the first attempt use the [second image window lab](https://github.com/Ilia/pen-ep-mods/blob/13db04c/docs/specs/issue-321-e-p5-second-image.md)
with the archived manifest. From `build/lab` run `python3 -I tools/fetch.py e-p5`
and `python3 -I tools/make.py ../../builds/e-p5-v27-edges.json`.
