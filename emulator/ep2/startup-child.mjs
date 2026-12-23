// #174: child of startup.mjs. Registers the load hook that ports the lab's boot model to E070, then runs one boot.
//   node emulator/ep2/startup-child.mjs FILE.BIN [boot|app] [limit]      prints the report as JSON
import { readFileSync, realpathSync } from 'node:fs';
import { registerHooks } from 'node:module';
import { pathToFileURL } from 'node:url';
import { unpack } from './oe.mjs';
import { register } from './profile.mjs';
import { portBoot, LAB } from './e070-boot.mjs';
import * as cpu from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import * as it from '../../third_party/om-emu/emu/src/core/interp.mjs';
import * as mem from '../../third_party/om-emu/emu/src/core/mem.mjs';

const [file, mode = 'boot', limit] = process.argv.slice(2);
const dual = realpathSync(new URL(`../../${LAB}/tools/emulator/dual/`, import.meta.url));
const boot = pathToFileURL(`${dual}/boot.mjs`).href;
const profile = new URL('./profile.mjs', import.meta.url).href;
registerHooks({
  load(url, context, next) {
    const result = next(url, context);
    if (url !== boot) return result;
    return { ...result, source: portBoot(result.source.toString(), profile, undefined, { discover: process.env.E070_DISCOVER === '1' }) };
  },
});
const { boot: runBoot, applicationProbe } = await import(boot);
const { blocks, headers } = unpack(readFileSync(file));
register(blocks);
const input = { blocks, headers, core: { cpu, it, mem }, trace: process.env.E070_TRACE === '1', ...(limit ? { limit: Number(limit) } : {}) };
const report = mode === 'app'
  ? await applicationProbe({ ...input, batteryAdc: 900, usb: 'detached', keyInput: 'gpio' })
  : await runBoot(input);
delete report.overlay;
process.stdout.write(JSON.stringify(report));
