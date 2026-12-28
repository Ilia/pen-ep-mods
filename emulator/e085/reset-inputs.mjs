// Initialise levels before UI_IN samples them. setPorts would also
// raise a change interrupt, which a cold start should not generate.
export function resetInputs(e, card) {
  // E101 attachCard pulls GIO 0xbe low. E085 reads it in the lens
  // driver (6e7308fb); key 0x121c on port 4 also means no lens.
  e.pins.set(0xbe, 1);
  e.ports |= 16;
  // Key 0x1506 at 6e7be0f8 is high for an inserted card on E085.
  if (card) e.ports |= 4;
  else e.ports &= ~4;
  // Release both shutter contacts, record, CUSTOM2 and the boot keys.
  // GIO 0x05000011 high keeps the internal flash folded down.
  e.ports |= 2;
  for (const pin of [0xa0, 0x05000005, 0x0500000b, 0x05000011, 2, 3]) e.pins.set(pin, 1);
}
