import assert from 'node:assert/strict';
import test from 'node:test';
import { execFileSync } from 'node:child_process';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { loadedEnd, patchResident, withLoadedSections } from './sega.mjs';

const image = end => { const b = Buffer.alloc(0x30000); b.writeUInt32LE(end, 0x6f1bb0c3-0x6f191420); return b; };
const stock = image(0x6f4be850), raised = image(0x6f4d0000);

test('the end comes from the image and stays between stock and the next section', () => {
  assert.equal(loadedEnd(stock), 0x6f4be850);
  assert.equal(loadedEnd(raised), 0x6f4d0000);
  assert.equal(loadedEnd(image(0x6f50c000)), 0x6f50c000);
  assert.throws(() => loadedEnd(image(0x6f4be84f)), /section A end/);
  assert.throws(() => loadedEnd(image(0x6f50c001)), /section A end/);
});

test('a changed section list in the lab is refused', () => {
  assert.equal(patchResident('a [0x6f34a000,0x6f4be850] b', 7), 'a [0x6f34a000,7] b');
  assert.throws(() => patchResident('nothing', 7), /unexpected pinned/);
  assert.throws(() => patchResident('[0x6f34a000,0x6f4be850][0x6f34a000,0x6f4be850]', 7), /unexpected pinned/);
});

test('only a build that raises the end changes the workers, and the environment comes back', async () => {
  const before = {...process.env};
  const child = () => execFileSync(process.execPath, ['--input-type=module', '-e',
    `const {residentOE0} = await import(${JSON.stringify(pathToFileURL(resolve('build/ep1-lab/lab/firmware/ep1.mjs')).href)});
     process.stdout.write(JSON.stringify(residentOE0.map(r => r[1])));`],
    {encoding:'utf8', env:{...process.env, OM3_REPO:resolve('build/ep1-lab/lab')}});
  const ends = [0x6f34a000,0x6f4be850,0x6f5cc82c,0x6f632f14];
  assert.deepEqual(JSON.parse(await withLoadedSections(stock, child)), ends);
  assert.deepEqual(JSON.parse(await withLoadedSections(raised, child)), ends.with(1,0x6f4d0000));
  assert.deepEqual({...process.env}, before);
  await assert.rejects(withLoadedSections(raised, () => { throw Error('inner'); }), /inner/);
  assert.deepEqual({...process.env}, before);
});
