// Scope the strict-start DIV policy to child workers and restore the parent.
import assert from 'node:assert/strict';

export function checkStrictStart(step) {
  const required = [
    'parameter-division','gui-queue-return','calibration-return','camera-startup-wait',
    'osd-job','camera-ramp-callback','camera-command-wait','camera-startup-resumed',
    'osd-submit','camera-sequence-irq','camera-frame-callback','exp-completion-callback',
    'image-completion-irq',
  ];
  const reached = new Set(step.checkpoints.map(point => point.name));
  for (const name of required) assert.ok(reached.has(name),`missing ${name}`);
  assert.ok(step.guiQueue.liveAt > 0);
  assert.ok(step.guiQueue.polls > 1000);
  assert.ok(step.display.glyphs > 0);
  assert.ok(step.display.bitmaps.length > 0);
  return {liveAt:step.guiQueue.liveAt,polls:step.guiQueue.polls,glyphs:step.display.glyphs,pc:step.pc,batteryMarks:step.batteryMarks,
    topRight:step.display.topRight ?? []};
}

export async function withStartupDivPolicy(enabled,run) {
  const previous=process.env.NODE_OPTIONS;
  try {
    if (enabled) {
      const fixture=new URL('./startup-fixture.mjs',import.meta.url);
      process.env.NODE_OPTIONS=`${previous ?? ''} --import=${fixture.href}`;
    }
    return await run();
  } finally {
    if (previous===undefined) delete process.env.NODE_OPTIONS;
    else process.env.NODE_OPTIONS=previous;
  }
}
