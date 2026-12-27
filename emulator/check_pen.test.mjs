// Local positive and negative controls. Requires stock blocks from tools/oe.py unpack.
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import test from 'node:test';

const driver = fileURLToPath(new URL('./check_pen.mjs', import.meta.url));
function check(code, input, pass) {
  const result = spawnSync(process.execPath, [driver, code], { input, timeout: 20000, encoding: 'utf8' });
  assert.ifError(result.error);
  if (pass) {
    assert.equal(result.status, 0, result.stderr);
    assert.match(result.stdout, new RegExp(`PASS E${code}:`));
  } else {
    assert.equal(result.status, 1);
    assert.match(result.stderr, /AssertionError/);
    assert.doesNotMatch(result.stdout, /PASS/);
  }
}

// Change one real guest input at a time, in memory only.
for (const [code, version, base, changes] of [
  ['070', '1302', 0x6f181420, [0x6f40e774 + 175 * 4, 0x6f40e774 + 401 * 4, 0x6f40e774 + 431 * 4, 0x6f5dee78]],
  ['085', '1600', 0x6e601420, [0x6e9b2b60 + 169 * 4, 0x6e9b2b60 + 392 * 4, 0x6e9b2b60 + 425 * 4, 0x6e9f7900]],
  ['108', '1800', 0x7e101020, [0x7edf7bdc + 6, 0x7e22a023, 0x7e22a067, 0x7e796d64, 0x7e796d72]],
  ['126', '1100', 0x7d971020, [0x7e10aff3, 0x7e0919f2, 0x7e0919f1, 0x7e10b02e,
    ...[0x42, 0x89, 0x1b7, 0x327bcc + 270 * 4, 0x5e1650 + 44 * 4, 0x19fa10 + 10, 0x5ec39c + 6*4,
      0x8c8187, 0x901474, 0x4c42dd].map(offset => 0x7d971020 + offset)]],
]) {
  test(`E${code}: stock passes; altered guest data or dispatch fails`, () => {
    const main = readFileSync(new URL(`../build/OLY_E_${code}_${version}_0000_0000/b0.bin`, import.meta.url));
    check(code, main, true);
    for (const address of changes) {
      const damaged = Buffer.from(main);
      damaged[address - base] ^= 1;
      check(code, damaged, false);
    }
  });
}

test('unknown profiles and incomplete images are refused', () => {
  check('999', Buffer.alloc(16), false);
  check('085', Buffer.alloc(16), false);
  check('126', Buffer.alloc(16), false);
});

test('E126 stock container reaches the SRAM copy and returns the reference settings and sizes', () => {
  const result = spawnSync(process.execPath, [driver,'126','--stock','--json'], {
    encoding:'utf8', timeout:20000,
  });
  assert.equal(result.status, 0, result.stderr);
  const data = JSON.parse(result.stdout);
  assert.equal(data.hash, '14c68eba790445f4b33692a80eafd10b1265eb6633c1e180b6089c8c225fedbd');
  assert.equal(data.reset.stop, 0x7d9712a3);
  assert.equal(data.reset.instructions, 10192);
  assert.equal(data.reset.applicationStarted, false);
  assert.deepEqual(data.peaking, [{op:1,colour:1,mask:18},{op:2,colour:0,mask:2}]);
  assert.equal(data.defaults[270], 1);
  assert.deepEqual(data.crops[4].sizes[0], [4320,3456]);
  assert.deepEqual(data.crops[8].window, [252,288,3,4,98,0]);
  assert.equal(data.framing.length,9);
  assert.ok(data.framing.every(row=>row.matches));
  assert.deepEqual(data.framing[2],{id:3,width:320,height:180,left:0,top:30,matches:true});
  assert.deepEqual(data.framing[4],{id:5,width:300,height:240,left:10,top:0,matches:true});
  assert.equal(data.tones[0][3], 1763);
  assert.equal(data.exif[2].count, 24);
});

test('E126 framing rejects stale dimensions and off-centre rectangles independently of menu sizes',()=>{
  const main=readFileSync(new URL('../build/OLY_E_126_1100_0000_0000/b0.bin',import.meta.url));
  for(const [id,values] of [[6,[278,240,21,0]],[7,[288,236,16,2]],[8,[320,228,1,6]],[3,[320,180,0,31]]]) {
    const input=Buffer.from(main);
    values.forEach((v,i)=>input.writeUInt16LE(v,0x5ec3c4+10*id+2+2*i));
    const result=spawnSync(process.execPath,[driver,'126','--check-framing'],{input,encoding:'utf8',timeout:20000});
    assert.equal(result.status,1);
    assert.match(result.stderr,new RegExp(`framing mismatch: .*"id":${id},`));
  }
});

const updater = version => new URL(`../build/e-pl8-v27-crops-display-${version}/card/DCOLYMP/E1269999.BIN`, import.meta.url);
test('E126 immediate review fits both areas and preserves the mode override', {
  skip: !existsSync(updater(3)) || !existsSync(updater(4)),
}, async () => {
  const { readBin } = await import('../third_party/om-emu/emu/host/boot.mjs');
  const { MODELS } = await import('../third_party/om-emu/emu/src/fw/models.mjs');
  MODELS.E126 = {rom_len:0x11fffc0};
  const [before, after] = [3,4].map(version => {
    const input = readBin(fileURLToPath(updater(version)), 'E126').rom;
    const result = spawnSync(process.execPath, [driver,'126','--json','--check-framing'],
      {input, encoding:'utf8', timeout:20000});
    assert.equal(result.status, 0, result.stderr);
    return JSON.parse(result.stdout).review;
  });
  assert.deepEqual(before[7].full, [576,480]);
  assert.deepEqual(before[7].secondary, [576,480]);
  assert.deepEqual(before[7].display, [576,436]);
  const sizes = [[640,436,480],[640,436,480],[640,387,426],[640,327,360],[480,436,480],
    [600,436,480],[640,290,320],[640,214,236],[640,249,274],[360,436,480],[640,436,480],[640,436,480]];
  for (const [i,[width,h,full]] of sizes.entries()) {
    const id = i === 11 ? 255 : i;
    assert.deepEqual(after[i], {id, display:[width,h], full:[width,full],
      secondary:[width,full], override:[640,436]});
    if (![6,7,8].includes(id)) assert.deepEqual(after[i], before[i]);
  }
});
