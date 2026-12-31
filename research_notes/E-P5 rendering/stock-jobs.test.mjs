import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { stockJobs } from './stock-jobs.mjs';

function fixture(attach) {
  const lines = [], timers = [], bins = new Uint8Array(16), R = [0,0,0,0,0x604c3588];
  const primary = { read: () => 4, write: () => false };
  const intc = { drive: id => assert.equal(id,108), setLine: (...args) => lines.push(args),
    level: [null,{107:1}] };
  let secondary, histogram;
  const e = {
    m:{devices:{intc}}, blocks:new Map([[0x9c0,{dev:primary}]]), store:new Map(),
    block(a,_,dev) { assert.equal(a,0x9e000000); secondary = dev; },
    hook(pc,_,fn) { assert.equal(pc,0x7e239941); histogram = fn; },
    at(time,fn) { assert.equal(time,7); timers.push(fn); }, labMs:() => 6,
    rd(p,n) { assert.deepEqual([p,n],[R[4]+12,16]); return bins; },
    w16(p,v) { assert.equal(p,R[4]+12); new DataView(bins.buffer).setUint16(0,v,true); },
  };
  attach({e,cpu:{R}});
  return {e,primary,secondary,timers,lines,histogram,bins,R};
}

function exercise(attach) {
  const {e,primary,secondary,timers,lines,histogram,bins,R} = fixture(attach);
  assert.equal(primary.read(0x9c000050),4);
  assert.equal(primary.write(0x9c000040,4,4),false);
  for (const cmd of [0x2800,0x5000]) {
    const submit = () => primary.write(0x9c000040,cmd,4);
    assert.throws(submit);
    e.store.set(0x9c000080,cmd);
    assert.equal(submit(),true);
    assert.throws(submit);
    assert.equal(primary.read(0x9c000048),4);
    timers.shift()();
    assert.equal(primary.read(0x9c000048),4|cmd);
    assert.throws(submit);
    primary.write(0x9c000048,cmd,4);
    assert.equal(primary.read(0x9c000048),4);
    assert.deepEqual(lines.splice(0),[[108,true],[108,false]]);
  }
  assert.equal(secondary.read(0x9e000070),undefined);
  assert.equal(secondary.write(0x9e000070,1,4),false);
  e.store.set(0x9e000070,0x04000000);
  const submit = () => secondary.write(0x9e000040,0x04000000,4);
  assert.equal(submit(),true);
  assert.throws(submit);
  timers.shift()();
  assert.deepEqual([secondary.read(0x9e000048),secondary.read(0x9e004424)],[0x04000000,1]);
  secondary.write(0x9e004424,1,4);
  secondary.write(0x9e000048,0x04000000,4);
  assert.deepEqual([secondary.read(0x9e000048),secondary.read(0x9e004424)],[0,0]);
  assert.deepEqual(lines,[[107,true],[107,false]]);
  histogram();
  assert.deepEqual([...bins.slice(0,2)],[0,16]);
  bins[1] = 1;
  histogram();
  assert.equal(bins[1],1);
  bins.fill(0);
  R[4]++;
  assert.throws(histogram);
}

test('stock IMG: channel masks, acknowledgement, busy states and histogram bounds', () => {
  exercise(stockJobs);
});

test('detect changes to stock completion, IRQ and histogram modelling', async () => {
  const source = readFileSync(new URL('./stock-jobs.mjs',import.meta.url),'utf8');
  for (const token of ['0x2800','0x5000','0x9c000080','0x9c000048','0x9e000048','0x9e004424',
    '0x9e000070','0x04000000','0x604c3588','4096','108','107','labMs()+1']) {
    const changed = source.replaceAll(token, token === 'labMs()+1' ? 'labMs()+2' : String(Number(token)+1));
    assert.notEqual(source,changed);
    const mutant = await import('data:text/javascript;base64,'+Buffer.from(changed).toString('base64'));
    assert.throws(() => exercise(mutant.stockJobs),undefined,token);
  }
});
