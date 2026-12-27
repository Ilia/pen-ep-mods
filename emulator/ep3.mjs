#!/usr/bin/env node
// E-P3 firmware lab. The optional card is a RAM copy of a host folder.
import assert from 'node:assert/strict';
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { createInterface } from 'node:readline/promises';
import { parseArgs } from 'node:util';
import { folderTree, readState, writePng, writeState } from '../third_party/om-emu/emu/host/boot.mjs';
import { buildFat16 } from '../third_party/om-emu/emu/src/boot/e101card.mjs';
import { STOCK } from './check_e085_lv.mjs';
import { aspects, boot, capture, checkGeometry, display, KEYS, press } from './e085/session.mjs';

const { values, positionals } = parseArgs({ allowPositionals: true, options: {
  bin: { type: 'string', default: STOCK }, out: { type: 'string', default: 'build/ep3-session' },
  card: { type: 'string' }, state: { type: 'string' },
  interactive: { type: 'boolean', short: 'i' }, help: { type: 'boolean', short: 'h' },
} });
const choices = Object.keys(KEYS).join(' ');
if (values.help) {
  console.log(`ep3.mjs [--bin E085.BIN] [--out DIR] [--card DIR] [--state FILE] [-i] [KEY ...]\nKeys: ${choices}\n-i: read more keys from the terminal; type quit to exit.`);
} else {
  const tree = values.card ? folderTree(values.card) : null;
  // A card without a DCIM directory gives [HLS]: Media Error on stock 1.6.
  if (tree && !tree.entries.some(k => k.name.toUpperCase() === 'DCIM')) {
    tree.entries.push({ name: 'DCIM', dir: { entries: [] } });
  }
  const card = tree ? buildFat16(tree, { label: 'E085EMU' }).img : undefined;
  const saved = values.state ? readState(values.state) : null;
  if (saved) assert.equal(saved.model, 'E085', 'expected E085 session state');
  const lab = await boot(values.bin, { card, flashState: saved?.banks });
  const list = aspects(lab);
  checkGeometry(lab, list);
  console.log(`E-P3 MAIN ${lab.fw.sha256}\nAspect codes and large JPEG sizes:`, list);
  mkdirSync(values.out, { recursive: true });
  let index = 0;
  function snapshot(key) {
    const { pixels, ...data } = capture(lab);
    const prefix = join(values.out, `${String(index++).padStart(3, '0')}-${key}`);
    const frame = display(lab.e, pixels);
    writePng(`${prefix}.png`, frame);
    writeFileSync(`${prefix}.pgm`, Buffer.concat([Buffer.from('P5\n720 480\n255\n'), pixels]));
    console.log(prefix, JSON.stringify({ ...data, planes: frame.stats }));
  }
  function send(keys) {
    for (const key of keys) {
      const name = key.toUpperCase();
      press(lab, name);
      snapshot(name);
    }
  }
  snapshot('BOOT');
  send(positionals);
  if (values.interactive) {
    console.log(`Keys: ${choices} or quit`);
    const terminal = createInterface({ input: process.stdin, output: process.stdout });
    try {
      for await (const line of terminal) {
        const text = line.trim().toUpperCase();
        if (text === 'QUIT') break;
        if (!text) continue;
        const keys = text.split(/\s+/);
        if (keys.every((k) => Object.hasOwn(KEYS, k))) send(keys);
        else console.log(`Keys: ${choices} or quit`);
      }
    } finally { terminal.close(); }
  }
  if (card) console.log(`SD blocks: ${lab.e.card.reads} read, ${lab.e.card.writes} written in memory`);
  if (values.state) {
    assert.ok(lab.e.bankSaveSeen, 'settings banks unavailable');
    writeState(values.state, { model: 'E085', banks: lab.e.flashStateDoc() });
  }
}
