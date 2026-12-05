# E-P1: block sequential drive in P/A/S/M with a film look (Picture Mode 7–12): static study, fw 1.4 (2026-12-05)

Scope: stock block 0 (`p1.bin`, runtime 0x6F191420 + offset). Read-only: nothing built, flashed or committed.
Labels: **V** verified from bytes or disassembly, **I** inferred, **U** unknown.
Builder + check: `$SCRATCH/ep1-burst/burst_block.py` (asserts every stock byte and the 0xFF range, prints the edit
list, and runs a Python model of the rule engine on the patched image; `python3 -I burst_block.py [block0.bin]
[--pm=8,11,12] [--write]`). Rule dumper: `$SCRATCH/ep1-burst/rules.py [item…]`.
`$SCRATCH` = `/private/tmp/claude-501/-Users-ilia-Source-shuttertime-marketing/5869423d-1ecb-4f20-98bf-3f8149e0a18a/scratchpad`.
The new-data bytes are at the end of this note, in case the scratch folder is cleared.

## Short answer

1. **There is no ART test in the drive UI or in the capture code.** The block is data in the camera's generic
   **settings rule engine** (0x6F3969A4, table 0x6F48F7E0). Drive is the composite item **2053**. Its rule list has
   48 rules, and rules 0–2 / 22–24 say: *dial group SCN/ART (setting 168 == 1) and runtime mode (setting 35, prm
   0xC011) == 69, 73 or 74* → sequential maps to single. The same rules grey the value in the menu pop-up, the Live
   Control strip and the drive stepping, and they **rewrite the stored drive** when they are applied. Capture just
   reads the stored sequential flag (setting 50, prm 0x8391) at 0x6F218536 (V).
2. **Stock ART blocks sequential only for SOFT FOCUS (69), PIN HOLE (73) and GRAINY (74)** (V, table). POP ART,
   PALE&LIGHT and LIGHT TONE have no rule, so sequential stays selectable there. This matches rc2's "ART1 vignette
   burst worked" note. The "camera fact" was presumably seen with one of 69/73/74 (check: ART1 → drive menu).
3. **Smallest edit: data only plus 3 immediate bytes, with no new code and no getter redirect.**
   (a) Copy the 2053 rule list to free space and insert 12 rules *[168 == 0, 65 == 0, 261 == a, 174 == pm]* for
   pm 7–12 and anti-shock a = 0/1. They reuse ART rule 0's and 22's maps, so they behave exactly like ART.
   (b) Add **174 → 2053** to the setting dependency table, so that choosing a film look re-applies the drive rules
   at once (Q3). That table has a hard-coded count of 46 in code, so it is copied and grown to 47.
   In total: **1,912 B of new data at 0x6F333800 and 5 stock fields (12 bytes)**. The exposure and mode UI is not
   touched, because nothing that reads 35/37/0xC011 changes.
4. **Q3:** in stock, a Picture Mode change never re-evaluates the drive rules (174 has no dependency entry, V). A
   stored sequential would survive until the next mode-dial turn. With edit (b), picking a film look forces
   sequential → single (anti-shock sequential → anti-shock single) at once, like Soft Focus does in ART.
   **Difference from the ART dial (I):** turning to ART loads a separate settings bank and presets drive = single.
   Coming back to P restores P's own drive. Our rule rewrites P/A/S/M's own drive, so going back to a stock
   picture mode leaves it at single.

## Q1. Where sequential is blocked in ART

### The drive item (V)

| What | Where | Content |
|---|---|---|
| Item | 2053 (menu row "{443}/{327}", shooting menu 2; Live Control row 3; SCP screen 23) | composite, value list record 0x6F4A40A8 (8 × 64-B records at 0x6F49FFA4) |
| Components | composite table 0x6F47AC40 (34-B records, 44; found by 0x6F3953C6) | 2053 → settings **50** (prm 0x8391, sequential 0/1), 68 (0x85B1), 262 (0x9A01), 0 (0x8081, self-timer), 124 (0x8E61, timer s: 2/12), 125 (0x8E71), 260 (0x99E1, anti-shock) |
| Values | records 0x6F49FFA4 | single, sequential, timer 12 s, timer 2 s, and the anti-shock variants of all four |
| Rule-engine codes | rule maps | 0 single, 1 sequential, 4/5 timers, 12 anti-shock single, 13 anti-shock sequential, 16/17 anti-shock timers |
| Row predicates (menu grey) | table 0x6F3E7DA8 `{u32 n, u32 item, ptr}`, 2053 → [4, 11, 62] (0x6F3E7E98) | pred 4 = 0x6F35D9D0 → engine mode 2 (grey the whole row only if every value maps to one); 11 = mode 35 == 14; 62 = 0x6F35E7AA |

