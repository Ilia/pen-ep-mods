// #174 research probe (no verdict): the live-view replay and one start-up run on an E070 .BIN, summarised as JSON.
//   heavy.sh build/node/bin/node emulator/ep2/probe.mjs FILE.BIN [boot|app] [limit]
import { readFileSync } from 'node:fs';
import { unpack } from './oe.mjs';
import { replayLiveView } from './liveview.mjs';
import { runStartup } from './startup.mjs';

const [file, mode = 'boot', limit] = process.argv.slice(2);
const out = {};
try { out.liveView = replayLiveView(unpack(readFileSync(file)).blocks[0]); } catch (e) { out.liveView = { error: e.message.slice(0, 600) }; }
try {
  const r = runStartup(file, mode, limit && Number(limit));
  out.startup = {
    status: r.status, reason: r.reason, pc: r.pc, instructions: r.instructions, checkpoints: r.checkpoints,
    flashReads: r.flashReads?.slice(0, 12), flashCommands: r.flashCommands, syscalls: r.syscalls, interrupts: r.interrupts,
    console: r.console?.slice(-1500), mmioTail: r.mmioTail?.slice(-16), fault: r.fault, halt: r.halt, guiQueue: r.guiQueue,
    display: r.display && { writes: r.display.writes, glyphs: r.display.glyphs, bitmaps: r.display.bitmaps?.length },
    unmodelled: r.unmodelled, sdCommands: r.sdCommands, serialBytes: r.sioTx?.length,
  };
} catch (e) { out.startup = { error: e.message.slice(0, 1500) }; }
console.log(JSON.stringify(out, null, 1));
