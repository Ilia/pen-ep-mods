// #176 research: the live-view cells sampled at every pass of the wait wrapper; prints each change with its writer's pc where the
// cell's writes are watched by polling (evidence for the spec's live readings).   heavy.sh node "...cells.mjs" [ms] [pins k:v,..]
import { openLab, readCells, A, callAt, stopAtIdle, CALL } from '../../emulator/ep2/live.mjs';
const lab = await openLab('firmware/OLY_E_070_1302_0000_0000.BIN', {}), { e, cpu } = lab, h = (v) => (v >>> 0).toString(16);
let last = {}, passes = 0, bases = [];
const calls = {};
for (const [pc, n] of [[0x6F54E2EF, 'show'], [0x6F54F803, 'gate'], [0x6F5594CB, 'draw'], [A.battMark, 'mark'], [0x6F3A4B47, 'setLayout'], [0x6F54E3E1, 'state']]) e.hook(pc, n, () => { const k = `${n}(${cpu.R[0]}) from ${h(cpu.R[cpu.MDR])}`; calls[k] = (calls[k] ?? 0) + 1; if (calls[k] === 1) console.log(e.labMs().toFixed(1), k); });
e.hook(A.lvWait, 'w', () => { passes++; const c = readCells(e), d = Object.keys(c).filter((k) => c[k] !== last[k]); if (d.length && (passes < 90 || d.some((k) => k !== 'frameIdx'))) console.log(e.labMs().toFixed(1), d.map((k) => `${k}=${c[k]}`).join(' '), 'shown', h(e.store.get(A.displayBase) ?? 0)); last = c; });
e.run({ maxLabMs: Number(process.argv[2] ?? 4000), maxMs: 1e6 });
console.log('passes', passes, 'calls', calls);
if (stopAtIdle(lab)) console.log('gate', callAt(lab, 0x6F54F803, [0x80, 8]), 'state', callAt(lab, 0x6F54E3E1, [0, 0]), 'lcd', callAt(lab, 0x6F55E9CA, [0x80, 16]));
