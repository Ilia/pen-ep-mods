// #134 finding 2026-12-26: which ADC input is the mode dial, and which level is which mode: start with one input at a level, read setting 35
// (shooting mode) in live view.   heavy.sh build/node/bin/node "research_notes/E-P2 emulator/dial.mjs" [CHANNEL,..] [LEVEL,..]
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { openLab, stopAtIdle, callAt, A, CALL } from '../../emulator/ep2/live.mjs';
const [ch, lv] = process.argv.slice(2);
if (process.env.ONE) {
  const lab = await openLab('firmware/OLY_E_070_1302_0000_0000.BIN');
  lab.e.adc[Number(ch)] = Number(lv);
  const r = lab.e.run({ maxLabMs: 1000, maxMs: 1e6 }); stopAtIdle(lab);
  console.log(`input ${ch} level ${lv}: ${r.why}, setting 35 = ${callAt(lab, A.info, CALL.info, { 0: 35 }).d0}`);
} else for (const c of (ch ?? '0,2,5,6,7').split(',')) for (const l of (lv ?? '30,300,700,1000').split(','))
  process.stdout.write(spawnSync(process.execPath, [fileURLToPath(import.meta.url), c, l], { env: { ...process.env, ONE: '1' }, encoding: 'utf8' }).stdout);
