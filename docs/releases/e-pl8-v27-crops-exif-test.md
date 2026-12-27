# E-PL8 2.7 · Built-in EXIF names

The next camera candidate is **`e-pl8-v27-crops-exif`**. It adds only the
shot description and six constant names to the camera-tested crop badge
build. No test LUT is needed. The earlier [SD + EXIF trial](e-pl8-v27-sd-exif-test.md)
is withdrawn. The separate SD probe is for emulation only.

The LUMIX card returned with the official 1.1 updater and an empty
`LOOKS` directory. The new 66,060,288-byte updater matched its pin on
read-back before ejection. Camera results are pending.

## Camera check

1. Start on official 1.1 with a charged battery and the proven stock
   recovery updater available. After the update finishes, check a normal
   power-on and a second cold start with the card installed. Stop if the
   camera restarts, blanks, reports a write error or fails playback.
2. In English, select A or M, 4:3, single shot and RAW+JPEG. Use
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
`0x0529` and `0x052f`. Prior ORFs retained only the latter family ID;
record an unchanged ORF description separately. The physical caller
and its shot fields are still unverified. Card-supplied names need a
later loader test.

## Isolation evidence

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
