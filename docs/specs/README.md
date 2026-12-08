# Implementation specs

One file per issue: `issue-N-<slug>.md`, written from static research (2026-12-08, not yet verified on the camera).
An Opus check of each spec happens before it is built.

## Cross-spec clashes to resolve before building

- **Screen-aids body 0x6F1B5F00:** #10, #41 and #49 all extend it. The #41 meter code must start at 0x6F1B6132,
  because `sa_body` ends there. The #41 spec says 0x6F1B6130.
- **#45 shadow marks grow `sa_body` too (+144 B max, in place, no new RAM, no state byte):** a merged #10 + #41 + #45 body is one `sa.S` of about 1,134 B (ends about 0x6F1B6366). #45 needs two plane palette indices (shadow 5 and 7 = 5 | 2, the peaking colour copy) or one with a priority mask; #49 lists 4-7 as outline / warning red / green / yellow and #17 wants entry 4: settle in the #49 merge.
- **s0 free run 0x6F334200:** shared by #17, #42 and #49. Each needs its own sub-range and a byte budget.
- **Fn value list 0x6F330F60 (setting 71):** #28, #50, #51, #66 and #71 all add Fn values. **Resolved in `issue-28-fn-builder.md` (research, not built):** one builder, one dispatch table (`jmp DISP` at 0x6F3B7A67, no NR, no GATE patch), list order `... 174 175 396 388 176 2000`; the lists move to 0x6F331400-0x6F3317FF. #50 rows 1-8, #66 rows 1-15 and #71 rows 1-2 and 5-16 are withdrawn once the owner agrees.
- **Element ids 3884-3939:** #50 and #51 list them as free, but table 0x6F4619BA uses them (V, #66 research). The #28 spec gives a vetted donor pool instead (reuse of the elements of dead Fn values: R 337 / 343 / 712 / 334, B 2262 / 2263 / 1565 / 1564, A 1573 / 2261); 1552-1555 are not free.
- **LCD rect table:** ar5p's copy is at 0x6F33A230. #65 proposes a second table at 0x6F33A290. Drop it if ar6/ar6b
  fixes records 4 and 7 in the copy.
