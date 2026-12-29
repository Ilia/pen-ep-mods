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

### Service and live job

The constructor at `0x7E6A81BE` installs `0x7E902EB4`. Slot +100
is `0x7E6AB706`, which calls `0x7E64BFF2`. Its range check at
`0x7E64C105` accepts only 0, 1 and 2. Anything else takes the log
path at `0x7E64C117` with a3 still zero. It can still send a request,
but the colour field is None. `0x7E64DCF9` builds the 44-byte message
with ID `0x4027` at +4, callback at +28, duration at +32, operation
at +36 and colour at +40. In particular, sending 3 and 4 to the
service cannot add red and yellow.

`0x7E70202A` stores the controller colour at +388. `0x7E6FF6EE`
builds the live job, preserving low mode bits when it sets bit 15.
`0x7E3664B8` translates that bit to bit 14 of `0x605DE222`.
The flag records whether peaking is active, not its colour.

### ISP inputs

`0x7E4F2FF0` and `0x7E4F3000` name effects 188 and 189 in their low
bytes (`ART_EXPOSE_PEAKING_WHITE` and `ART_EXPOSE_PEAKING_BLACK`).
`0x7E3A2482` maps 201 and 202 to these effects. Two parameter writers
at `0x7E4072D0` and `0x7E407587` write 1 and 2 respectively for White
and Black at parameter byte +109. The first sets bytes +97/+98
to 14/10; the second leaves +97 alone and sets +98 to 12. Both set
+87 to 3. The blend setup at `0x7E407708` uses `0x0800` at +32 and
calls `0x7E21474E` for +34, returning `0x0800` or `0xF800`. These
are opposite signs if interpreted as signed 16-bit weights. They
do not demonstrate selectable chroma. The separate lookups for
indices 18 and 19 at `0x7E228F0B` and `0x7E228F1F` return different
pointers but identical four-byte records within each colour pair.

### Display path to check

The call at `0x7E392626` passes `0xA087D0DC` as the image address
table. Its third word, `0xA087D0E4`, goes to `0x9A900040` at
`0x7E392B2C`. Bit 3 is enabled only with a nonzero pointer and a
width of at least 16 at `0x9A9000BC`. `0x7E392D7F` writes the
palette at `0x9A900380`. The current screen compositor covers
`0x9A900044` through `0x9A90004C`, so a menu screenshot alone cannot
establish the third image plane's contents, dimensions or ownership.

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
