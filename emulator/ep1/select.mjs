// Which host checks a build gets (#179). One explicit table by build name: a 2.7 or later name that is not in it is refused, so a
// new build cannot run with a silently reduced set (e-p1-v27-beta1 did: the old name patterns only knew e-p1-v27-overlaysN).
// A new build line adds its row here, next to its spec in builds/.
import assert from 'node:assert/strict';
import { ringCases } from './ring.mjs';

// What the overlays builds gained, by number (1 = the first, without a number in its name)
const overlays = n => ({fnAspect:true, crop:true, widgets:true, rows:true, holes:n >= 5, steady:n >= 7, cameraFont:n >= 8, edges:n >= 9,
  iconHook:n >= 12, artVig:n >= 15, iconDraw:n >= 16});
const release = {...overlays(16), release:true};       // the same features as overlays16, and never with --menu-only
const widgets = {fnAspect:true, crop:true, widgets:true};

const builds = new Map([
  ['e-p1-v27', release],
  ['e-p1-v27-beta1', release],
  ...Array.from({length:16}, (_,i) => [`e-p1-v27-overlays${i ? i+1 : ''}`, overlays(i+1)]),
  ['e-p1-v27-widgets', widgets], ['e-p1-v27-widgets2', widgets],
  ['e-p1-v27-fnar', {fnAspect:true, crop:true}],
  ['e-p1-v27-crop', {crop:true}],
  ['e-p1-v27-cleanp', {clean:true}],
  ...['memprobe','probe1','ringprobe','ringprobe2','ringprobe3','ringprobe5'].map(id => [`e-p1-v27-${id}`, {}]),
  ...[...ringCases.keys()].map(name => [name, {}]),
]);

const versionOf = name => /^e-p1-v(\d)(\d)(?![0-9a-z])/.exec(name)?.slice(1);

export function featuresOf(name) {
  const version = versionOf(name);
  assert.ok(version && Number(version.join('')) >= 26, `${name}: this gate is for e-p1-v26 and later`);
  if (builds.has(name)) return builds.get(name);
  assert.equal(version.join(''), '26', `${name} is not in the table of emulator/ep1/select.mjs: add it with the checks it needs`);
  return {};
}

// The two digits a build must show on the FIRMWARE screen. A final release (a bare e-p1-vNM, from 2.7 on) shows its own version
// (owner, 2026-12-25); the 2.7 test builds and the 2.6 release show 2.6. Older 2.6 test builds differ: nothing is asked of them.
export function shownBy(name) {
  if (/^e-p1-v\d\d$/.test(name)) return versionOf(name);
  return name.startsWith('e-p1-v27-') ? ['2','6'] : undefined;
}

// Every check of a build, in the order they run
export function checksFor(name, menuOnly = false) {
  const f = featuresOf(name);
  assert.ok(!(menuOnly && f.release), `${name} is a release: it needs the film checks too`);
  return ['stock-exif', 'start', 'confirm',
    ...(shownBy(name) ? ['version'] : []),
    ...(f.fnAspect ? ['fn-aspect'] : []), ...(f.widgets ? ['widgets'] : []), ...(f.iconDraw ? ['battery-icon'] : []),
    ...(f.rows ? ['rows'] : []), ...(f.artVig ? ['art-vignette'] : []), ...(f.clean ? ['clean-probe'] : []), ...(f.crop ? ['crop'] : []),
    ...Object.keys(ringCases.get(name)?.cases ?? {}).map(id => `ring-${id}`),
    ...(menuOnly ? [] : ['exif', 'card', 'fallback'])];
}
