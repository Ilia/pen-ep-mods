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
  return {liveAt:step.guiQueue.liveAt,polls:step.guiQueue.polls,glyphs:step.display.glyphs,pc:step.pc,batteryMarks:step.batteryMarks,versionDigit:step.versionDigit,
    topRight:step.display.topRight ?? [],commands:step.display.commands ?? []};
}

// #42: the two battery glyphs of the LCD layout (images 1390 and 1391), and the GUI's draw commands for the icon: all at its two
// corners (290,0) in the page and (294,3) on the screen.
export const batteryGlyphs = ['0xafcc66c0','0xafcc6780'];
const ofIcon = c => c.x === 290 && c.y === 0 || c.x === 294 && c.y === 3;
const kinds = commands => [...new Set(commands.map(c => [c.command,c.x,c.y,c.width,c.height,c.resource].join()))].sort();

// The row ON start against the row OFF start of the same image: no job in the icon's corner, and nothing else missing or added.
export function checkRowStart(off, on) {
  assert.deepEqual([...new Set(off.topRight.filter(j => j.kind === 1).map(j => j.pointer))].sort(),batteryGlyphs,'BATTERY % OFF: the stock battery icon, both planes');
  assert.deepEqual(on.topRight,[],`BATTERY % ON: the stock battery icon at power-on ${JSON.stringify(on.topRight)}`);
  assert.ok(on.commands.length > 0 && off.commands.some(ofIcon),'draw commands recorded');
  assert.deepEqual(kinds(on.commands),kinds(off.commands.filter(c => !ofIcon(c))),'BATTERY % ON changes a draw command that is not the battery icon');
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
