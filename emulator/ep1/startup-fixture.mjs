// E068 strict-start control flow with a deterministic DIV-overflow result.
// The instruction and all state are guest-produced. No key or setting is
// seeded. The report still records the assumed quotient and remainder.
import assert from 'node:assert/strict';
import { registerHooks } from 'node:module';
import { realpathSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

export function patchStartScenario(src) {
  const start = 'start:    {...detached},';
  assert.ok(src.includes('const camera = {...detached,divResult:0'), 'unexpected DIV experiment');
  assert.ok(src.includes(start), 'unexpected start scenario');
  return src.replace(start,'start:    {...detached,divResult:0,limit:38_000_000},');
}

// #42: every store of the GUI battery mark (the three `movbu d0,(0x60244873)` after a call of 0x6F37CFD2) during start-up, with
// the live-view flag and the BATTERY % row's storage at that moment, so the mark hook's conditions can be checked against the
// order the real start-up runs in (camera, overlays13: the stock icon still showed for 30 s after power-on).
const MARK_STORES = [0x6f3db3ab, 0x6f3ded61, 0x6f3deecc];
// #42 (camera, overlays15: the stock battery icon still shows at power-on with BATTERY % ON): with PEN_BATTERY_ROW=1 the
// rows' own getter (research_notes/E-P1 overlay toggles/src/rows.S, rows_get) reads BATTERY % (info 7040) as ON: at its
// `cmp 1,d0` after the saved-array read, d3 holds the id. The emulated camera has no saved settings, so this is the only
// way to start it with the row ON. And every OSD job drawn in the top-right corner (x >= 280, y < 24, where the stock
// icon is) is recorded, with its kind: 1 a glyph, 2 the copy the battery widget uses to save and restore its piece.
export const ROWS_CMP = 0x6f335c1e, BATTERY_ROW = 7040;
// #179: the character the FIRMWARE screen shows as the minor version digit, as the start-up left it (0xaf36da73, uncached).
export const VERSION_DIGIT = 0xaf36da73;
export function patchBootMarks(src) {
  const probes = '  const probes = [...points.keys()];';
  const call = '    checkpoint(pc);\n    locale?.(pc);\n';
  const glyph = '      out.glyphs++;\n';
  const copy = '        const dst = surfaces.get(target);\n';
  assert.ok(src.includes(probes), 'unexpected boot probes');
  assert.equal(src.split(call).length, 2, 'unexpected boot probe callback');
  assert.equal(src.split(glyph).length, 2, 'unexpected OSD glyph job');
  assert.equal(src.split(copy).length, 2, 'unexpected OSD copy job');
  const end = '    return {...report, status, reason, instructions';
  assert.equal(src.split(end).length, 2, 'unexpected end of the boot report');
  const corner = kind => `      if (x >= 280 && y < 24) (out.topRight ??= []).push({kind: ${kind}, x, y, w, rows, pointer: h(pointer), instruction: cpu.S.insns});\n`;
  return src.replace(probes, `  const probes = [...points.keys(), ${MARK_STORES.join(', ')}, ${ROWS_CMP}];\n  report.batteryMarks = [];`)
    .replace(call, `${call}    if (${JSON.stringify(MARK_STORES)}.includes(pc)) report.batteryMarks.push({pc: h(pc), instruction: S.insns,
      mark: R[0] & 255, liveView: mem.ld8(0x601f79ad), livePolling: report.guiQueue?.liveAt !== undefined});
    if (pc === ${ROWS_CMP} && process.env.PEN_BATTERY_ROW === '1' && (R[3] & 0xffff) === ${BATTERY_ROW}) R[0] = 1;\n`)
    .replace(end, `    report.versionDigit = String.fromCharCode(mem.ld8(${VERSION_DIGIT}));\n${end}`)
    .replace(glyph, glyph + corner(1))
    .replace(copy, corner(2) + copy);
}

export function routeStartup(fixture,url,result,boot) {
  if (url === boot) return {...result,source:patchBootMarks(result.source.toString())};
  if (url !== fixture) return result;
  return {...result,source:patchStartScenario(result.source.toString())};
}

if (process.env.OM3_REPO) {
  const fixture = pathToFileURL(realpathSync(
    `${process.env.OM3_REPO}/tools/emulator/dual/scenarios.mjs`)).href;
  const boot = pathToFileURL(realpathSync(`${process.env.OM3_REPO}/tools/emulator/dual/boot.mjs`)).href;
  registerHooks({
    load(url,context,next) {
      return routeStartup(fixture,url,next(url,context),boot);
    },
  });
}
