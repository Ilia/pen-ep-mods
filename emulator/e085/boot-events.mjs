import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';

// The OXF loop has the event in a2 at 6ee1eaea. Its virtual getter
// 6ee1b417 reads the destination from +24. Number destinations in
// order of first receipt so a different heap layout does not change
// the trace. Keep every delivery, including cross-task interleaving.
export function observeEvents(e, cpu) {
  const destinations = new Map(), deliveries = [];
  const observer = e.hooks.get(0x6ee1eaea), take = observer.fn;
  observer.fn = () => {
    take();
    const receiver = e.r32(cpu.R[6] + 24);
    assert.ok(receiver, 'missing OXF destination');
    if (!destinations.has(receiver)) destinations.set(receiver, destinations.size);
    deliveries.push([e.evLog.at(-1)[1], destinations.get(receiver)]);
  };
  return () => {
    assert.equal(deliveries.length, e.evLog.length, 'incomplete OXF log');
    const digest = createHash('sha256').update(JSON.stringify(deliveries)).digest('hex');
    return `${deliveries.length} across ${destinations.size} destinations: ${digest}`;
  };
}
