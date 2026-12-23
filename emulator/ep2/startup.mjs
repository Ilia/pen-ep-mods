// #174: the E070 start-up replay. A child process loads the pinned E-P1 lab's boot model (build/ep1-lab, Nostalgia-OM
// 8ca4f8f, tools/emulator/dual/boot.mjs) with its E068 constants rewritten to E070 by emulator/ep2/e070-boot.mjs, then
// boots the candidate from the first instruction of OE block 0. One child per run: om-emu's machine is a module singleton.
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { POLL } from './e070-boot.mjs';

const child = fileURLToPath(new URL('./startup-child.mjs', import.meta.url));

export function runStartup(file, mode = 'boot', limit = LIMIT, exec = spawnSync) {
  const args = [child, file, mode, ...(limit ? [String(limit)] : [])];
  const r = exec(process.execPath, args, { encoding: 'utf8', maxBuffer: 64 << 20, timeout: 600_000 });
  assert.ifError(r.error);
  assert.equal(r.status, 0, `start-up child: ${r.stderr}`);
  return JSON.parse(r.stdout);
}

// Stage 1 (boot): reset -> loader flash reads -> kernel. Every checkpoint the E070 table names must be reached in order,
// the flash reads must be fully backed by the container, and the run must end at the furthest point the model reaches
// on stock (the expected stop is part of the regression: a candidate that stops earlier, or anywhere else, fails).
export const LIMIT = 4_000_000;
export const EXPECTED = {
  boot: {
    checkpoints: ['reset', 'flash-init-return', 'e070-handler-register', 'kernel-kcb', 'kernel-cpu-local', 'icr-poll'],
    firstRead: { source: '0x4006ec00', destination: '0xaf190000', length: 0x1e1000 },
    reads: 7, status: 'blocked', reason: 'Instruction limit', stopIn: POLL,
  },
};

export function checkStartup(report, expected = EXPECTED.boot) {
  const names = report.checkpoints.map((p) => p.name);
  for (const [i, name] of expected.checkpoints.entries()) assert.equal(names[i], name, `checkpoint ${i}`);
  const first = report.flashReads[0];
  assert.deepEqual({ source: first?.source, destination: first?.destination, length: first?.length }, expected.firstRead, 'first flash read');
  assert.equal(first.backed, first.length, 'first flash read backed by the container');
  if (expected.status) assert.equal(report.status, expected.status, report.reason);
  if (expected.reason) assert.equal(report.reason, expected.reason);
  if (expected.minInstructions) assert.ok(report.instructions >= expected.minInstructions, `${report.instructions} instructions`);
  if (expected.reads) assert.equal(report.flashReads.length, expected.reads, 'flash reads');
  if (expected.stopIn) {
    const pc = parseInt(report.pc, 16);
    assert.ok(pc >= expected.stopIn[0] && pc <= expected.stopIn[1], `stop at ${report.pc}`);
  }
  return { summary: `${names.join(' > ')}; ${report.flashReads.length} flash reads; ${report.status}: ${report.reason} ` +
    `at ${report.pc} after ${report.instructions} instructions`, names };
}
