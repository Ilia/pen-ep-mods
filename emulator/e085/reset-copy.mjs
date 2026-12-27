import assert from 'node:assert/strict';

// Segment 1 is loaded by the guest. Inspect it at the instruction after
// the flash read, before MOV, menu registration or the SD loader can write.
export const extension = 0x6ea6c974, copyEnd = 0x6ea80000;

export function resetCopy(e, start) {
  const length = copyEnd - extension;
  assert.equal(e.r32(0x6e60190c), copyEnd);
  assert.ok(Buffer.alloc(length).equals(e.rd(extension, length)), 'preloaded extension');
  let copied, reads = 0;
  e.hook(0x6e60191b, 'observe segment-1', () => {
    // runStart catches guest exceptions. Count outside its verdict so a
    // second, successful read cannot hide a failed first attempt.
    if (++reads === 1) copied = Buffer.from(e.rd(extension, length));
  });
  try {
    start();
  } finally {
    e.unhook(0x6e60191b);
  }
  assert.equal(reads, 1, 'expected one segment-1 reset read');
  return copied;
}
