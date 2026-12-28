# E-P5 2.7: focus peaking colour and level

Keep the stock MF Assist switch, the assignable Peaking button and
both native outlines. Add red and yellow and a Low, Normal and High
level control. Check the selected colour and threshold at the display
consumer; a changed menu label or a successful button dispatch alone
does not establish that the outline changed.

## Stock 1.8

Addresses below are in E108 MAIN, base `0x7E101020`. The English
directory is in block 1 at `0x368F64`. String IDs 2096 and 2103 are
Peaking and Peaking Settings. IDs 2105–2108 are White, Black and
their two help texts.

| Setting | Tag | Value descriptor | Values in MAIN |
|---|---|---|---|
| Peaking Settings (570) | `E341` | `0x7E54A784` | `0x7E547E29`: 1 White, 2 Black |
| MF Assist → Peaking (571) | `E351` | `0x7E54A798` | `0x7E547E2B`: 0 Off, 1 On |

The colour menu descriptor at `0x7EDA19E4` refers to two 24-byte
entries at `0x7ED9DE1C`. Another pair at `0x7EDE187C` and the help
pair at `0x7EDE18AC` are referenced separately at `0x7EDE1E6C`
and `0x7EDE1E70`. The switch at `0x7EDD6D58` uses `0x7EDD3C68`.
Assignment 572 is a third ID, the button action, not a colour.

The controller numbers are **reversed** relative to the menu.
`0x7E9FC177` reads 570 and chooses 2 for White, 1 otherwise.
`0x7EA0752A` first reads 571. Unless it is 1 the result is 0;
otherwise it reads 570 and makes the same conversion. Both call
virtual slot +100 with the colour in a1. The latter also passes
1000 in d0 and the caller's d2 in d1. The strings at `0x7E8F37AC`
through `0x7E8F37EC` name 0 None, 1 Black and 2 White. Appending
menu values alone would collapse both new colours to Black.

The existing routine test at `0x7E796D0F` supplies two virtual
results. It tests operations 1 and 2, not a colour choice. A
different path, `0x7E6FF72A`, calls `0x7E700496` (word +388) and
`0x7E70049D` (word +392 masked with `F0`). Only a nonzero colour
and no restriction set bit 15 of the halfword at sp+34. Do not
treat the restriction bits as colour channels.

## Checks before a camera test

1. Replay both native setting conversions, including disabled MF
   Assist, and all restriction bits with stock and damaged controls.
2. Trace the colour and filter parameters through the live job.
   Compare the two stock outlines before extending the choices.
3. Use real menu edits and flash-only restarts. Check both orders
   of enabling MF Assist and changing colour, the button override,
   half-press, capture, recovery and returning to stock settings.
4. Check level changes on the same input and keep Normal identical
   to stock. Check the live overlay independently of the JPEG.

## Builds: reproduce and rebuild

No modified image yet. The stock source is
`OLY_E_108_1800_0000_0000.BIN`, SHA-256
`cc59a4e13b3bf6c46405bd396975cb9c93a7634b7a4a36822259b1fc498b5cfd`.
