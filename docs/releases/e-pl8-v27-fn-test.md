# E-PL8 Fn trial — development only

The two assignments share setting 47. The guest translates key 11 into
`0x0100002e/2f` via key class 15. Normal release reaches MAIN +0x8c348d,
not the alternate callback at +0x8c815c. The trial preserves nonzero
stock dispatch results and handles unclassified Fn releases for the
two appended assignments. The availability check at +0x6b55f8 delegates
all other pairs to the original function. The stock list has 25 entries.

In the emulator, choose Custom B → Button Function → Fn. From Live Guide,
nine DOWN presses select Image Aspect, ten select Picture Mode. Confirm
with OK and back out with MENU three times. The regression starts each
case with fresh banks, then boots again with the guest's saved settings.

* Image Aspect reads the current list from record 270 and uses the native
  setter at +0x8bbcab. Six taps produced five distinct frames, wrapped to
  4:3 and saved 16:9 in both banks. One tap after reboot produced 3:2.
* Picture Mode sets Live Control cursors 294 and 262 to 111 and sends
  the OK pair through the queue. The guest displayed the adjacent mode,
  saved it with OK and resumed from it on reboot. MENU after a change
  retained the new value; it **did not cancel**. The control strip may
  still be drawing at the first snapshot.

Before camera review, check cancellation, held and unmatched releases,
restricted states and other assignments. No physical key or capture test
has run. After a successful label probe and stock restore, use the camera
checks in [Image Aspect](../specs/issue-184-epl8.md) and
[Picture Mode](../specs/issue-200-epl8.md). Restore a stock assignment
before reverting. This trial contains stock aspect ratios and stock looks.
