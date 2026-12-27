// The pinned lab clears guest RAM above stock's end of loaded section A. A build with the #89 menu contract raises that end
// (imm32 at 0x6f1bb0c3), so the child workers get the end the image itself loads. A build that does not raise it keeps stock's.
import assert from 'node:assert/strict';
import { registerHooks } from 'node:module';
import { realpathSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

const stockEnd = 0x6f4be850, next = 0x6f50c000, immediate = 0x6f1bb0c3 - 0x6f191420;

export function loadedEnd(main) {
  const end = main.readUInt32LE(immediate);
  assert.ok(end >= stockEnd && end <= next, `section A end 0x${end.toString(16)}`);
  return end;
}

export function patchResident(src, end) {
  const span = '[0x6f34a000,0x6f4be850]';
  assert.equal(src.split(span).length, 2, 'unexpected pinned section list');
  return src.replace(span, `[0x6f34a000,${end}]`);
}

export async function withLoadedSections(main, run) {
  const end = loadedEnd(main);
  if (end === stockEnd) return await run();
  const {NODE_OPTIONS: options} = process.env;
  process.env.NODE_OPTIONS = `${options ?? ''} --import=${import.meta.url}`;
  process.env.E068_SECTION_A_END = String(end);
  try {
    return await run();
  } finally {
    delete process.env.E068_SECTION_A_END;
    if (options === undefined) delete process.env.NODE_OPTIONS; else process.env.NODE_OPTIONS = options;
  }
}

if (process.env.E068_SECTION_A_END && process.env.OM3_REPO) {
  const target = pathToFileURL(realpathSync(`${process.env.OM3_REPO}/firmware/ep1.mjs`)).href;
  const end = Number(process.env.E068_SECTION_A_END);
  registerHooks({load(url, context, load) {
    const result = load(url, context);
    return url === target ? {...result, source:patchResident(result.source.toString(), end)} : result;
  }});
}
