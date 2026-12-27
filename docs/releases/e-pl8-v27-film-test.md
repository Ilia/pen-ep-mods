# E-PL8 2.7 · Six looks with the original Fn button

Use `builds/e-pl8-v27-crops-film.json`, updater SHA-256
`f7e765afbc381a1116b2f17e56bae3188c93ede93ba1057243b09cd0ace34534`.
This trial adds the film changes to [crop display Trial 4](e-pl8-v27-crops-test.md).
The owner confirmed normal operation after restoring Trial 4. The earlier
[direct Fn trials](e-pl8-v27-fn-test.md) remain withdrawn.

## Camera check

1. Confirm normal startup and restart. Check the framing before touching
   any buttons, especially if XPN was selected before installation.
2. Use English and **OK → Picture Mode** in A or M. If the grid opens,
   highlight Picture Mode and press OK. Use the first variant of each
   ART slot. The labels only change in English.
3. Photograph the same scene in RAW+JPEG with fixed white balance, ISO
   and exposure. Include a Natural reference and one frame per look in
   this order. Include texture, a neutral area and some colour.

   | ART slot | English label |
   |---|---|
   | 1 | LEICA M |
   | 2 | PRO-MIST |
   | 3 | ORANGE & TEAL |
   | 4 | EVERYTHING |
   | 5 | TRI-X 400 |
   | 6 | CINE 800 |

4. Check immediate review and playback against live framing. Keep the
   pairs on the card. Note any difference between preview and saved
   image. Confirm the last selection after restart. Check that P, A, S
   and M still give their usual exposure controls.
5. If the screen goes blank or the camera stops responding, stop and
   note the last action and selected look. Trial 4 is the rollback for
   a working body. Stock 1.1 hold-OK recovery has worked after failed boots.

## Isolation checks

[Rebuild and guest test commands](../specs/issue-207-epl8.md#crop-display-trial-4-with-six-looks-and-stock-fn).
Comparing all three decoded blocks against Trial 4 plus the 48 film
operations gave an exact match. The changes from Trial 4 are 3,377 MAIN
bytes and 114 resource bytes. All 18 original Fn ranges match Trial 4.
The direct selector jump and target are absent.

The pinned updater matched the Trial 4 LCD snapshots at 900 and 7,301 ms
with no card and with a blank virtual card. Both runs processed 59 frames
before input and 229 after `MENU MENU HALF FN WAIT FN WAIT OK WAIT`.
Watchdog service continued through nine seconds. All 36 MAIN edits still
matched through both RAM aliases. The six English Live Control frames
matched the film-only trial. The physical card read-back matched the pin.

In a guest experiment, selecting CINE 800 through Live Control, saving
settings and seeding XPN in both banks gave 640×214 after returning from
MENU. The initial stream reported 4:3. Two Fn presses produced only
the native Fn edges. Normal OK reached the layout decision. The stream
reached 227 processed frames. This test does not establish the cause of
the earlier shutdown or the appearance of the saved photos.