- **Wait hook 0x6F52FB4E:** s0, #17, #42, #49 and #67 all hang off it. One dispatcher.
- **EXIF serialiser 0x6F567151:** FL-08 (pinned) and #67-#70 share it.
- **#67 uses the IS focal-length setting (388) as the lens key.** Check the menu row is still reachable with IBIS disabled.
- **#67/#70 FNumber denominator:** #70 says 10 and #67 says 100. Use the stock filler's denominator (0x6F569F27). Profile limit is 16 lines (#70 needs one line per stop).
- **Lens-present flag is 0x601E754E** (39 literal references in block 0; 0x601E7E4E has none). Fixed in #67, #69 and #70 on 2026-12-08.
- **#68 hooks a different site (call 0x6F218F72) from #67/#69/#70 (serialiser 0x6F567151).** Pick one hook for all lens EXIF fields.
- **#71 Fn value 388 (LENS):** no fixed slot in the Fn list at 0x6F330F60; its data lives in 0x6F333500-0x6F3336FF. In a merged build it is one case of the shared GATE' (#66) and one entry of the shared Fn builder (order `... 174 175 396 388 <#51> 2000`). Element ids 598/599 (#66 uses 600/601, #117 proposes 600/601).
- **Key post hook 0x6F1C201F (block-0 0x30BFF, 5 B):** #51 (key stub B, probe), #32 (long press) and, when written, #31 / #29 all hook it. One shared stub with a filter chain; do not write two `jmp`s. #32 claims 0x6F33E400-0x6F33E7FF for its part.
- **Arrow release call returns 0x6F3B7BE9, 0x6F3B7C1B, 0x6F3B7C4D, 0x6F3B7C7F (#29 step 2):** only #29 hooks them. They call the shared Fn builder (#28) through a `fn_dispatch_key(ctx, setting)` twin of `fn_dispatch`; #28's `fn_dispatch` reads setting 71 only. #29 step 4 adds a filter link to the shared key-post stub at 0x6F1C201F (#32, #51, #31); #32 says arrows are excluded there (hold-off).
- **Decided (2026-12-08): #28 is the one Fn builder.** Its value list (0x6F331400-0x6F3317FF) and dispatch at 0x6F3B7A67 replace the Fn-list ops in #50 (rows 1-8), #66 (rows 1-15) and #71 (rows 1-2, 5-16). Those features register a handler in #28's table.
- **#30 quick panel (Fn value 177 "PANEL"):** patches two places inside GATE / BODY (ar5p op 170: 0x6F332B37 and 0x6F332B88) to make BODY record-driven (REC per modal panel). #66 L (one-row aspect strip) replaces the same op wholesale: it should become a second REC instead. Element 601 (dormant, #66 no longer needs it after #28) and text 536 (`4"x6"`, block 1 0x21F016) are taken by #30; #28's Fn value list then has 16 entries (15-slot layout to extend). Claims 0x6F331800-0x6F331FFF.
- **#31 single press (Fn dispatch is #28's alone):** #31 adds no hook, no FNTAB row and no stub. Native actions (a value of 0x6F3E94B0 with a press record in the default shooting table 0x6F4B1988: ISO 9, WB 12, metering 2, flash 24, AF 424, drive 2053, IS 429) need only a value-list entry and a name element in #28's builder, and never enter DISP / GATE (code != 0 takes the stock path). Fn value ids are one registry for all buttons: free ids (absent from 0x6F3E94B0 and the lists of settings 71, 74, 79) are 174-177, 388, 396, 2171-2176. The DOWN site 0x6F3B7938 is reserved for #32 / #33; #31 does not write it.
- **#26 reload and #119 share the loader op 0x6F1B3000-0x6F1B37FF.** #26 is a source diff (gate, name fix, result bytes, about 135 B) on the loader; build it on `loader6.s` first, re-apply on #119's `loader7.s`; total stays under 2,048 B. #26 also claims the single bytes 0xAF1B3921-23 (counter, results); FLAG 0xAF1B3920 gets a third value 0xFE. Option B (Fn value **2171**; 177 is #30's) needs a fifth donor set and a 16-entry list from #28 (donor limit k <= 4, list of 15).
- **Slot descriptors DESC 0x6F1B4100 (#25, #119):** #25 changes 8 four-byte pointer fields (matrix +16 of ART 2/3/4/6, WB +20 of ART 1/2/4/5) in the v25 descriptor op at 0x22CE0; #119 keeps DESC unchanged and rewrites only the loader. Merge #119's loader op first, then the #25 descriptor fields. #25 also needs the descriptor `new` bytes regenerated if #27 (more than six looks) moves DESC.
- **Live-view AE target hook 0x6F5631A4 (#116):** only #116 hooks it (5 B at block-0 0x3D1D84, `jmp 0x6F340000`). No other spec uses the live-view AE engine (task 0x6F5615DF, 0x6F561000-0x6F567000). Free range 0x6F340000-0x6F3400FF is claimed in the table below; #29's range ends at 0x6F33FFFF.

- **Fn DOWN site 0x6F3B7938 (block-0 0x226518, 5 B) and UP prologue in #28's DISP:** #33 takes the DOWN site; #32 as written senses through the key-post tap, #33 proposes both use the DOWN / UP sites with one `gest` module (see `issue-33-double-press.md` 3.1). A button with a double action holds its single back by the window W and replays it; with no double configured there is no delay. #28 must add a `gest_up` prologue, `fn_has` and an `ovr` value to `fn_dispatch`.

- **Dial-event hooks (#34):** #34 hooks the three dial handler entries 0x6F3BE890, 0x6F3BE97E and 0x6F3C63B8 (11 / 11 / 9 B, block-0 0x22D470, 0x22D55E, 0x234F98) and reads the held-key state byte 0x601E5CE0 (Fn = bit 0). #35 (dial assignments, no spec yet) will probably touch the function lookup 0x6F3B9042 (5 B `8a041ca03a`) or the same entries: one stub per site, no second `jmp`. #34 sets a `cmb_used` flag that #28's `fn_dispatch` and the #32 / #33 gesture module must test, so a press that produced a combo is not also a tap, long or double press. See `issue-34-button-dial-combos.md` 3.3.

- **DIAL FUNCTION tables (#35, `issue-35-dial-assignments.md`):** #35 is data only: it re-points the four composite value records 0x6F4A4350 / 4364 / 4378 / 438C (rows, list, byte count) and the eight element records 0x6F42ADC0 / ADD8 / AEF0 / AF08 / B020 / B038 / B138 / B150 (count, list pointer), and rewrites three unreferenced elements (3495, 3496, 3509; 3510 / 3511 spare) as dial labels. It adds **no hook** and does not touch 0x6F3B9042 or the three #34 sites. No other spec writes these records; the stock tables stay in place. If #34's D10 or a manual-lens auto swap later wants 0x6F3B9042, that is one shared stub (D3 of #35). Settings 107-114 hold function ids: #117's ring posts the dial events, so it follows whatever dial 1 / dial 2 is set to, ISO included.

- **#27 uses the loader op 0x6F1B3000-0x6F1B37FF together with #119 and #26** (loader8 = loader7 + gate + store; APPLY at 0x6F1B2600). Merge order #119, #26, #27.
- **Route A stub 0x6F1B2200: byte 0x6F1B223B (cmp 6 -> 30), jump at 0x6F1B223F, table 0x6F1B2260 (6 -> 30 B).** Any spec reading the table (FL-08, #17) reads art codes only; the table is runtime-written by the #27 loader.
- **Picture Mode value record 0x6F4A4328, op-52 0x6F461040, element 363, burst entry 0x6F48F80C (count 66 -> 114), dependency imm 0x6F3957B3:** #27 replaces v25's route A menu-data ops and burst op; nobody else may edit them.
- **Option-C blob 0x6F332600 (element 593 / 4003 list pointers):** #27 edits 9 pointers; #28 / #30 / #66 must not move the blob without the same edits.
- **PICTURE MODE codes up to 36:** every spec that draws or tests the Picture Mode code (#17, #65, #49) must accept 7-36.
- **SD write path (#52 screenshot, #95 diagnostic log):** one shared `sd_put(dir, name, buf, bytes)` at 0x6F341D40-0x6F341E3F (256 B; 0x6F341E40-0x6F341FFF held for #95's log code), calling the stock file task with cmd 0x71 (whole-file write, no append). #95 must not write its own request; it rewrites a whole bounded file (two alternating names). Never run on the camera yet (U); first test is `issue-52-live-view-screenshot.md` S0. #52 adds one call to `s0_lv` (the #49 line) and one Fn value, 2172 (needs #28 D10 for a 16th slot and a name text); #35's fallback 0x6F33DC00-0x6F33DFFF is now partly taken by #52 (0x6F33DC00-0x6F33DEFF): #35 uses 0x6F340100-0x6F3403FF instead.

- **Depth of field #47 (SA-10):** no new `ov_user` bit: DoF text is drawn only while #46's DIST bit (bit 5) is on; layout rect {96, 200, 180, 14} next to #46's {8, 200, 84, 14}. Calls #46's `dist_mm` (0x6F336800) and `dist_fmt` (0x6F336805), `0x6F1E0022` (focal length) and settings 0x80CA / 0xC10A read-only. The shared DoF / hyperfocal math module (entry table at 0x6F33E200, used by #73 and #74) is `issue-47-depth-of-field.md`. 0x6F333800-0x6F334097 is v25's burst-rule op (0xFF in stock, not free in v25-based builds).

- **#53 level gauge (read-only tap):** hooks the stock gauge update 0x6F362EF5 (5 B, block-0 0x1D1AD5, only #53). Text widget in the shared s0 / #49 link: code 512 B at 0x6F335400-0x6F3355FF (raises the shared `.text` assert to 0x1400), RAM 0xAF339E80-0xAF339E8F (#52 has 0xAF339E60-7F). **No `ov_user` bit** (#47 took bit 5; the level text follows the stock LEVEL GAUGE row). No setting, element, Fn value or palette entry. Settings 398 / 407 are read, never written (Fn value 398 in #28 / #31 is another id space).

- **(#72) #67 grammar:** #67 says "a 5th field = line rejected"; #72 makes DIST the 5th field. One parser; update #67's reject list and test cases in the merge.
- **(#72) #46 `dist_mm` D6:** the manual branch is `man_dist()` of this spec; INF is 0xFFFF there (not 0xFFFFFFFE). #46's probe should also read 0x601E9918 (stock EXIF reads that cell, section 2).
- **(#72) #70 README wording:** "0x6F338000-0x6F3380FF sub-budget of #67's range, 256 B for #70" reads as a fixed address range; it is a linker-placed budget. #72 uses fixed entry slots 0x6F338080-0x6F3380BF. Reword #70's row.
- **(#72) Fn value 2174 is a stock menu item (INFO SETTING, #51)**: the README / #31 "free 2171-2176" list is wrong for 2174. Free candidates are 2173, 2175, 2176 after a reference scan.
- **(#72) EXIF stub:** one shared stub (#67-#70); #72 adds `exif_dist` to it, no second hook.

- **Aspect codes (#58 4:5, #57 2:1):** codes 1-5, 8, 9 are used (4:3, 3:2, 16:9, 6:6, 5:4, 21:9, XPAN). Only **6 (7:6) and 7 (6:5)** are left and there is no code 10 (the size tables, ratio table and jump tables have 9 rows). #58 claims **code 7** (width class: 4:5 is a pillarbox, one-byte immediates in the chains, no class flip). #57 (2:1, height class, needs the ar1/ar2 class flip) should take **code 6**. #59 (custom aspect) has no code left.
- **Rect record 6 (#58):** the 9-record LCD rect table (0x6F33A230, base ar5p / ar6x / ar6bx) holds stock garbage in records 5 and 6. Any aspect that uses code 6 or 7 must write its own record (code, w, h, x, y) or live view freezes (ar5i). #58 writes record 6 as (7,192,240,64,0); #57 must write record 5 for code 6. Both replace the one 90 B table op: merge by record.
- **Text 538 (GUI 594):** #58 repoints it at a spare 12 B in the XPAN slot (block-1 0x21EFF4). Texts 534 / 535 / 537 are the aspect labels, 536 is #30's.
- **#57 2:1 on code 6 (`issue-57-panoramic-2to1.md`):** height class, so it needs the ar1/ar2 class flip. In place edits of the code 6 blocks (still crop 0x6F5567DD, chains 0x6F56ECE2 / 0x6F56F04E / 0x6F56F9B7, class list byte 0x6F5767DE, AspectFrame jump table entry 0x6F5ADB6C, caps via stub); #58's code 7 blocks are the neighbours and do not overlap. **LV index 6 (#58) must stay width class**, so #57 cannot use the `cmp 7` -> `cmp 6` trick: the two chains 0x6F5331EA and 0x6F53372A get 22 B stubs (0x6F1B4B80, 0x6F1B4B98) and ar6bx ops 225 / 226 are dropped; the other two chains need a one-byte `beq` retarget (0x6F5323A0, 0x6F53247F). Rect record 5 = (6,320,160,0,40) goes in the same 90 B op as #58's record 6: **merge by record**. #57 re-points the same list ops as #58 (ops 193-200, 212-221, 338-339): a merged build has one 9-value list (#57's own lists are at 0x6F33B000, #58's at 0x6F33A300). Text: #57 uses GUI 603 (text 547 "A9", slot 0x21F092) and empties 604; #58 uses 594, so no clash. #57 does not touch code 9 / #59's cells.
- **#59 custom aspect (`issue-59-custom-aspect.md`): no new code; code 9 (XPAN) becomes re-definable from `LOOKS/ASPECT.TXT`** (default stays 65:24). It replaces the five code-9 stub ops at 0x6F1B4B00-0x6F1B4B52 (stubs move to 0x6F33A800; the old range returns to 0xFF, so #57 / #58 may still use 0x6F1B4B60) and rewrites the five code-9 hook ops (0x6F5567F3, 0x6F56ECF4, 0x6F56F062, 0x6F56F9C9, 0x6F54FF1F). At run time it writes about 56 cells of the code-9 row (rect record 8 at 0x6F33A280, LV ratio idx 8 at 0x6F595280, AF / face rows, bars 3207, size rows / lists / sets, tables A-H) and the text-534 pointer (0xAFE91394). **Nobody else may edit the code-9 cells or stubs.** With #59 a fixed 2:1 is also reachable as a file value of code 9; #58 = code 7 and #57 = code 6 stay as decided. If #65's second rect table (0x6F33A290) is built, #59 must also write its record 8. Needs a 4-byte retarget of the loader trampoline `jmp` (0x6F1B3008) on top of #119 / #26 / #27's loader op (their head stays 12 B).


- **(#77) Value records 175 / 271 (HIGH LIMIT / DEFAULT of ISO-AUTO SET) and lists 0x6F49FD24 / 0x6F4A405C:** only #77 edits them, and both must keep one shared list (the HIGH >= DEFAULT routines compare list indices). Fallback range 0x6F332240-0x6F3325FF named by #35 / #27 D12 is now partly claimed (0x6F332240-0x6F3322BF). Fill end 0x6F20B838 (per-mode step C) is #76's hook: one stub chain.
- **(#79) Lookup tail 0x6F3B908D (block-0 0x227C6D, 5 B `88 1c df 80 08`, the common exit of 0x6F3B9042):** #79 writes it (`jmp 0x6F3322C0`; stub `iso_swap`, 37 B: in M with no electronic lens (`u16 0x601E754E == 0`) the aperture function 4 becomes ISO 9). #35 D3 (auto swap for no-contact lenses) and #34 D10 (substitution hook) name the same tail: **one stub, one `jmp`**; later users add their test to #79's stub. #35's M rows (data) and #79 can coexist (the stub acts only on fn == 4). #35's fallback range shrinks again to 0x6F332300-0x6F3325FF.

- **Spot metering at the AF point (#78):** one hook, the call `cd3200f030` at 0x6F55AC9C (block-0 0x3C987C) in the zone builder 0x6F55AC8B; only #78 touches it. Stub 0x6F33DF00-0x6F33DFFF (the tail of #35's old fallback, free since #52 ended at 0x6F33DEFF and #35 moved to 0x6F340100). Same live-view AE engine as #116 (0x6F5631A4), different function: merge as is. Reads settings 0x80A1, 0x3081, 0x84D1, 0x88B2 only; the aspect gate tests code 1 (4:3), so #57 / #58 / #59 need no change.
- **(#80) Still-AE bias function 0x6F55EB50, hook 0x6F55EB69 (block-0 0x3CD749, 6 B `a506c806a53a`):** only #80 writes it (`jmp 0x6F332300`; stub `evm`, 41 B: in M with ISO AUTO and no flash the stock EV-less M branch is replaced by the P/A/S branch, so EV moves ISO). Free range 0x6F332300-0x6F33233F; #35's fallback shrinks to 0x6F332340-0x6F3325FF. Shares no site with #76 (0x6F20B838), #77, #79 (0x6F3B908D), #116 (0x6F5631A4). #116's text "builder stores 1 in ctx+42 in M" is wrong: it stores 0 (`clr d0`, 0x6F20AF2B).

- **Shutter-key poll hook 0x6F354310 (block-0 0x1C2EF0, 7 B) and the release API at 0x6F33B200 (#81):** #81 overrides the physical-state poll for the two shutter events (0x02000100 / 0x02000101) only while its virtual-hold flag is set. #82 (focus bracketing) calls the same four entries and must not write its own hook. Nobody else may hook 0x6F354310. #81 only *posts* key events through 0x6F1C201F (a call, not the shared key stub).


- **#82 shutter release:** use #81's release API (rel_ready/rel_start/rel_busy/rel_abort, 0x6F33B200), which was written after #82's research.

- **Myset id list B (0x6F49F0E2) and its four users 0x6F39B456 / 0x6F39B45D / 0x6F39B53D / 0x6F39B544 (#36 stage 1):** only #36 edits them. B' (231 ids) lives at 0x6F339800. A and C are read-only.
- **Card-file loader and sector buffer (#29, #36 stage 2, #119):** one loader, one 512-B buffer; start-up through the shared hook 0x6F52FB4E.
- **SD write (#52 `sd_put`, #95, #36 stage 2):** #36 stage 2 is a third caller of #52's `sd_put` (0x6F341D40); it writes no request of its own and takes no range in 0x6F33DC00-0x6F33DFFF or 0x6F341D40-0x6F341FFF.

- **Large free region 0x6F5CC830-0x6F625200 (#83 found it; #100 corrected it, V):** it is **not image-loaded**: the seg-B copy ends at 0x6F5CC82C, so nothing from the firmware file lands there. Usable as run-time scratch RAM only, **not** as a home for code or tables.

- **Shared C image (#84):** s0, #49, #50, #51, #17, #42, #53 and the #46/#47 text widgets link as **one** `.text` at 0x6F334200 through `sdk/build.py`; nobody copies `build_s0.py`, `fw.S` or `s0.ld`. The `.text` assert is **0x1E00** (end 0x6F335FFF), not 0x1000/0x1200/0x1400; overflow and read-only data go to 0x6F336200-0x6F3367FF. Stock-function thunks are rows of `sdk/fw_api.toml`, not per-spec `fw.S` lines.
- **`s0_lv` edits (#46, #67, #82, #117, #49):** replaced by registered pre-ticks (`SDK_PRE_TICK`); only the owner tick (`s0_tick` / #49's compositor) keeps its return value. Write no `call _x,[],0` into `entry.S`.
- **RAM window 0xAF339E00-0xAF339E5F is too small for #49 + #42 + #51 (about 140 B):** the shared image also uses 0xAF339E90-0xAF339FBF. Fixed bytes quoted in #49/#50/#51/#42 (0xAF339E02, E10-E5F) become linker symbols; #52 (0xAF339E60-7F), #53's 16 B and #46 (0xAF339FC0-FF) stay where they are.



- **Decided by #87 (key/dial event contract):** Fn gestures (#31/#32/#33) sense at DOWN 0x6F3B7938 and UP 0x6F3B7A67 in one `gest` module; the key-post tap 0x6F1C201F is observer-only and written once, by #87. #32's own tap design is superseded. #87's RAM 0xAF33E7F0-0xAF33E7FF lies inside #32's 0xAF33E7C0-0xAF33E7FF: resolve when gest is built (one owner).
- **E-P2 body tables (#85, `issue-85-body-adapters.md`):** every address in this README and in the other specs is an **E-P1** address; none of the claimed ranges below exists as free space on the E-P2 (the pocket 0x6F330F60-0x6F341FFF is stock code there). A spec that wants to run on the E-P2 adds its rows to `bodies/e-p2/adapter.toml` (function, hook, data, id, region), not a second copy of its ops. Ids are renumbered on the E-P2 (Fn values and items +1 from about 129, +2 from about 270, element ids +96 in the sampled list): never copy an id. #85 claims E-P2 ranges only (row below) and no E-P1 byte. Hook 0x6F52FB4E has no accepted E-P2 counterpart yet (0x6F559FF4 or 0x6F55A037).

- **One SD contract (#88):** `sd_get` / `sd_put` / `SD_BUF` / job table are the only code allowed to send file-task cmd 0x72, 0x71 or 0x67. #119, #26, #27, #36 stage 2, #29, #30, #59, #67-#73, #81, #52 and #95 call them; none builds its own 48-byte request, buffer, mount gate or trampoline retarget. **#52's `sd_put` signature changes to the request block** (D1); entry stays 0x6F341D40.
- **`SD_BUF` 0x6F1B7000-0x6F1B7FFF** is shared by every reader and by export writes (content undefined after any call, mov task only). #36's 0x6F339C00-0x6F339DFF, #59's 0xAF33A600-0xAF33A7FF and #67's 0xAF339000-0xAF33944F are released.
- **#59's retarget of the loader trampoline 0x6F1B3008 is dropped**; #26's FLAG / CNT mount watch and #67's "second mounted pass" move into the job table and `sd_idle`.
- **Make-directory exists (cmd 0x67, dir-layer op 5, V):** #52 D4 and #36 D6 ("no mkdir known") are superseded; writes use `SD_MKDIR`. Reads never create folders.
- **#95 moves** to code 0x6F336E00-0x6F336FFF and ring 0x6F337600-0x6F337DFF; the 0x6F341E40-0x6F341FFF reserve is released to this module.

- **Pipeline seam 0x6F56F9F0 (block-0 0x3DE5D0, 7 B `dd 0adfc7fff048`, the stock vignette apply call):** only #90 writes it (`call PIPE`). #25 stage B / #113 (sites S 0x6F56F89A, G 0x6F56FB15), #65 (crop chains) and AP-01..AP-07 feed it and never hook it. AP-01..AP-07 add a stage function, a bit in the `avail` mask and a record layout (`issue-90-image-pipeline-api.md` 3.4, 3.6).
- **PX per-slot table 0x6F1B2C00 (6 x 32 B), header 0x6F1B2CC0, STAB 0x6F1B2CD0, `busy` 0xAF1B2CC4:** the one place for per-slot data of new stages. Image bytes 0. #119 loader7 / #27 APPLY fill rows through non-zero pointers to both aliases; #27 APPLY and #26 must test `busy`.
- **Buffered-path routing:** the slot record enable word (0x6F1B3A00 + 192 s) is the only routing flag; a look with a PX stage and no vignette sets it with a flat table (R0). VH 0x6F1B3EC0 and its five `dd` callers (0x6F3D2650, 0x6F3DFB16, 0x6F57212E, 0x6F5725BD, 0x6F576647) stay as in v25.
- **Scratch rule:** no stage uses 0xA33E4A60 (vignette map, glow and grain scratch) without calling 0x6F56F429 afterwards; scratch comes from the stock heap 0x6F2001A6 / 0x6F200224.
- **#27 D12 fallback 0x6F1B2C00-0x6F1B2FFF is taken by #90.** #27 keeps its data at 0x6F4BF000 (D12 there).
- **LV has no software stage** (#25 L10, #90 L1): no spec adds a CPU pass to LV.

- **Decided (2026-12-08, #91): one EXIF hook, the serialiser entry 0x6F567151 (FL-08's).** #68's call-site hook (0x6F218F72) is withdrawn; #67 op 3 / stub 0x6F338100, #69's hook + stub, #70 `exif_fno`, #72 `exif_dist` are replaced by writers W1-W4 of `xf` (`issue-91-shared-exif-api.md`). FNumber denominator is 10 (#70 D2), as the stock filler writes (0x6F1BC10A).
- **ctx fields written by `exif`:** 1384 (FL-08 only), 2256, 2264, 2564, 9344. Nobody else writes them. 2244 = 256 is the capture gate: never overwrite it. Aspect 5538-5547 stays stock-written.

- **Element ids 3884-3934 are not free** (table 0x6F4619BA reads them); text 456 is MONOTONE; setting 265 is read by code; Fn 2174 is stock INFO SETTING. Specs that list them (#27, #28, #50, #51, #66, #35) are corrected by `issue-89-menu-contract.md` section 5.
- **Element table is full (4,708 ids, no free slot, data follows at 0x6F45F39C).** Every feature that needs a new element id asks #89 for one in 4708-4807 after stage 0; until then only the dormant ids of section 4.2.
- **Seg A tail above 0x6F4BE850** is shared by #27, #35, #83 and #89: one camera step (M0, D1) answers all.

- **#95 diagnostic log (`issue-95-diagnostic-log.md`):** client of #88 (`sd_put`, `sd_idle`, job J7); no request, buffer or mount gate of its own. Ring 0x6F337600-0x6F337DF7 (255 x 8 B, single writer = mov task), mailbox 0x6F337DF8-0x6F337DFF (stage B), code 0x6F336E00-0x6F336FFF (`log_ev` fixed entry 0x6F336E00), state 0xAF339E7A-0xAF339E7F (all 6 B used). **#88 4.7 changes:** 8-B records, one file per boot (alternating A / B), `LOG/` opt-in (no `SD_MKDIR` by default), `log_ev` is the build flag `-DFEAT_LOG`.
- **Event codes:** 0x01-0x07 (module), 0x10-0x11 (kernel tap), 0x30-0x3F #90, 0x40-0x4F #91, 0x50-0x5F #87 are reserved; a feature that wants to log calls `log_ev(code, arg)` with numeric data only.
- **Stage B kernel taps:** printf entry 0x6F1A0BC9 (block-0 0xF7A9, 5 B) and Kernel Stop 0x6F1A0DA3 (block-0 0xF983, 6 B) are written only by `e-p1-v26-logk`; nobody else hooks them. Kernel code the updater runs: owner decision D3 first.
- **`fw_fat_now` (0x6F22B019, frame `[a2],24`, pointer in the first stack argument)** is one `fw_api.toml` row shared with #52.

- **Feature configuration store (#92):** the one persistent home for built-in feature preferences is **tag 0x85D4, indices 4936-4999** (two 128-B slots, CRC-32, `cfg_get` / `cfg_set`, 0x6F336400-0x6F3365FF). No spec takes another index of 4310-4999 and none writes a stock setting for its own preference. #49 D2, #50 D1 (P1), #67 D1, #77 D4 and #17 D2 point here.
- **Settings 265 (tag 0x9A31) and 279 (tag 0x9B11) are not free (V):** stock reads 265 at 0x6F386080 / 0x6F386156 / 0x6F3863C8 (guards of functions at 0x6F38607D, 0x6F386151, 0x6F3863C3) and tag 0x9B11 at 0x6F2055F8, 0x6F20AE88, 0x6F218718. #50 P1 and the "dormant ids 265 / 279" notes in #77 and #49 are superseded.
- **ALL RESET 0x6F38D4DC (call at 0x6F38D507, block-0 0x1FC0E7, 7 B):** only #92 stage `cfgr` hooks it.
- **Power-off save:** stock saves the MODE device (settings, tag 0x85D4 included) in the handlers 0x6F28F7AF and 0x6F565150; nobody else hooks them.
- **Settings 265 and 279 are read by stock code (#92, V):** 265 at 0x6F386080/0x6F386156/0x6F3863C8, 279 at 0x6F2055F8/0x6F20AE88/0x6F218718. #50 P1 and the 265/279 notes in #49/#77 must not use them as free storage; use the #92 config store instead.

- **Start-up stub 0x6F1B1A00 (block-0 0x205E0) is written by every part** (fl08, sa-*, ar6bx: the same 18 B; s0: 23 B). #96's rule: identical in all selected parts, or exactly one `take` part. A new spec that writes it differently must be declared `take` in `bodies/e-p1/features.json` and must not be combined with another `take`.
- **Byte-clean is not compatible (rc1):** s0 + zebra merge without a byte conflict and still break ZEBRA outside MF + peaking. Every spec that owns a shared resource (overlay plane, key hooks, EXIF hook) states its behavioural conflicts so they go into the catalogue's `conflicts`. The README clash index is the source for them until #96 exists.
- **Shipped 2.6 parts are missing from "Claimed free space":** fl08 (0x6F33A000-0x6F33A097), sa-both2 (0x6F32E400-0x6F32FF6C, 0x6F33B800-0x6F33BF8C, 0x6F1B5F00-0x6F1B6131), ar6bx (0x6F1B4B00-0x6F1B4B52, 0x6F33A100-0x6F33A28A, 0x6F344950-0x6F344AC4). No overlap with a claimed row was found (manual); #96's `--derive` and `--lint` make it a check.
- **Variants that replace a part (D9):** #91 `exif` replaces fl08's hook; #89's builds start from sa-both2; #90 and the SDK parts add stages. The catalogue models each as a slot variant plus `requires`, never as two parts that both write the same hook.
- **Build name clash fixed:** #92 owns `e-p1-v26-cfg`/`cfg0`/`cfgr`; #96's sample build is renamed `e-p1-v26-kit`.

- **Host harness (#97, `issue-97-emulator-harness.md`):** host-only, no camera byte, no claimed range. Its scratch RAM (0x60200000-0x6031FFFF and alias) is an emulator address and is **not** camera free space; no spec may cite it. Fixtures live in `emulator/ep1/cases/`; per-spec "simulator" and "emulator" test lists (#86-#88, #90, #91, #95, #87) should use `emulator/ep1/` for runs of the real stock routine and `mn10300-elf-run` (#84) for new C / asm. Fakes of stock functions use the 7-byte `dd` call form only; a spec that hooks a stock call through another form says so.

- **Grain blend weights (#98, AP-01):** the still sites 0x6F56FAB0 (block-0 0x3DE690, 11 B) and the LV site 0x6F534D2F (0x3A390F, 6 B) are written only by #98 (stubs at 0x6F1B2F80 / 0x6F1B2FA6). #99 (grain size) extends the same stub, no second hook. #25 L8 is answered by `issue-98-grain-amount.md`; #25 D8 sends the grain field to #98.
- **`GRN` table 0x6F1B2CF0-0x6F1B2CFB (6 x `{u8 amount, u8 size}`, image bytes 0, read through 0xAF1B2CF0):** inside #90's 0x6F1B2C00-0x6F1B2FFF block, in the gap between STAB (ends 0x6F1B2CEF) and PIPE (0x6F1B2D00). #90 must keep it free; #119 `grain_h` and #27 `APPLY` / #26 write it (0 when the look has no grain section); Part 2 (stage 6) reads it.
- **#98 stub range 0x6F1B2F80-0x6F1B2FFF (128 B, 71 used; probe 112 B)** inside #90's canary region (0x6F1B2E00-0x6F1B2FFF): the canary must stay below 0x6F1B2F80.
- **Grain section is read by the E-P1 loader only for amount** (`size` stored, ignored until #99). The section type id is U (#119 D0).

- **Halation stage (#100, AP-03):** stage id 1 (HALA) of #90's pipeline; no hook of its own. The record is **`[amount, red, from]`** (PENluts export), not #90 3.6's `{threshold, radius, strength, r, g, b}`. `avail` bit 1, `STAB[1]` 0x6F1B2CD4, PX stage-1 pointers (row + 8) are edited only by `e-p1-v26-hala` / `halap`, derived from `e-p1-v26-pipe`.
- **`HALR` 0x6F1B6D00-0x6F1B6D1F (6 x `{u8 amount, u8 red, u8 from, u8 radius}`, image bytes 0, both aliases):** written by #119 `hala_h`, #27 `APPLY`, #26; read by the stage. Gap 0x6F1B6CF1-0x6F1B6EFF otherwise free (527 B).
- **0x6F33F800-0x6F33FDFF is taken out of #29's step-8 menu-row budget (0x6F33F000-0x6F33FFFF, "not in v1").** #29 v1 code ends 0x6F33EEFF.
- **0x6F5CC830-0x6F625200 is not a code home:** the seg-B copy ends at 0x6F5CC82C (#83 2.1), so image bytes there never reach RAM. It is scratch only (#90 D4 "record-body RAM" must not put code or initialised data there).
- **Stage order:** halation (1) before grain (6). Both inherit #90 R0 (a slot with a PX stage takes the buffered path with a flat vignette), so a look with halation and grain pays that flat apply once.

- **CHROME stage (#101, AP-04):** stage id 5 of #90's pipeline; no hook of its own. The record is **`{u8 deepen, 0, 0, 0}`** (PENluts export `deepen` 0-100), replacing #90 3.6's `{strength, knee, axis mask}` sketch. `avail` bit 5, `STAB[5]` 0x6F1B2CE4, PX stage-5 pointers (row + 24) 0x6F1B2C18 + 32 s are edited only by `e-p1-v26-chrome` / `chromep`, derived from `e-p1-v26-pipe`.
- **`DEEP` 0x6F1B6D20-0x6F1B6D37 (6 x `{u8 deepen, 0, 0, 0}`, image bytes 0, both aliases):** written by #119 `deepen_h`, #27 `APPLY`, #26; read by the stage. Same gap as #100's `HALR` (0x6F1B6D00-0x6F1B6D1F); 0x6F1B6D38-0x6F1B6EFF stays free.
- **Table `T` 0x6F1B9000-0x6F1B9EFF (3,840 B, read-only image bytes):** 0x6F1B9F1C is a stock variable (one literal reference at 0x6F36C5EB); nobody may take 0x6F1B9F00-0x6F1B9FFF.
- **0x6F33FE00-0x6F33FFBF is taken out of #29's step-8 budget** (after #100's 0x6F33F800-0x6F33FDFF); #29's RAM 0xAF33FFC0-0xAF33FFFF is untouched.
- **The buffer layout of the still is Y0 Cb Y1 Cr; live view is Y0 Y1 Cb Cr.** A stage reads the still buffer only through #90's struct; never reuse peaking / zebra code on it.
- **#100 D11 and #101 D6 are the same question** (colour space and luma range of the buffer): one camera answer (K2 / H6).

## Claimed free space (one line per spec, add yours)

| Range | Spec |
|---|---|
| 0x6F33A300-0x6F33A47F (312 B: value list, strip lists, element 2773), optional stub 0x6F1B4B60-0x6F1B4B7F, block-1 text 0x21EFF4-0x21EFFF, no RAM | #58 4:5 aspect (code 7) |
| 0x6F33D000-0x6F33DBFF, RAM 0xAF33D7C0-0xAF33D7FF | #117 lens ring |
| 0x6F336000 (512 B) | #48 loupe |
| 0x6F332B00-0x6F3331FF | #66 aspect Fn (GATE') |
| 0x6F1B3000-0x6F1B37FF, 0x6F1B3990-39FF, RAM 0xAF1B7000-7FFF | #119 LUT loader |
| 0x6F33A230-0x6F33A289 (ar5p, pinned), 0x6F33A290+ | aspect rect table / #65 |
| 0x6F338000-0x6F3397FF, RAM table 0xAF339500 | #67 lens profiles |
| 0x6F3310C0-0x6F3313FF | #76 min shutter (next to the Fn list 0x6F330F60: check the Fn list end) |
| 0x6F331400-0x6F3317FF (1,024 B, about 450 used) | #28 shared Fn builder (value list, picker / row lists, FNTAB, DISP, `fn_act`). Also frees v25's Fn data 0x6F330F60-0x6F331087 and 0x6F334160-0x6F3341CF; 0x6F331800-0x6F3325FF stays unclaimed |
| 0x6F33E000-0x6F33E0FF (256 B, 70 B used) | #69 manual focal length (could live inside #67's range instead) |
| 0x6F33E100-0x6F33E1FF | #68 manual lens name |
| 0x6F333500-0x6F3336FF (512 B), 0x6F338040 + about 150 B inside #67's `.text`, RAM 0xAF339444 (2 B) | #71 Fn lens selection (leaves 0x6F333200-0x6F3334FF for #50 / #51 / #28) |
| 0x6F33E400-0x6F33E7FF (code up to 0x6F33E7BF, RAM state 0xAF33E7C0-0xAF33E7FF) | #32 long press |
| 0x6F33E800-0x6F33FFFF (6,144 B; code 0x6F33E800-0x6F33EEFF, spare for rows to 0x6F33FFFF), RAM 0xAF33FFC0-0xAF33FFFF if needed | #29 extra buttons |
| 0x6F331800-0x6F331FFF (2,048 B: RECs 0x6F331800, code 0x6F331840-0x6F331977, panel tables 0x6F331980-0x6F331CFF, element 601 data 0x6F331E00) | #30 quick panel |
| 0x6F332000-0x6F3321FF (512 B, only if a longer Fn value list is needed) | #31 single press (native Fn values; no code) |
| 0x6F1B3921-0x6F1B3923 (3 B, RAM bytes), loader op growth inside 0x6F1B3000-0x6F1B37FF, 0x6F332200-0x6F33223F (64 B, Fn handler, option B), Fn value 2171 | #26 reload looks |
| 0x6F1B2300-0x6F1B25FF (code 0x6F1B2300-0x6F1B23FF, 118 B used; data 0x6F1B2500-0x6F1B25BF, 136 B used; 0x6F1B2400-0x6F1B24FF held for the stage-B ART 5 sharpness stub) | #25 ART slot limits |
| 0x6F340000-0x6F3400FF (256 B, 50 B used), no RAM | #116 ART live-view EV (`ev_lv`, hook 0x6F5631A4) |
| 0x6F340400-0x6F3407FF (code to 0x6F3406FF, RAM 0xAF3407C0-0xAF3407FF) | #33 double press (dropped if merged into #32's module, D2) |
| 0x6F340800-0x6F340BFF (code and data to 0x6F340BBF, RAM 0xAF340BC0-0xAF340BFF) | #34 button and dial combinations |
| 0x6F1B2260-0x6F1B227D, 0x6F1B2600-0x6F1B2BFF | #27 more film looks (art table, APPLY / STUB2) |
| 0x6F346660-0x6F349FDF, 0x6F340C00-0x6F341D3F, 0x6F1B4C00-0x6F1B577F (look store, accessed uncached) | #27 more film looks |
| 0x6F33C800-0x6F33CFFF (names, ids, state) | #27 more film looks |
| 0x6F4BF000-0x6F4C6FFF (about 12 KB used, read-only menu data) | #27 more film looks |
| 0x6F1B5F00-0x6F1B61BF (body grows 561 B -> at most 705 B, in place; no RAM, shadow limit is a stack local; palette entries 0x6025D1E0 and 0x6025D1E8) | #45 highlight and shadow warnings (adds to #10 and #41 in a merged `sa.S`) |
| 0x6F4C7000-0x6F4C7FFF (3,456 B used at K = 3: rows, lists, pairs; read-only data; fallback per mode 0x6F33DC00-0x6F33DFFF / 0x6F340100-0x6F3403FF) | #35 dial assignments (data only) |
| 0x6F33DC00-0x6F33DEFF (768 B code), 0x6F341D40-0x6F341E3F (256 B, shared `sd_put`), RAM 0xAF339E60-0xAF339E7F (16 B used) | #52 live-view screenshot (and #95 uses `sd_put`; 0x6F341E40-0x6F341FFF held for #95) |
| 0x6F336800-0x6F336BFF, RAM 0xAF339FC0-0xAF339FFF (optional) | #46 focus distance (shared distance function for #47/#73/#74) |
| 0x6F33E200-0x6F33E3FF (512 B, about 340 B used; no RAM) | #47 depth of field (shared DoF / hyperfocal math for #73, #74) |
| 0x6F335400-0x6F3355FF (512 B, inside the shared s0 / #49 link; standalone diag build: s0 link after 0x6F33454B), RAM 0xAF339E80-0xAF339E8F (16 B) | #53 level gauge readout (hook 0x6F362EF5) |
| 0x6F338080-0x6F3380BF (entries, 64 B), about 190-380 B inside #67's `.text`, RAM 0xAF339448-0xAF33944F (stage B, 8 B); no other range | #72 manual focus distance |
| 0x6F337000-0x6F3371FF (512 B) | #74 hyperfocal widget (calls #47's hyper_calc / coc_um) |
| 0x6F33A500-0x6F33AFFF (PM 0x6F33A500-0x6F33A50F, stubs and `AR` code from 0x6F33A800 about 2 KB; RAM 0xAF33A5C0-0xAF33A7FF: label buffer, flag 0xAF33A5F0, 512 B file buffer) | #59 custom aspect (code 9 re-definable from `LOOKS/ASPECT.TXT`) |
| 0x6F332240-0x6F3322BF (128 B, 102 used: HIGH / DEFAULT list 34 B at 0x6F332240, display table 68 B at 0x6F332264; read-only data, no RAM). #35's fallback shrinks to 0x6F3322C0-0x6F3325FF | #77 Auto ISO ISO 100 floor (`e-p1-v26-isolim`) |
| 0x6F33B000-0x6F33B0FF (256 B, 144 used: value list, 4 strip / icon lists), 0x6F1B4B80-0x6F1B4BCF (80 B, 70 used: two LV chain stubs and the playback cap stub) | #57 panoramic 2:1 (aspect code 6) |
| 0x6F3322C0-0x6F3322FF (64 B, 37 used: `iso_swap` stub; no RAM), 5 B patch at 0x6F3B908D | #79 ISO on a dial in M |
| 0x6F33DF00-0x6F33DFFF (256 B, 153 B used: stub 133 B + 20 B key table; no RAM; hook 0x6F55AC9C) | #78 spot metering at the AF point |
| 0x6F332300-0x6F33233F (64 B, 41 used: `evm` stub; no RAM), 6 B patch at 0x6F55EB69 | #80 EV in M with Auto ISO (`e-p1-v26-evm`) |
| 0x6F33B200-0x6F33B7FF (1,536 B: code to 0x6F33B7BF, about 600 used; RAM state 0xAF33B7C0-0xAF33B7FF; hook 0x6F354310, 7 B, shutter-key state poll) | #81 interval shooting (release API `rel_ready / rel_start / rel_busy / rel_abort`, reused by #82) |

| 0x6F337200-0x6F3375BF, RAM 0xAF3375C0-0xAF3375FF | #82 focus bracketing (lens drive 0x6F264409 / 0x6F264486 / 0x6F264503) |
| 0x6F339800-0x6F339DFF (1,536 B: stage 1 list 0x6F339800-0x6F3399CD; stage 2 code 0x6F339800-0x6F339BFF and 512-B sector buffer 0x6F339C00-0x6F339DFF, RAM alias 0xAF339C00; the two stages are separate builds) | #36 control profiles (stage 1, stage 2) |
| 0x6F334200-0x6F335FFF (7,680 B, the shared C image; #53's 0x6F335400-0x6F3355FF is inside it), 0x6F336200-0x6F3367FF (1,536 B, `core_cold`), RAM 0xAF339E00-0xAF339E5F and 0xAF339E90-0xAF339FBF (linker-placed) | #84 shared C build layer (`e-p1-v26-sdk0`; used by #17, #42, #49, #50, #51, #53, #46/#47 widgets) |

| 0x6F334300-0x6F33437F (API thunk table, inside the shared s0/#49 link 0x6F334200-0x6F335FFF), RAM 0xAF339EC0-0xAF339F3F; ov_user widened to u16 at 0xAF339E02 | #86 overlay API contract |
| 0x6F336C00-0x6F336DFF, RAM 0xAF33E7F0-0xAF33E7FF (see clash note) | #87 key/dial event contract |
| **E-P2 image only (not an E-P1 range):** 0x6F1B4000-0x6F1B41FF (512 B stubs), 0x6F340400-0x6F3421FF (7,680 B shared C image), 0x6F342200-0x6F3427FF (1,536 B cold), RAM 0xAF342C00-0xAF342CFF; no E-P1 byte | #85 body adapters (`e-p2-v26-s0`) |
| 0x6F341D40-0x6F341FFF (704 B, `sdio` unit: `sd_put` 0x6F341D40, `sd_get` 0x6F341D48; replaces #52's 0x6F341D40-0x6F341E3F and #95's 0x6F341E40-0x6F341FFF reserve), 0x6F336200-0x6F3363FF (512 B inside #84 `core_cold`: scheduler, job table, canary), RAM 0xAF339E70-0xAF339E7F (16 B, carved from #52's 0xAF339E60-0xAF339E7F), `SD_BUF` 0x6F1B7000-0x6F1B7FFF (4,096 B, shared, was #119's) | #88 shared SD contract (`e-p1-v26-sdio`, `e-p1-v26-sdiow`) |
| 0x6F336E00-0x6F336FFF (512 B code), 0x6F337600-0x6F337DFF (2,048 B ring, RAM through 0xAF alias), state 0xAF339E7A-0xAF339E7F | #95 diagnostic log (proposed, no spec yet) |
| 0x6F1B2C00-0x6F1B2FFF (1,024 B: PX 0x6F1B2C00-0x6F1B2CBF, header 0x6F1B2CC0-CF, STAB 0x6F1B2CD0-EF, PIPE 0x6F1B2D00-FF about 110 B used, canary 0x6F1B2E00-0x6F1B2FFF about 120 B used; RAM `busy` 0xAF1B2CC4; hook 0x6F56F9F0, 7 B) | #90 shared image pipeline contract (`e-p1-v26-pipe`, `e-p1-v26-pipec`) |
| 0x6F33E000-0x6F33E0FF (256 B, 172 used: `xf`), 0x6F33E100-0x6F33E19F held reserve; replaces #69's 0x6F33E000-0x6F33E0FF and #68's 0x6F33E100-0x6F33E19F (#68 keeps 0x6F33E1A0-0x6F33E1FF) | #91 shared EXIF stub (`e-p1-v26-exif`, `e-p1-v26-exiffix`) |
| 0x6F4C9000-0x6F4CFFFF (28,672 B: element pointer table 0x6F4C9000-0x6F4CDFFF, op-52 copy 0x6F4CE000-0x6F4CE9FF, item table copy 0x6F4CEA00-0x6F4CEDFF, new elements 0x6F4CEE00-0x6F4CFFFF); reserve 0x6F4D0000-0x6F4DFFFF; no code, no RAM; data cells 0x6F3ECA80 and 0x6F3ECA84 patched; imm32 at 0x6F3633D8, 0x6F365C6B, 0x6F365C99, imm8 at 0x6F3633F3 | #89 menu contract |
| 0x6F336E00-0x6F336FFF (512 B code, `log_ev` at 0x6F336E00), 0x6F337600-0x6F337DF7 (2,040 B ring, RAM through 0xAF alias), 0x6F337DF8-0x6F337DFF (8 B mailbox, stage B), RAM 0xAF339E7A-0xAF339E7F (6 B, #88's spare); **stage B only:** 0x6F337E00-0x6F337FFF (512 B stubs), kernel sites 0x6F1A0BC9 (5 B) and 0x6F1A0DA3 (6 B) | #95 diagnostic log (`e-p1-v26-log`, `e-p1-v26-logk`) |
| 0x6F336400-0x6F3366FF (768 B: `cfg` unit <= 512 B at 0x6F336400-0x6F3365FF; `cfgr` stub and `cfg_commit` reserve 0x6F336600-0x6F3366FF), RAM 8 B linker-placed in `data_b`, **stock array tag 0x85D4 indices 4936-4999** (no image bytes), 7 B patch at 0x6F38D507 (`cfgr`) | #92 configuration persistence (`e-p1-v26-cfg0`, `e-p1-v26-cfg`, `e-p1-v26-cfgr`) |
| 0x6F1B2CF0-0x6F1B2CFB (12 B, GRN, RAM through 0xAF1B2CF0), 0x6F1B2F80-0x6F1B2FFF (128 B, 71 used; probe 112 B: stubs `gr_still`, `gr_lv`); patch sites 0x6F56FAB0 (11 B) and 0x6F534D2F (6 B); no element, setting, Fn value or palette entry | #98 grain amount (`e-p1-v26-grainp`, `e-p1-v26-grain`) |
| 0x6F33F800-0x6F33FDFF (1,536 B budget, about 1.0-1.3 KB used: `hala_stage`; no RAM; heap scratch up to 192,280 B per shot, freed), 0x6F1B6D00-0x6F1B6D1F (32 B, `HALR`, RAM through 0xAF1B6D00); edits to #90's `avail` 0x6F1B2CC2, `STAB[1]` 0x6F1B2CD4 and PX stage-1 pointers 0x6F1B2C08 + 32 s; no hook, element, setting, Fn value or palette entry | #100 halation (`e-p1-v26-halap`, `e-p1-v26-hala`) |
| 0x6F33FE00-0x6F33FFBF (448 B, 347 used: `chrome`; no RAM), 0x6F1B9000-0x6F1B9EFF (3,840 B read-only table `T`), 0x6F1B6D20-0x6F1B6D37 (24 B, `DEEP`, RAM through 0xAF1B6D20); edits to #90's `avail` 0x6F1B2CC2, `STAB[5]` 0x6F1B2CE4 and PX stage-5 pointers 0x6F1B2C18 + 32 s; no hook, element, setting, Fn value or palette entry | #101 Colour Chrome-style deepen (`e-p1-v26-chromep`, `e-p1-v26-chrome`) |