### The rule engine (V)

- Table **0x6F48F7E0**, 52 × 20 B `{u16 item, u16 alt, ptr rules, u16 n, u16 0, ptr getter, ptr setter}`. Read by
  0x6F396DE5/0x6F396E0F (a hashed index at RAM 0x60241918 is built at start-up). Entry 2 (**0x6F48F808**) =
  `{2053, 2000, 0x6F47D418, 48}`.
- Rule `{ptr conds, u16 n, 0, ptr map, u16 n, 0}` (16 B). Cond `{u16 item, u16 value, ptr getter}` (8 B). Map
  `{u16 from, u16 to}`. The first rule whose conditions all hold is the one that is used. Condition values come from
  **0x6F34CA1E(item)** (the raw setting value; it ends in 0x6F34CEEE → 0x6F1C0401), from the cond's own getter if one
  is set, or, in pass 2, from the shadow array at RAM 0x60241C44 (0x6F39AFB8). Pseudo-items 2066/2035/2211/2233–2236
  are computed inline (0x6F396A7B…).
- **0x6F396D4D(item, mode, value)**: mode 1 = apply. The current code (0x6F394668) is mapped and written back
  (0x6F39476C), then the same is done on the shadow copy (0x6F396DB2, pass 2: 0x6F394D5C/0x6F394ED0). Mode 0 =
  query one value: it returns 256 (disabled) if the value is not a "to" of the matching rule. Mode 2 = row check.
  It has about 170 callers. The relevant ones:
  - Live Control strip enable 0x6F376AAD (mode 0, per value), used by WB/ISO/drive strips (live-control.md).
  - Value stepping 0x6F394534/0x6F39453C and the 0x6F3943xx–0x6F3946xx family (I: menu pop-up and LC left/right
    skip disabled values).
  - Row predicate 0x6F35D9E1 / 0x6F35D7A8.
  - Apply-all 0x6F396D90 (all 52 items, mode 1). It is called from the mode-dial handler (0x6F396FDB, after 37/35 are
    written), 0x6F396589, 0x6F39669B (0x6F396696 has 5 callers, I: restore paths), 0x6F3D3335 and 0x6F3D6E7D.
  - Dependency propagation **0x6F39564E** (below).

### The 2053 rules (V; `rules.py 2053`)

| Rules | Conditions | Map (from>to) | Meaning |
|---|---|---|---|
| 0–2 | 168==1, 35==69 / 73 / 74, 261==0, 65==0 | 0>0 **1>0** 4>4 5>5 17>5 16>4 **13>0** 12>0 (map 0x6F47D338) | SOFT FOCUS, PIN HOLE, GRAINY: no sequential |
| 3–18 | 168==1, 35 == scenes 11,17,12,18,20,21,9,67,40,46,23,26,31,41,49,14, … | same | scenes without sequential |
| 19–21 | 168==1, 35 == 47 / 8 / 29 | 0>1 1>1 … | scenes that force sequential |
| 22–43 | the same with 261==1 (anti-shock on) | 0x6F47D378: 1>0, **13>12**, 16/17 kept | |
| 44/45 | 261==0/1, 5==32768 (bulb), 65==0 | all → 0 / 12 | bulb: no drive |
| 46 | 261==0, 65==0 | 1>1, 13>1, 12>0 … | everything else with anti-shock off |
| 47 | 65==1 | 1>0 … | movie |

Settings in the conditions: **168** (prm 0x8F31) = dial group, 0 P/A/S/M and movie, 1 SCN/ART, 2 iAUTO (V: the
mode-bank tables below key on it). **65** (0x8551) = movie (1 in modes 76–83, V presets). **261** (0x99F1) =
ANTI-SHOCK. **35** (0xC011) = runtime mode. Nothing in this list reads 37/0x85C1.

### The mode dial (V calls, I meaning)

On a dial change, the handler 0x6F396EE0… runs these steps in order:

1. 0x6F39B310 copies a bank of about 225 settings by (new mode, 168) from table **0x6F49E180**. P/A/S/M take bank 0.
   SCN/ART/iAUTO/movie take bank 1. The list includes 0, 50, 68, 124, 125, 260 and 262.
2. It writes 37/35.
3. 0x6F39B634 writes presets from table **0x6F49AE2C**. For ART 69–74 (168 = 1) these include **50 = 0** (single),
   124 = 2 and 174 = 2. For P/A/S/M they are only [57, 64, 65, 123, 169, 173].
