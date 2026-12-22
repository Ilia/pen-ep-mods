import assert from 'node:assert/strict';
import test from 'node:test';
import { patchFixture, routeFixture } from './fnar-fixture.mjs';
import { withFnFixture } from './fnar-run.mjs';
import { execFileSync } from 'node:child_process';
import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

test('only the trial fixture accepts the 12-entry list, and refuses drift', () => {
  const src = `const old = mem.ld16(0x6f4a480c) !== 22 ||
    mem.ld16(OPTION + 2) !== 2000;`;
  const out = patchFixture(src);
  assert.ok(out.includes('!== 24'));
  assert.ok(out.includes('OPTION + 2) !== 396 || mem.ld16(OPTION + 4) !== 2000'));
  assert.ok(!out.includes('!== 22'));
  assert.throws(() => patchFixture(src.replace('22','23')),/unexpected pinned/);
  assert.throws(() => patchFixture(src.replace('2000','2001')),/unexpected pinned/);
  assert.throws(() => patchFixture(''));
  const result = {source:src,format:'module'};
  assert.ok(routeFixture('wanted','wanted',result).source.includes('!== 24'));
  assert.equal(routeFixture('wanted','other',result),result);
  assert.throws(() => routeFixture('wanted','wanted',{source:'drift'}),/unexpected pinned/);
});

test('the loader admits only the trial table in the real pinned helper', () => {
  const lab = resolve('build/ep1-lab/lab');
  const helper = pathToFileURL(resolve(lab,'tools/emulator/dual/fn-assignment.mjs')).href;
  const fixture = pathToFileURL(resolve('emulator/ep1/fnar-fixture.mjs')).href;
  execFileSync(process.execPath,['--input-type=module','-e',`
    import assert from 'node:assert/strict';
    await import(${JSON.stringify(fixture)});
    const {applyFnAssignment}=await import(${JSON.stringify(helper)});
    const map=new Map([
      [0x6f49e4c4,362],[0x6f3e9470,13],[0x6f3e9474,71],
      [0x6f4a4800,71],[0x6f4a4804,0x6f330f60],[0x6f4a480c,24],
      [0x6f4a480e,2],[0x6f330f60,362],[0x6f330f72,174],
      [0x6f330f74,396],[0x6f330f76,2000],[0x601da900,362],
      [0x60192114+8*(0x8612>>>4),0x18612],
      [0x60192118+8*(0x8612>>>4),0x601da900],
    ]);
    const mem={ld16:a=>map.get(a),ld32:a=>map.get(a),st16:(a,v)=>map.set(a,v)};
    const run=()=>{const report={guiQueue:{key:'fn',liveAt:1},standIns:[]};
      applyFnAssignment({mem,profile:'2.6',keyInput:'late',fnAssignment:174,report});return report;};
    assert.equal(run().guiQueue.fnAssignment.value,174);
    assert.equal(map.get(0x601da900),174);
    map.set(0x601da900,362);map.set(0x6f4a480c,22);map.set(0x6f330f74,2000);
    assert.throws(run,/Unexpected E068 Fn assignment table/);
  `],{env:{...process.env,OM3_REPO:lab}});
});

test('the fixture import is scoped to the worker and the environment restores', async () => {
  const previous = process.env.NODE_OPTIONS;
  try {
    process.env.NODE_OPTIONS = '--no-warnings';
    const value = await withFnFixture(true,async () => {
      assert.ok(process.env.NODE_OPTIONS.startsWith('--no-warnings --import=file:'));
      assert.ok(process.env.NODE_OPTIONS.endsWith('/emulator/ep1/fnar-fixture.mjs'));
      return 42;
    });
    assert.equal(value,42);
    assert.equal(process.env.NODE_OPTIONS,'--no-warnings');
    await assert.rejects(withFnFixture(true,async () => { throw Error('stop'); }),/stop/);
    assert.equal(process.env.NODE_OPTIONS,'--no-warnings');
    await withFnFixture(false,async () => assert.equal(process.env.NODE_OPTIONS,'--no-warnings'));
    delete process.env.NODE_OPTIONS;
    await withFnFixture(true,async () => assert.ok(process.env.NODE_OPTIONS));
    assert.equal(process.env.NODE_OPTIONS,undefined);
  } finally {
    if (previous === undefined) delete process.env.NODE_OPTIONS;
    else process.env.NODE_OPTIONS = previous;
  }
});
