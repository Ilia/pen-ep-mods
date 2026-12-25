// #179 on the E-P2: what MENU > Setup > FIRMWARE shows as the body version. Runs the image's own start-up stub (0x6F1B1A00: the SDK's
// self-check, or area_base's constant), then the screen's own routine (app_dataosd_program_version_indicator, E070 0x6F395ADF, the twin
// of E-P1 0x6F36D979 over its 0x1C0 bytes) on the memory it leaves. Port of emulator/ep1/version.mjs. Real: both, with the immediate the
// stub writes. Modelled (each the twin of the E-P1's service): the call the stub re-issues, the version getter, layout and text output
// (the text it is asked to draw is recorded).
import assert from 'node:assert/strict';
import { BASE, core, load, services } from './machine.mjs';

const { cpu, it, mem } = core, { R, D0, A0, PC } = cpu;
const SPV = 0x60780000, CALL = 0x60700000, RECORD = 0x60700100, POSITION = 0x60700200;
export const V = { stub: 0x6F1B1A00, screen: 0x6F395ADF, draw: 0x6F3C88BD, digitAt: 0x6F395BD9, majorAt: 0x6F395BCD, core: 0x6F340400 };

function machine(main) {
  load(main);
  let texts = [];
  const text = (at) => { let s = ''; for (let c; (c = mem.ld8(at + s.length)) && s.length < 16;) s += String.fromCharCode(c); return s; };
  const svc = services([
    [0x6F54DB08, 'df0004', () => 0],                   // the call the stub replaced (UPDATE_CHECK_NEXT)
    [0x6F1BE5B4, 'df8004', () => 0],                   // clears a buffer (E-P1 0x6F1BD7FE)
    [0x6F38A5C3, 'df3010', () => 0], [0x6F398495, 'dff018', () => 0], [0x6F3A6B81, 'dff018', () => 0],   // size, background, image
    [0x6F378EE0, 'dfa0cc', () => 0],                   // the stock version getter: no error
    [0x6F1BE189, 'dfc008', () => 0],                   // number to text: stock's own digits, which the build no longer shows
    [V.draw, 'dff038', () => { texts.push(text(R[A0] >>> 0)); return 0; }],
  ]);
  function run(entry, frame, a0) {
    const code = Buffer.from([0xdd, 0, 0, 0, 0, 0, frame]);
    code.writeInt32LE((entry - CALL) | 0, 1);
    mem.dbgWrite(CALL, code);
    cpu.resetCpu(100_000);
    it.resetInterp();
    it.setBreakpoints([CALL + 7]);
    it.setProbes([...svc.keys()], (pc) => { R[D0] = svc.get(pc).fn(); });
    texts = [];
    Object.assign(R, { [PC]: CALL, [cpu.SP]: SPV, [A0]: a0 });
    assert.equal(it.run(cpu.S.limit), it.RUN_BP, `stopped at 0x${(R[PC] >>> 0).toString(16)}: ${JSON.stringify(cpu.S.fault)}`);
    assert.equal(R[cpu.SP] >>> 0, SPV, 'stack');
    return texts;
  }
  return {
    start() { run(V.stub, 4, 0); return String.fromCharCode(mem.ld8(V.digitAt)); },
    shown() {
      mem.st16(RECORD + 12, 1);                        // line 1 of the screen: the body
      mem.st32(RECORD + 20, POSITION);
      const drawn = run(V.screen, 0, RECORD);
      assert.equal(drawn.length, 1, 'one version text drawn');
      return drawn[0];
    },
  };
}

// the digits on the screen without the stub, after it, and after it ran a second time (the self-check reports its second run as a fault)
export function replayVersion(main) {
  const m = machine(main);
  const idle = m.shown(), digit = m.start(), body = m.shown();
  return { idle, digit, body, again: (m.start(), m.shown()) };
}

// The self-check's table {w, 1, 1, 0x40} in the SDK's code region of the E-P2 (sdk/bodies/e070/layout.toml core), as tools/make.py finds it
export function weightsAt(main) {
  const from = V.core - BASE, region = main.subarray(from, from + 0x1e00), tail = Buffer.from([1, 1, 0x40]);
  const at = region.indexOf(tail);
  assert.ok(at > 0 && region.indexOf(tail, at + 1) < 0, 'one self-check table in the SDK code region');
  return from + at - 1;
}
// the SDK's start-up stub is in the image: `call sdk_init` (dd) first, not area_base's `mov imm8,d0`
export const computes = (main) => main[V.stub - BASE] === 0xdd;

// `expected`: the two digits the build must show (a test build of 2.7 shows 2.6, the final 2.7: #179)
export function checkVersion(main, expected) {
  const [major, minor] = expected, result = replayVersion(main);
  assert.equal(result.digit, minor, `FIRMWARE minor digit after start-up is '${result.digit}', this build must show BODY ${major}.${minor}`);
  assert.equal(result.body, `${major}.${minor}`, 'FIRMWARE screen');
  assert.equal(result.idle, `${major}.5`, 'without the start-up stub the screen shows the image\'s own 5');
  if (!computes(main)) return result;
  assert.equal(result.again, `${major}.?`, 'a failed self-check shows ?');
  const bad = Buffer.from(main);
  bad[weightsAt(main)] ^= 1;
  const wrong = replayVersion(bad).body;
  assert.notEqual(wrong, result.body, 'the digit is computed from the table, not a constant');
  return { ...result, wrong };
}

// Broken images the check must refuse: a wrong first weight (another digit), a stub that writes beside the digit (the image's own 5), a
// major digit of 3. A stub the start-up never reaches is the lab row's to see (check_e070_live.mjs: the digit after the start-up)
export const BROKEN = {
  'a wrong weight in the self-check': (b) => { b[weightsAt(b)] ^= 3; },
  'the stub writes the byte beside the digit': (b) => { const at = b.indexOf(Buffer.from('fc82d95b39af', 'hex'), V.stub - BASE); assert.ok(at >= 0 && at < V.stub - BASE + 0x20); b[at + 2] = 0xd8; },
  'major digit 3': (b) => { b[V.majorAt - BASE] = 0x33; },
};
export function selfTest(main, stockMain, expected) {
  return Object.entries(BROKEN).map(([name, change]) => {
    const b = Buffer.from(main); change(b, stockMain);
    assert.throws(() => checkVersion(b, expected), { name: 'AssertionError' }, `accepted: ${name}`);
    return name;
  });
}