4. Apply-all runs the 2053 rules.

So entering ART always starts at single (V data). For 69/73/74, sequential then cannot be re-selected (rules). Back in
P, P's bank comes back (I: the semantics of 0x6F34CC7C / 0x6F34CCE5 were not read).

### Capture (V)

The still-context builder in segment A reads prm **0x8391** directly at **0x6F21852D/0x6F218536** (`call
0x6F1C0401`). Value 1 → ctx+2388 = 2 (continuous), ctx+3306 = 1. There is no mode or art test there, so capture
follows the stored setting 50, which only the rules change. The other readers of 50 were not traced (99 `mov 50,d0`
sites, most not getter calls) (U). U2 (0x6F3DFB0D, called from 0x6F3DD07A) is **not** a drive restriction (I).
0x60244851 is a post-shot UI/busy state of the release/rec-view state machine (0x6F3DDF7B, 0x6F3DE129,
0x6F3DE218, 0x6F3DE26C: 1 → 2 + message 0x4020060, cleared to 0 later). It reads 37 (also in rc4's VH version), so it
stays inactive for P/A/S/M + film look. Its exact effect is U (see Risks).

## Q2. The edit

**Not a getter redirect (V):** the rules read 35 and 174 through 0x6F34CA1E. Its only 0x6F1C0401 call (0x6F34CEEE)
serves every UI reader of every setting, including the exposure predicates. A per-cond getter (cond+4) would cover
pass 1 only, not the pass-2 shadow values. Plain data conditions on 168/65/261/174 work in both passes.

### New data, 0x6F333800–0x6F333F78 (1,912 B, block-0 `0x1A23E0`)

The range is 0xFF in stock. No u32 (0x6F or 0xAF alias) points into it. No rc4 op overlaps it, and none overlaps
any edited field (V, all 168 block-0 ops of `builds/e-p1-v23-rc4.json`). It sits in region B after the LC data
(0x6F332D28). 0x6F333000–0x6F333800 was not used because a float constant at 0x6F2EEB2F reads as 0xAF333334.

| Item | Address | Size | Content |
|---|---|---|---|
| rules | 0x6F333800 | 960 | stock rules 0–45, then **12 new rules**, then stock 46, 47 (60 × 16 B) |
| conds | 0x6F333BC0 | 384 | 12 × `[168==0, 65==0, 261==a, 174==pm]` (8-B conds, getter 0) |
| dependency table | 0x6F333D40 | 564 | stock 46 entries (0x6F47AA18) + `{174, 0, 0x6F333F74, 1, 0}` |
| list | 0x6F333F74 | 4 | `{2053, 0}` |

New rule for pm/a: `{conds(pm,a), 4, 0, a ? 0x6F47D378 : 0x6F47D338, 8, 0}`. Rule 0x6F333AE0 (pm 7, a 0) is
`c03b336f 0400 0000 38d3476f 0800 0000`. The new rules sit **after** the bulb rules 44/45 (bulb still clears
everything) and **before** 46 (generic). 168 == 0 and 65 == 0 mean P/A/S/M only (V: P/A/S/M are the only
non-movie modes with 168 = 0 in 0x6F49E180/0x6F49AE2C). So a film look left stored in Picture Mode does nothing to
the drive in iAUTO/SCN/ART/movie, which matches the getter stub (it maps only 3–6).

### Stock edits (all asserted by the builder)

| Address (block-0) | Stock → new | What |
|---|---|---|
| 0x6F48F80C (`0x2FE3EC`) | `18d4476f` → `0038336f` | rule entry 2053: rules → 0x6F333800 |
| 0x6F48F810 (`0x2FE3F0`) | `3000` → `3c00` | 48 → 60 rules |
| 0x6F3957B3 (`0x204393`) | `18aa476f` → `403d336f` | imm32 of `mov 0x6F47AA18,a1` (`fcdd…` at 0x6F3957B1) in the dependency lookup 0x6F3957A8 |
| 0x6F3957C7 (`0x2043A7`) | `2e` → `2f` | `cmp 46,d2` (`aa2e`, loop bound) → 47 |
| 0x6F3957CA (`0x2043AA`) | `2e` → `2f` | `cmp 46,d2` (`aa2e`, not-found test) → 47 |

0x6F47AA18 is referenced only at 0x6F3957B3, and 0x6F47D418 only at 0x6F48F80C (V, u32 scan incl. 0xAF). The lookup
has 4 callers, all in the propagation functions 0x6F39564E/0x6F3956FB. Entries 0–45 are byte copies, so every other
dependency behaves as in stock. The patched lookup disassembles as `mov 0x6F333D40,a1 … cmp 47,d2; lcs; cmp 47,d2`
(V). Optional: `--pm=8,11,12` blocks only the three looks whose ART codes are blocked in stock (54 rules,
1,624 B, other addresses shift). The default blocks all six, because in rc4 any slot with the vignette on is
buffered (vignette.md), and the A-mode failure shows the buffered post-pass and a burst don't mix.

### What it does (model in the builder, V for the data, I for the firmware path)

- P/A/S/M + pm 7–12: sequential (1) and anti-shock sequential (13) are greyed in the menu pop-up, the Live Control
  strip and stepping. On apply they become 0 / 12. Self-timers stay, as in ART.
- P/A/S/M + pm 1–6: rule 46, unchanged. Bulb: rule 44/45 first, unchanged. ART/SCN/iAUTO/movie: unchanged.
- Untouched: everything that reads 35/37/0xC011/0x9481 (exposure, mode UI, the getter stub), the 174 rule entry
  (movie art → NATURAL), and the menu/LC data of A2 and the LC item.

## Q3. Sequential already set, then a film look is picked

- **Stock path (V):** menu pop-up / LC row → setter **0x6F39524F**(174, v) writes 174, then **0x6F39564E**(174).
  That function looks up the dependency table: 174 is a composite (0x6F47AFF8: 174, 59), so it looks up 174 and 59.
  Neither has an entry, so no rule is re-applied. The stored sequential stays, and the next burst is shot with the
  film look (the reported failure).
- **With the edit:** 0x6F39564E finds `{174 → [2053]}` and calls 0x6F396D4D(2053, 1, 2000). Pass 1 maps the current
  code 1 → 0 and writes it back through 0x6F39476C (setting 50 = 0). Pass 2 does the same on the shadow copy. The
  drive icon follows on redraw (I). This is the same mechanism that clears sequential for Soft Focus in ART (the dial
  path runs apply-all). The difference: P/A/S/M's own drive is changed, with no bank restore. Picking a stock picture
  mode again leaves single; the user re-selects sequential.
- **Already stored (rc4 users):** a sequential + film look combination saved before this edit is fixed by the next
  dial turn or Picture Mode change. Whether start-up runs apply-all is U (0x6F396696's callers were not traced).
  Set drive to single once after flashing.

## Risks

| Risk | Label |
|---|---|
| Capture reads setting 50 at other places, or a path sets 50 without the rules (My Mode recall, Fn/arrow-key drive pop-up). They should all go through the setter and engine | I |
| Start-up may not run apply-all for a stored sequential + film look | U |
| 0x60244851 (U2) stays 0 in P/A/S/M + film look, so single shots in quick succession may still start before the buffered post-pass is done (the same overlap as the burst, one frame later) | U: camera test |
| ART1/3/4 with the vignette on (buffered in rc4) still allow sequential in ART (no stock rule for 70–72). rc2's ART1 vignette burst "worked", but RAW size was not reported | U |
| The model in the builder covers pass 1 only; pass 2 uses the same rules on the shadow array | I |

If a capture-side guard is wanted anyway: extend the 0x6F1B2200 stub with a 0x8391 case (return 0 when 0xC011 ∈
3–6 and 0x9481 ∈ 7–12) and redirect `call 0x6F1C0401` at 0x6F218536 (stock `ddcb7efaffc00c`, rel32 to
0x6F1C0401). Not designed here. It would hide the UI/capture mismatch rather than fix it.

## Camera checks

1. Stock-behaving check: ART1 (POP ART) → drive: sequential selectable. ART2/5/6 → greyed. This confirms the table.
2. A mode, drive sequential, PICTURE MODE → GRAINY: drive shows single at once (menu row and LC). The drive pop-up
   and LC strip grey sequential, and the timers stay. Back to NATURAL: sequential is selectable again (drive stays
   single until chosen).
3. Same with ANTI-SHOCK on: anti-shock sequential → anti-shock single.
4. A mode + NATURAL + sequential: a burst works (stock modes keep bursts). M bulb: no drive (as stock).
5. ART/SCN/iAUTO with a film look still stored in Picture Mode: drive behaves as in stock.
6. Single shots in quick succession with GRAINY in A: RAW sizes all normal, no hang (U2 risk).
7. Power cycle with a film look: drive still single; the exposure UI is unchanged in P/A/S/M.

## New data bytes (0x6F333800, block-0 `0x1A23E0`, 1,912 B)

```
70cd476f0400000038d3476f0800000090cd476f0400000038d3476f08000000b0cd476f0400000038d3476f08000000d0cd476f0400000038d3476f08000000
f0cd476f0400000038d3476f0800000010ce476f0400000038d3476f0800000030ce476f0400000038d3476f0800000050ce476f0400000038d3476f08000000
70ce476f0400000038d3476f0800000090ce476f0400000038d3476f08000000b0ce476f0400000038d3476f08000000d0ce476f0400000038d3476f08000000
f0ce476f0400000038d3476f0800000010cf476f0400000038d3476f0800000030cf476f0400000038d3476f0800000050cf476f0400000038d3476f08000000
70cf476f0400000038d3476f0800000090cf476f0400000038d3476f08000000b0cf476f0400000038d3476f08000000d0cf476f0400000058d3476f08000000
f0cf476f0400000058d3476f0800000010d0476f0400000058d3476f0800000030d0476f0400000078d3476f0800000050d0476f0400000078d3476f08000000
70d0476f0400000078d3476f0800000090d0476f0400000078d3476f08000000b0d0476f0400000078d3476f08000000d0d0476f0400000078d3476f08000000
f0d0476f0400000078d3476f0800000010d1476f0400000078d3476f0800000030d1476f0400000078d3476f0800000050d1476f0400000078d3476f08000000
70d1476f0400000078d3476f0800000090d1476f0400000078d3476f08000000b0d1476f0400000078d3476f08000000d0d1476f0400000078d3476f08000000
f0d1476f0400000078d3476f0800000010d2476f0400000078d3476f0800000030d2476f0400000078d3476f0800000050d2476f0400000078d3476f08000000
70d2476f0400000078d3476f0800000090d2476f0400000098d3476f08000000b0d2476f0400000098d3476f08000000d0d2476f0400000098d3476f08000000
f0d2476f03000000b8d3476f0800000008d3476f03000000d8d3476f08000000c03b336f0400000038d3476f08000000e03b336f0400000078d3476f08000000
003c336f0400000038d3476f08000000203c336f0400000078d3476f08000000403c336f0400000038d3476f08000000603c336f0400000078d3476f08000000
803c336f0400000038d3476f08000000a03c336f0400000078d3476f08000000c03c336f0400000038d3476f08000000e03c336f0400000078d3476f08000000
003d336f0400000038d3476f08000000203d336f0400000078d3476f0800000020d3476f02000000f8d3476f0800000030d3476f0100000038d3476f08000000
a80000000000000041000000000000000501000000000000ae00070000000000a80000000000000041000000000000000501010000000000ae00070000000000
a80000000000000041000000000000000501000000000000ae00080000000000a80000000000000041000000000000000501010000000000ae00080000000000
a80000000000000041000000000000000501000000000000ae00090000000000a80000000000000041000000000000000501010000000000ae00090000000000
a80000000000000041000000000000000501000000000000ae000a0000000000a80000000000000041000000000000000501010000000000ae000a0000000000
a80000000000000041000000000000000501000000000000ae000b0000000000a80000000000000041000000000000000501010000000000ae000b0000000000
a80000000000000041000000000000000501000000000000ae000c0000000000a80000000000000041000000000000000501010000000000ae000c0000000000
a800000048a9476f0b000000230000005ea9476f10000000f30700007ea9476f020000009200000082a9476f01000000aa00000082a9476f01000000ef000000
84a9476f010000000501000086a9476f010000000500000088a9476f040000004100000090a9476f0900000098010000a2a9476f060000002a000000aea9476f
0100000068010000b0a9476f01000000da000000b2a9476f020000005a000000b6a9476f01000000ad010000b8a9476f02000000f6030000bca9476f04000000
6e010000c4a9476f010000006f010000c4a9476f0100000070010000c4a9476f0100000071010000c4a9476f0100000072010000c4a9476f0100000073010000
c4a9476f0100000074010000c4a9476f010000009b010000c6a9476f0c0000008e010000c4a9476f01000000f3030000dea9476f05000000fb000000e8a9476f
0400000000010000f0a9476f0500000001010000e8a9476f040000009f010000faa9476f0200000032000000fea9476f010000007701000000aa476f01000000
7a01000000aa476f010000007b01000000aa476f010000007c01000000aa476f01000000bb08000000aa476f010000002400000002aa476f0100000018010000
04aa476f010000004e01000006aa476f03000000bc0800000caa476f01000000b90800000eaa476f01000000ba0800000eaa476f010000000000000010aa476f
01000000a308000012aa476f010000002900000014aa476f010000006b01000014aa476f01000000ae000000743f336f0100000005080000
```

No repository code changed (this note only). Mutation testing and CRAP do not apply.
