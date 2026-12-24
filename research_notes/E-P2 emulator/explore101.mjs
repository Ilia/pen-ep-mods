// #176 research: how far the E070 runs in the boot lab, with the stand-ins and refused accesses it met (evidence for the spec;
// nothing judges with it).   heavy.sh build/node/bin/node "research_notes/E-P2 emulator/explore101.mjs" [BIN] [--ms N] [--insns N]
import { openBody, cardImage } from '../../emulator/ep2/lab.mjs';
const args = process.argv.slice(2), opt = (n, d) => { const i = args.indexOf(n); return i < 0 ? d : args[i + 1]; };
const bin = args.find((a, i) => /\.BIN$/.test(a)) ?? 'firmware/OLY_E_070_1302_0000_0000.BIN';
const h8 = (v) => '0x' + (v >>> 0).toString(16);
const say = args.includes('--log') ? (s) => console.log(s) : null;
const cardOpt = opt('--card') ? { card: await cardImage(opt('--card')) } : {};
const { e, cpu, tasks } = await openBody(bin, { ...cardOpt, log: say, cam: args.includes('--cam') });
for (const w of (opt('--watch', '')).split(',').filter(Boolean)) { const [a, n] = w.split(':'), prev = e.hooks.get(parseInt(a, 16))?.fn; e.hook(parseInt(a, 16), n, (l, pc) => { console.log(`  [${n}] ${e.labMs().toFixed(2)} ${e.onCpu1 ? 'c1 ' : ''}${e.regs()}`); return prev?.(l, pc); }); }
if (args.includes('--mmio')) e.mmioLog = (d, a, s, v) => console.log(d, h8(a), h8(v), h8(cpu.R[cpu.PC]));
const t0 = Date.now();
let r;
try { r = e.run({ maxLabMs: Number(opt('--ms', 2000)), maxInsns: Number(opt('--insns', 2e9)), maxMs: Number(opt('--wall', 240000)) }); } catch (x) { r = { why: 'exception', message: String(x.stack).slice(0, 900) }; }
console.log('stop', JSON.stringify({ ...r, pc: h8(r.pc ?? 0) }), 'lab ms', e.labMs().toFixed(2), 'wall', Date.now() - t0, 'insns', cpu.S.insns);
console.log('regs', e.regs());
const c1 = e.m.cores.state(); console.log('cpu1', JSON.stringify({ ...c1, pc: h8(c1.pc) }), e.m.cores.problem()?.message ?? '');
console.log('console:\n' + e.console.slice(0, 6000));
console.log('hooks:', [...e.hooks.values()].filter((h) => h.count).map((h) => `${h.name} x${h.count}`).join(', '));
console.log('denied', e.denied.length, e.denied.slice(0, 12).map(([d, a, w, pc]) => `${d} ${h8(a)}/${w} pc ${h8(pc)}`).join('; '));
console.log('errlog', e.errLog.length, e.errLog.slice(0, 25).join('\n  '));
console.log('stderr', e.stderrTail(1200));
console.log('pins', [...e.pinReads].map(([k, n]) => `${h8(k)}x${n}`).join(' '));
console.log('timers', JSON.stringify(e.ktimer), 'gio', JSON.stringify(e.gioTimers.us));
console.log('front', JSON.stringify(e.front), 'cam', e.camLog.slice(0, 20).join('; '));
console.log('img', e.imgLog.length, e.imgLog.slice(0, 12).join('; '), 'osd', e.osd.runs, e.osd.cmds, e.osd.bitmaps, e.osd.log.slice(0, 4).join(' | '));
console.log('take', e.takeLog.slice(0, 60).join('\n  '));
console.log('events', e.evLog.length, e.evLog.slice(0, 30).map((x) => `${x[0].toFixed(1)}:${x[1]}`).join(' '));
if (args.includes('--tasks')) for (const c of [0, 1]) try { console.log('tasks', c, tasks(e, c).filter((t) => t.state !== 'DMT').map((t) => `${t.id.toString(16)}:${t.state}:${h8(t.entry)}`).join(' ')); } catch (x) { console.log('tasks', c, x.message); }
if (args.includes('--plain')) for (const [k, n] of e.seen) console.log(k, n.n, h8(n.v), 'pc', h8(n.pc));
const dump = opt('--dump', ''); for (const d of dump.split(',').filter(Boolean)) { const [a, n] = d.split(':'); console.log(a, Buffer.from(e.rd(parseInt(a, 16), Number(n))).toString('hex')); }
