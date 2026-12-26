// Bridge the project's stock-relative specs to Nostalgia-OM's 2.6-relative
// development proof. Never construct edits from the file under test.
import assert from 'node:assert/strict';

export function edits(base, target) {
  const ops = [];
  assert.equal(target.length, base.length);
  for (const [block, before] of base.entries()) {
    const after = target[block];
    assert.equal(after.length, before.length);
    if (before.equals(after)) continue; // Skip unchanged multi-megabyte resources.
    let offset = null;
    // The extra iteration flushes a run ending at the last byte.
    for (let i = 0; i <= before.length; i++) {
      if (before[i] !== after[i]) {
        offset ??= i;
      } else if (offset !== null) {
        ops.push({block, offset, expect:before.toString('hex', offset, i),
          new:after.toString('hex', offset, i)});
        offset = null;
      }
    }
  }
  return ops;
}

export function proofFor(api, stock, base, spec, baseFile, menuOnly, expected) {
  assert.equal(stock.hash, api.STOCK);
  assert.equal(spec.stock_sha256, api.STOCK);
  assert.equal(base.hash, api.V26);
  if (expected !== undefined && spec.sha256) assert.equal(expected, spec.sha256);
  const outputHash = spec.sha256 ?? expected;
  assert.match(outputHash, /^[0-9a-f]{64}$/, 'Need a pinned spec or --expect SHA256');
  const blocks = api.applyOps(stock.blocks, spec.ops);
  checkSites(base.blocks[0], blocks[0], menuOnly);
  return {baseFile, baseHash:api.V26, outputHash, ops:edits(base.blocks, blocks)};
}

// Addresses observed by the startup probe and, for the full suite, the
// serializer entry and film-name stub. These are compatibility tripwires,
// not evidence that all calls or peripherals share the same behaviour.
const startup = [0x6f207817, 0x6f3b78e1, 0x6f3c6dc7, 0x6f3911bd, 0x6f34cab1];
const film = [0x6f567151, 0x6f33a000];

export function checkSites(base, target, menuOnly) {
  for (const pc of menuOnly ? startup : startup.concat(film)) {
    const i = pc - 0x6f191420;
    const ref = base.subarray(i, i + 32);
    assert.equal(ref.length, 32);
    assert.ok(ref.equals(target.subarray(i, i + 32)), `Incompatible fixture at 0x${pc.toString(16)}`);
  }
}

export function checkResult(record, hash, expected) {
  assert.equal(record.hash, hash);
  assert.equal(record.status, expected.status, record.reason);
  assert.equal(record.steps.length, expected.steps.length);
  for (const [i, step] of record.steps.entries()) {
    assert.equal(step.hash, hash);
    assert.equal(step.status, expected.status, step.reason);
    if (expected.reason) assert.equal(step.reason, expected.reason);
    assert.partialDeepStrictEqual(step, expected.steps[i]);
  }
}

export function checkWrite({guiQueue: {pictureMode: mode, menuEvents}}) {
  assert.deepEqual(menuEvents.map(e => e.key), ['right', 'right', 'ok', 'ok']);
  assert.equal(mode.writes.length, 1);
  const [write] = mode.writes;
  assert.ok(mode.openedAt < write.instruction && write.instruction < mode.closedAt);
}
