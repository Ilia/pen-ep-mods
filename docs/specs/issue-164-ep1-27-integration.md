# E-P1 2.7: component evidence, 2026-12-22

There is no integrated 2.7 image yet. The component tests below have
different inputs. In particular, the owner verified **2:1 in ar7b**;
the combined 2.6 + 2:1 image has a separate digest and no recorded
camera result. The [release tracker](https://github.com/Ilia/pen-ep-mods/issues/164)
remains open through hardware validation and publication.

## What can be reused

| Component | Evidence and boundary |
|---|---|
| [Panoramic 2:1](issue-57-panoramic-2to1.md) | [Owner confirmed ar7b](https://github.com/Ilia/pen-ep-mods/issues/57#issuecomment-7575335843): order, XPN label and boxed icons. The superseded ar7 is not the input. |
| [Live-view compositor](issue-49-overlay-compositor.md) | [Diagnostic LABEL and PROBE passed](https://github.com/Ilia/pen-ep-mods/issues/49#issuecomment-7583492770). Keep the single plane owner. The outlines are test content. |
| [Menu contract](issue-89-menu-contract.md), [settings store](issue-92-config-persistence.md) | `menu` passed, `cfgr` persisted settings after power-off and battery removal. The ALL RESET hook was not exercised and was dropped by owner decision. |
| [Lens ring](issue-117-lens-ring-aperture.md) | [Probe 23](https://github.com/Ilia/pen-ep-mods/issues/117#issuecomment-7885969025) on `board/117`, original 17 mm f/1.8 firmware 1.1. [Host replay](issue-167-ring-emulator.md) passed. Two normal shots in A, AF, no drift at rest and turns in both directions still need camera evidence. Sleep uses the manual P → A restart. |
| [Battery](issue-42-battery-percentage.md) | `batt-diag` is stage A, local in the main working tree. It reports raw samples. The discharge log in `docs/releases/e-p1-v2.7-batt-diag-test.md` is needed to assess the percentage curve. |
| [Overlay controls](issue-50-overlay-toggles.md), [focus meter](issue-41-focus-meter.md), [film name](issue-17-film-name-screen.md), [clean view](issue-51-clean-live-view.md) | Compositor validation does not validate these widgets. The agreed labels are BATTERY %, FOCUS METER and FILM NAME. Clean view is RAM-only. |
| [Low-light peaking](issue-10-low-light-peaking.md), [aspect on Fn](issue-66-aspect-fn.md) | Separate feature specs. Neither is proven by the existing sensitivity or aspect menu. |
| [Numeric level](issue-53-level-gauge.md) | Closed as not planned; the stock INFO gauge is sufficient. |

## Integration checks

Used `tools/merge_specs.py`'s `merge` without `take`, with `builds/e-p1-v25.json`
as base. Names below abbreviate `builds/e-p1-v26-<part>.json`. Comparison
uses `canon`, so notes, offset spelling and operation order do not matter.
These are in-memory comparisons, not new builds.

* `fl08 + sa-both2 + ar6bx + fdmf2 + artmenu2` reproduced all 406
  operations of released 2.6 with no conflicts.
* Replacing `ar6bx` with `ar7b` gave 493 operations, zero conflicts and
  exactly the local `e-p1-v26-xpn21` operation set. The [existing host
  result](issue-97-emulator-harness.md) covers menu and metadata, not crop
  geometry, the saved JPEG or the full-frame ORF.
* Substituting `ov` for `sa-both2` in that combination produced a startup
  conflict at block 0 offset `0x205e0`: the 18-byte fixed BODY stub and
  the compositor's 23-byte canary stub occupy the same site.
* Combining `ov` or `batt-diag` with `e-p1-v27-ringprobe23` produced three
  conflicts in each case: startup `0x205e0`, code `0x1a2de0` and state
  `0x1a89e0`. The identical live-view jumps at `0x6f52fb4e` lead to
  different code at `0x6f334200` in the two images.
  Selecting one image's bytes would discard the other handler. Integration
  requires a shared entry and linked state under one [SDK layout](../../sdk/layout.toml),
  plus a new replay profile for that layout.

## Existing image checks

Each image and local card copy matched the digest below. The first three
passed the E068 stock serializer, expected strict startup stop and assisted
Fn change (3/3 each). Run `nice -n 15 node emulator/check_e068.mjs --root
../firmware --build <name> --menu-only` from the lab checkout. The battery
spec and XPN combination are local to the main working tree. No component
test establishes that these features work together.

| Name | SHA-256 |
|---|---|
| `e-p1-v26-ar7b` | `5d2f11c1aad019eb3d1340a574fe63482be2475cc3e9dcf49eb907cf635156e3` |
| `e-p1-v26-ov` | `9827bd6d07ade9f2f11290343d9277dd6da626fcaef25cc92bb794956bd01c5e` |
| `e-p1-v26-batt-diag` | `809e3987b74030cd076369e339747f9e4070bd532456ca19d8e1ce6b8ce27653` |
| `e-p1-v26-xpn21` | `ce4c846b9c8e8757b61a35734b80830177dc64c52ea977a6f52c64a76f3c98ec` |
| `e-p1-v27-ringprobe23` | `36dc6bd5ef9cfc25af3224de928697961ddccbac57dcc8c028157f0b654d826e` |

## Remaining hardware evidence

The [crop-border report](https://github.com/Ilia/pen-ep-mods/issues/163)
shows XPN with bright horizontal boundaries on the LCD. The build and
cause are unknown. Compare peaking off/on on a defocused uniform target
in 4:3 and XPN, then check real detail close to the boundary. A menu
pass cannot decide whether this reproduces on the eventual candidate.

The local `build/stock-recovery/card/DCOLYMP/E0689999.BIN` matched the
[stock 1.4 hash](../../firmware/SHA256SUMS). This verifies the file only.
The [2.6 switch-away settings](../releases/e-p1-v2.6.md#notes) apply
before changing images: 4:3, Natural, IS off, stock Fn. Installation,
recovery, shooting, saved files and overlay interactions still require
verification against the actual release candidate.
