import assert from 'node:assert/strict';
import { readdirSync } from 'node:fs';
import test from 'node:test';
import { checksFor, featuresOf, shownBy } from './select.mjs';

const base = ['stock-exif','start','confirm'], film = ['exif','card','fallback'];
const full = [...base,'version','fn-aspect','widgets','battery-icon','rows','art-vignette','crop',...film];

test('#179: the beta and the final release get exactly the checks of overlays16, with the same settings', () => {
  assert.deepEqual(checksFor('e-p1-v27-overlays16'), full);
  for (const name of ['e-p1-v27-beta1','e-p1-v27']) {
    assert.deepEqual(checksFor(name), full);
    assert.deepEqual({...featuresOf(name), release:undefined}, {...featuresOf('e-p1-v27-overlays16'), release:undefined});
    assert.throws(() => checksFor(name, true), /needs the film checks/);
  }
});

test('#179: a name the table does not know is refused, not run with fewer checks', () => {
  for (const name of ['e-p1-v27-overlays17','e-p1-v27-beta2','e-p1-v27-rc1','e-p1-v28','e-p1-v28-x','e-p1-v30'])
    assert.throws(() => checksFor(name), /is not in the table/, name);
  for (const name of ['e-p1-v25','e-p2-v27','e-p1-v27b','e-p1-v271','../e-p1-v27'])
    assert.throws(() => checksFor(name), /this gate is for e-p1-v26 and later/, name);
});

// The name patterns check_e068.mjs had before the table: every build they knew keeps its checks and settings
test('the historic builds keep the checks they had', () => {
  const old = name => {
    const rows = /^e-p1-v27-overlays([2-9]|1[0-9])?$/.test(name), widgets = rows || /^e-p1-v27-widgets2?$/.test(name);
    const fnAspect = widgets || name === 'e-p1-v27-fnar', artVig = /^e-p1-v27-overlays1[5-9]$/.test(name);
    return {checks:[...base, ...(fnAspect ? ['fn-aspect'] : []), ...(widgets ? ['widgets'] : []),
      ...(/^e-p1-v27-overlays1[6-9]$/.test(name) ? ['battery-icon'] : []), ...(rows ? ['rows'] : []), ...(artVig ? ['art-vignette'] : []),
      ...(name === 'e-p1-v27-cleanp' ? ['clean-probe'] : []), ...(name === 'e-p1-v27-crop' || fnAspect ? ['crop'] : [])],
    settings:[rows, /overlays([5-9]|1[0-9])$/.test(name), /overlays([7-9]|1[0-9])$/.test(name), /overlays([89]|1[0-9])$/.test(name),
      /overlays(9|1[0-9])$/.test(name), /^e-p1-v27-overlays1[2-9]$/.test(name)]};
  };
  const names = readdirSync(new URL('../../builds/', import.meta.url)).filter(f => /^e-p1-v2[67]/.test(f)).map(f => f.slice(0,-5))
    .filter(name => !['e-p1-v27','e-p1-v27-beta1'].includes(name));
  assert.ok(names.length > 50);
  for (const name of names) {
    const f = featuresOf(name), was = old(name);
    assert.deepEqual(checksFor(name).filter(id => id !== 'version' && !id.startsWith('ring-')), [...was.checks, ...film], name);
    assert.deepEqual([f.rows,f.holes,f.steady,f.cameraFont,f.edges,f.iconHook].map(Boolean), was.settings, name);
  }
  assert.deepEqual(checksFor('e-p1-v27-ringprobe5b', true), [...base,'version','ring-poll']);
  assert.deepEqual(checksFor('e-p1-v27-ringprobe22', true).slice(4), ['ring-live','ring-restart','ring-faults','ring-timing']);
});

test('#179: a final release shows its own version, a 2.7 test build 2.6, an old 2.6 test build is not asked', () => {
  assert.deepEqual(['e-p1-v26','e-p1-v27','e-p1-v28','e-p1-v30'].map(shownBy), [['2','6'],['2','7'],['2','8'],['3','0']]);
  assert.deepEqual(['e-p1-v27-beta1','e-p1-v27-overlays16'].map(shownBy), [['2','6'],['2','6']]);
  assert.equal(shownBy('e-p1-v26-sa-zebra'), undefined);
  assert.ok(!checksFor('e-p1-v26-sa-zebra').includes('version'));
});
