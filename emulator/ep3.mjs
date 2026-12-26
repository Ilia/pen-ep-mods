#!/usr/bin/env node
// E-P3 firmware lab. Run from the repository root. No SD card or persistent camera state.
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { createInterface } from 'node:readline/promises';
import { parseArgs } from 'node:util';
import { STOCK } from './check_e085_lv.mjs';
import { aspects, boot, capture, checkNative, KEYS, press } from './e085/session.mjs';

const { values, positionals } = parseArgs({ allowPositionals: true, options: {
  bin: { type: 'string', default: STOCK }, out: { type: 'string', default: 'build/ep3-session' },
  interactive: { type: 'boolean', short: 'i' }, help: { type: 'boolean', short: 'h' },
} });
const choices = Object.keys(KEYS).join(' ');
if (values.help) {
  console.log(`ep3.mjs [--bin E085.BIN] [--out DIR] [-i] [KEY ...]\nKeys: ${choices}\n-i: read more keys from the terminal; type quit to exit.`);
} else {
  const lab = await boot(values.bin);
  const { writePng } = await import('../third_party/om-emu/emu/host/boot.mjs');
  const { compose } = await import('../third_party/om-emu/emu/src/boot/e101screen.mjs');
  const list = aspects(lab);
  checkNative(list);
  console.log(`E-P3 MAIN ${lab.fw.sha256}\nAspect codes and large JPEG sizes:`, list);
  mkdirSync(values.out, { recursive: true });
  let index = 0;
  function snapshot(key) {
    const { pixels, ...data } = capture(lab);
    const prefix = join(values.out, `${String(index++).padStart(3, '0')}-${key}`);
    const frame = compose(lab.e);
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
}
