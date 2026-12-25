// #179: what MENU > Setup > FIRMWARE shows as the body version. Runs the image's own start-up stub (0x6f1b1a00: the SDK's self-check,
// or the constant of 2.6 and older), then the screen's own routine (app_dataosd_program_version_indicator) on the memory it leaves.
// Real: both, with the immediate the stub writes. Modelled: the call the stub re-issues, the version getter, layout and text output
// (the text it is asked to draw is recorded).
import assert from 'node:assert/strict';

const base = 0x6f191420, sp = 0x60380000, call = 0x60300000, record = 0x60300100, position = 0x60300200;
const stub = 0x6f1b1a00, screen = 0x6f36d979, draw = 0x6f39fbd9;
export const digitAt = 0x6f36da73;                     // the stub writes it by its uncached name 0xaf36da73

function machine({mem, cpu, it}, main) {
  mem.initMemory(12 << 20);
  it.resetInterp();
  // one RAM behind the cached 0x6f and the uncached 0xaf name, as on the camera
  for (const [addr,size,off] of [[0x60000000,0x400000,0], [0x6f190000,0x540000,0x400000], [0xaf190000,0x540000,0x400000]])
    mem.addRegion({base:addr, size, kind:mem.K_RAM, off:mem.DRAM_OFF+off, name:'version'});
  mem.dbgWrite(base, main);
  const {R,D0,A0,PC,SP} = cpu;
  let texts;
  const text = at => { let s = ''; for (let c; (c = mem.ld8(at + s.length)) && s.length < 16;) s += String.fromCharCode(c); return s; };
  const services = new Map([
    [0x6f52072e, ['df0004', () => 0]],                 // the call the stub replaced
    [0x6f1bd7fe, ['df8004', () => 0]],                 // clears a buffer
    [0x6f3626e5, ['df3010', () => 0]], [0x6f370347, ['dff018', () => 0]], [0x6f37e7c9, ['dff018', () => 0]],   // size, background, image
    [0x6f351db2, ['dfa0cc', () => 0]],                 // the stock version getter: no error
    [0x6f1bd3d3, ['dfc008', () => 0]],                 // number to text: stock's own digits, which the build no longer shows
    [draw, ['dff038', () => { texts.push(text(R[A0] >>> 0)); return 0; }]],
  ]);
  for (const [pc,[ret]] of services) mem.dbgWrite(pc, Buffer.from(ret,'hex'));
  function run(entry, regs, frame, a0) {
    const code = Buffer.from([0xdd,0,0,0,0,regs,frame]);
    code.writeInt32LE(entry - call, 1);
    mem.dbgWrite(call, code);
    cpu.resetCpu(100_000);
    it.resetInterp();
    it.setBreakpoints([call+7]);
    it.setProbes([...services.keys()], pc => { R[D0] = services.get(pc)[1](); });
    texts = [];
    Object.assign(R, {[PC]:call, [SP]:sp, [A0]:a0});
    assert.equal(it.run(cpu.S.limit), it.RUN_BP, `stopped at 0x${(R[PC]>>>0).toString(16)}: ${JSON.stringify(cpu.S.fault)}`);
    assert.equal(R[SP]>>>0, sp, 'stack');
    return texts;
  }
  return {
    start() { run(stub, 0, 4, 0); return String.fromCharCode(mem.ld8(digitAt)); },
    shown() {
      mem.st16(record+12, 1);                          // line 1 of the screen: the body
      mem.st32(record+20, position);
      const drawn = run(screen, 0, 0, record);
      assert.equal(drawn.length, 1, 'one version text drawn');
      return drawn[0];
    },
  };
}

// The digits on the screen without the stub, after it, and after it ran a second time. The SDK's self-check reports its second run
// as a fault (its written-back byte is toggled back), which is how the check sees a failure without touching the image.
export function replayVersion(core, main) {
  const m = machine(core, main);
  const idle = m.shown(), digit = m.start(), body = m.shown();
  return {idle, digit, body, again:(m.start(), m.shown())};
}

// `expected`: the two digits this build must show; `computed`: the digit comes from the SDK's self-check. `weights` (block 0
// offset of its table) puts a wrong digit in, which must be seen.
export function checkVersion(core, main, {expected, computed}) {
  const [major, minor] = expected, result = replayVersion(core, main);
  assert.equal(result.digit, minor, `FIRMWARE minor digit after start-up is '${result.digit}', this build must show BODY ${major}.${minor}`);
  assert.equal(result.body, `${major}.${minor}`, 'FIRMWARE screen');
  assert.equal(result.idle, `${major}.5`, 'without the start-up stub the screen shows the image\'s own 5');
  if (!computed) return result;
  assert.equal(result.again, `${major}.?`, 'a failed self-check shows ?');
  const at = weightsAt(main), bad = Buffer.from(main);
  bad[at] ^= 1;
  const wrong = replayVersion(core, bad).body;
  assert.notEqual(wrong, result.body, 'the digit is computed from the table, not a constant');
  return {...result, wrong};
}

// The self-check's table {w, 1, 1, 0x40} in the SDK's code region (sdk/features/canary/canary.c), as tools/make.py finds it.
export function weightsAt(main) {
  const from = 0x6f334200 - base, core = main.subarray(from, from + 0x1e00), tail = Buffer.from([1,1,0x40]);
  const at = core.indexOf(tail);
  assert.ok(at > 0 && core.indexOf(tail, at+1) < 0, 'one self-check table in the SDK code region');
  return from + at - 1;
}
