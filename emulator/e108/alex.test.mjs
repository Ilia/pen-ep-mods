import assert from 'node:assert/strict';
import test from 'node:test';
import { attachAlex } from './alex.mjs';

function device() {
  const gio = { read: a => a };
  const e = {
    blocks: new Map([[0x9a1, { dev: gio }], [0x986, {}]]),
    store: new Map(),
    block(base, name, dev) { assert.equal(base, 0x9a800000); this.dma = dev; },
    rd(start, size) {
      assert.equal(start, 0xbef2d000);
      assert.equal(size, 8);
      return Buffer.from('fffffffff0011123', 'hex');
    },
  };
  const uploads = attachAlex(e);
  const bus = e.blocks.get(0x986).dev;
  const exchange = bytes => bytes.map(byte => {
    bus.write(0x98600018, byte);
    return bus.read(0x98600008);
  });
  return { e, gio, bus, uploads, exchange };
}

test('E108: Alex serial readback follows the transmitted bytes and register', () => {
  const { gio, bus, exchange } = device();
  assert.equal(gio.read(0x9a100ca0), 16);
  assert.equal(gio.read(0x9a100ca4), 0x9a100ca4);
  assert.equal(bus.read(0x9860000c), 1);
  assert.equal(bus.read(0x98600010), undefined);
  assert.deepEqual(exchange([0xf5, 4, 0, 0, 0xa0]), [32, 0xf5, 0, 0, 0]);
  assert.deepEqual(exchange([0xe5, 1, 2, 3, 4]), [32, 0xe5, 0, 0, 0]);
  bus.write(0x98600014, 0);
  assert.deepEqual(exchange([0x65, 9, 8, 7, 6]), [32, 0x65, 1, 2, 3]);
  assert.deepEqual(exchange([0x75, 0, 0, 0, 0]), [32, 0x75, 4, 0, 0]);
});

test('E108: Alex DMA checks the transfer and sums actual big-endian words with carry', () => {
  const { e, uploads, exchange } = device();
  const load = () => e.dma.write(0x9a800030, 5);
  assert.equal(e.dma.read(0x9a800044), undefined);
  e.store.set(0x9a800034, 0xbef2d000);
  for (const n of [0, 6, 0x18cc4]) {
    e.store.set(0x9a80003c, n);
    assert.throws(load, /DMA size/);
  }
  e.store.set(0x9a80003c, 8);
  assert.throws(load, /DMA end/);
  e.store.set(0x9a800038, 0xbef2d008);
  assert.throws(load, /DMA stride/);
  e.store.set(0x9a800040, 8);
  e.dma.write(0x9a800030, 1);
  e.dma.write(0x9a800034, 4);
  assert.deepEqual(uploads, []);
  load();
  assert.deepEqual(uploads, [[0xbef2d000, 8, 0xf0011122]]);
  assert.equal(e.dma.read(0x9a800044), 0x30);
  assert.equal(e.dma.read(0x9a800040), undefined);
  assert.deepEqual(exchange([0x66, 0, 0, 0, 0]), [32, 0x66, 0x22, 0x11, 0]);
  assert.deepEqual(exchange([0x67, 0, 0, 0, 0]), [32, 0x67, 1, 0xf0, 0]);
});
