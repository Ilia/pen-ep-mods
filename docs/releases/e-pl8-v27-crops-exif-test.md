# E-PL8 2.7 · Built-in EXIF names

**`e-pl8-v27-crops-exif-2` passed the three paired JPEG and ORF checks
on camera.** The first build named the JPEGs only. Neither version needs
a test LUT.
The earlier [SD + EXIF trial](e-pl8-v27-sd-exif-test.md)
is withdrawn. The separate SD probe is for emulation only.

## First camera result

The LUMIX card initially held official 1.1 and an empty `LOOKS`
directory. The first EXIF updater matched its pin before ejection and
again when the owner returned the card. The camera started and captured
the following XPN pairs. The card was ejected after inspection without
installing the revision.

| Pair | JPEG IFD0 `ImageDescription` | ORF IFD0 | Effect `0x052f` in both |
|---|---|---|---|
| `PC270238` | TRI-X 400 | Stock | 6, 1280 |
| `PC270239` | LEICA M | Stock | 2, 1280 |
| `_C270240` | Stock | Stock | 0, 0 |

Stock means `OLYMPUS DIGITAL CAMERA`. All six fields were 32-byte ASCII
with space padding and a final zero. Natural retained no previous name.
The first two JPEGs were monochrome at every pixel. Pillow decoded all
three 4608×1704 JPEGs. LibRaw via rawpy unpacked and rendered all three
4640×3472 ORFs. ImageProcessing `0x1112` was `07 01`; `0x1113` was
`(0,876,4607,2579)` in each ORF. These files confirm XPN capture with
the two looks, not the first live frame, playback or the number of
power cycles.

## ORF revision

In the JPEGs `0x0529` matched the effect pair. In all three ORFs it was
zero. Stock MAIN `+4a6e70` sets output type 2 and the caller's mode 3.
For the six looks the path through `+4a6ee4` and `+4a75ba` clears
context +3554/+3556. Mode 3 skips the refill at `+4a75fe`. The second
pair at +3754/+3756 remains populated, as do the colour and variant.
The first trial required both family IDs and therefore skipped the name.

The revision accepts a missing first pair only for type 2, both words
zero, first variant and the exact second pair for that slot. It retains
the user-description guard. Only 325 decoded bytes changed, all in the
370-byte routine at MAIN `+3d600`. Read-only archive:
`build/epl8-stages/e-pl8-v27-crops-exif-2/c560da58907b/`.

Replay runs the stock ORF transition with two unrelated copies and one
diagnostic call skipped. In 204 paired output comparisons, only the six
matching RAW descriptions changed. All 204 buffers matched after masking
that field. A separate watchpoint test checks that ART7–14 do not read
beyond the six IDs or access any private labels. The English label and
saved XPN startup tests passed in emulation.

On reinsertion, the LUMIX card still held the verified first EXIF
updater. Only `DCOLYMP/E1269999.BIN` was replaced. The 66,060,288-byte
ORF revision matched its [pinned SHA-256](../specs/issue-207-epl8.md#orf-description-revision)
on read-back before safe ejection and again when the card returned.

## ORF revision camera result

| Pair | JPEG and ORF `ImageDescription` | Effect `0x052f` in both | SHA-256 prefixes, JPEG / ORF |
|---|---|---|---|
| `PC270241` | TRI-X 400 | 6, 1280 | `98572e6bd899` / `edceaf0970d8` |
| `PC270242` | LEICA M | 2, 1280 | `902c63c08e14` / `daf828e2766a` |
| `_C270243` | OLYMPUS DIGITAL CAMERA | 0, 0 | `9b1810e22f55` / `22f19fe03849` |

All six IFD0 descriptions matched byte for byte, including space padding
and the final zero. The 32-byte fields started at TIFF offsets 2424 in
JPEG and 2376 in ORF. Natural retained no previous name. MakerNote
`0x0529` still matched `0x052f` in JPEG and remained zero in ORF.

Pillow decoded the three 4608×1704 XPN JPEGs. Both ART JPEGs were
monochrome at every pixel; Natural was in colour. LibRaw via rawpy
unpacked and rendered all three full 4640×3472 ORFs. All three retained
the centred crop `(0,876,4607,2579)`. The card was ejected after
inspection without changing the updater. Alternate variants, longer
names, non-English menus and card-supplied looks still need camera checks.

## Camera check for the ORF revision

1. Start with a charged battery and the proven stock recovery updater
   available. After the update finishes, check a normal
   power-on and a second cold start with the card installed. Stop if the
   camera restarts, blanks, reports a write error or fails playback.
2. In English, select A or M, XPN, single shot and RAW+JPEG. Use
   **OK → Picture Mode**. Take three shots of the same scene, in order:
   **ART5 I – TRI-X 400**, **ART1 I – LEICA M**, then **Natural**.
   Check immediate review and playback of each pair. Keep the originals.
3. If that passes, check another variant, a non-English menu and a
   restart. Use a first variant of ART3 for **ORANGE & TEAL**. Record
   the order of extra shots. The XPN startup check is separate.

Read IFD0 `ImageDescription` in each JPEG and ORF separately. Expect
`TRI-X 400`, `LEICA M` and the stock description respectively, padded
to 31 ASCII bytes and terminated with zero. Reject a stale name on
Natural or a different variant. Decode both files and check MakerNotes
`0x0529` and `0x052f` against the first result. The revision should leave
the ORF's zero `0x0529` alone. Card-supplied names need a later loader test.

## First build isolation evidence

[Rebuild and pins](../specs/issue-207-epl8.md#isolated-startup-controls).
The read-only local archive is
`build/epl8-stages/e-pl8-v27-crops-exif/c30735abbe80/`.
Compared with `e-pl8-v27-crops-film-2`, MAIN differs by 537 bytes:
264 bytes at `+3d400`, 268 at `+3d600` and five at `+4c4922`.
The other two decoded blocks are identical. The album calls, resource
pointers, reset prefix and Fn paths are identical to the parent.

Guest replay passed all nine crop records, framing, review, film tables
and 144 description cases. The long card label case injects data into
guest memory; this build has no SD loader. A second comparison ran the
parent and candidate with identical inputs (six slots × three output
types × seven cases). All 126 pairs of 128 KiB output buffers matched
after masking just the 32-byte description. This is a serialiser test,
not a photograph.

Native no-card traces matched through 6.9 s. On FAT16 with `ART5.LUT`
present, both the first and remounted sessions matched the parent,
including sector counts and 229 processed frames after menu, shutter
half-press, Fn and OK input. Neither EXIF site ran in those sessions.
The six English labels in M and the first saved XPN rectangle passed.
