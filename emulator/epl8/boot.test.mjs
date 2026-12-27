import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { listFat } from '../../third_party/om-emu/emu/src/boot/e101card.mjs';

const boot = fileURLToPath(new URL('./boot.mjs', import.meta.url));
const stock = new URL('../../firmware/OLY_E_126_1100_0000_0000.BIN', import.meta.url);

function run(t, args, input = '') {
  const dir = mkdtempSync(join(tmpdir(), 'e126-'));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const png = join(dir, 'screen.png');
  const result = spawnSync(process.execPath, [boot, png, ...args], {
    input, encoding: 'utf8', timeout: 180000,
  });
  assert.ifError(result.error);
  return { ...result, png };
}

test('E126 rejects unknown keys before creating a frame', t => {
  const result = run(t, ['UNKNOWN']);
  assert.notEqual(result.status, 0);
  assert.match(result.stderr, /Unknown key: UNKNOWN/);
  assert.equal(existsSync(result.png), false);
});

test('E126 rejects missing, truncated and conflicting session files', t => {
  for (const [args, message] of [
    [['--save-card', 'unused.img'], /requires --card/],
    [['--settings', boot], /Expected E126 settings banks/],
    [['--card', boot], /Expected a 64 MiB SD image/],
    [['--save-settings', boot], /Already exists/],
    [['--settings', boot, '--save-settings', boot], /separate input and output/],
    [['--candidate', '../other'], /e-pl8-/],
  ]) {
    const result = run(t, args);
    assert.notEqual(result.status, 0);
    assert.match(result.stderr, message);
    assert.equal(existsSync(result.png), false);
  }
});

const fnCard = new URL('../../build/e-pl8-v27-fn/card/DCOLYMP/E1269999.BIN', import.meta.url);
const fnMenu = ['MENU','DOWN','DOWN','DOWN','RIGHT','DOWN','RIGHT','RIGHT','RIGHT'];
const fnArgs = ['--candidate','e-pl8-v27-fn','--card','blank'];
const cropFn = 'e-pl8-v27-crops-fn';
const directFn = 'e-pl8-v27-crops-fn-2';
const directFilm = 'e-pl8-v27-crops-fn-film';
const updater = name=>new URL(`../../build/${name}/card/DCOLYMP/E1269999.BIN`,import.meta.url);
const cropFnCard = updater(cropFn);
for (const name of [cropFn,directFilm]) {
  test(`Crop Fn: ${name} native aspect changes reach live frames and wrap after reboot`,
    {skip:!existsSync(updater(name))}, t=>checkNativeAspect(t,name));
}
function checkNativeAspect(t,name) {
  const dir = mkdtempSync(join(tmpdir(),'e126-crop-fn-'));
  t.after(()=>rmSync(dir,{recursive:true,force:true}));
  const banks = join(dir,'settings');
  const args = ['--candidate',name,'--native','--card','blank'];
  const result = run(t,[...args,'--save-settings',banks,...fnMenu,...Array(9).fill('DOWN'),
    'OK','MENU','MENU','MENU','HALF',...Array(8).fill('FN')]);
  assert.equal(result.status,0,result.stderr);
  const frames = result.stdout.trim().split('\n').map(line=>JSON.parse(line));
  const sizes = [[1,640,436],[3,640,326],[2,640,386],[4,480,436],[9,360,436],
    [5,600,436],[6,640,290],[8,640,248],[7,640,214]];
  for (const [i,[id,w,h]] of sizes.entries()) {
    const frame = frames.at(i-9);
    assert.deepEqual(frame.aspectBanks,[id,id]);
    assert.deepEqual(frame.live.through,[id,320,218,w,h]);
  }
  const restored = run(t,[...args,'--settings',banks,'FN','FN']);
  assert.equal(restored.status,0,restored.stderr);
  const after = restored.stdout.trim().split('\n').map(line=>JSON.parse(line));
  assert.deepEqual(after.map(f=>f.aspectBanks),[[7,7],[1,1],[3,3]]);
}

for (const candidate of [directFn,directFilm]) {
  const card = updater(candidate);
  test(`Direct Fn: ${candidate} opens the choices and preserves ordinary OK`, {skip:!existsSync(card)}, t=>{
    const dir = mkdtempSync(join(tmpdir(),'e126-direct-'));
    t.after(()=>rmSync(dir,{recursive:true,force:true}));
    const banks = join(dir,'banks'), grid = join(dir,'grid');
    function session(...args) {
      const result = run(t,['--candidate',candidate,'--card','blank',...args]);
      assert.equal(result.status,0,result.stderr);
      return result.stdout.trim().split('\n').map(line=>JSON.parse(line));
    }
    // The reference is the stock Flat selector reached by OK on the grid tile.
    const flat = '59f72d231882f341bf3368eff5b0400eaf9698745aab9df48aec99fdce6f1eb0';
    const strip = session('--save-settings',banks,...fnMenu,...Array(10).fill('DOWN'),
      'OK','MENU','MENU','MENU','FN','RIGHT','OK','FN','WAIT','OK','OK','WAIT');
    assert.deepEqual(strip.at(-8).keyEvents,[0x0200000b,0x0201000b,0x02000004,0x02010004]);
    assert.equal(strip.at(-7).sha256,flat);
    assert.equal(strip.at(-5).sha256,flat);
    assert.equal(strip.at(-1).sha256,'90723618c486e5ad827fc57214d43b0c5dadbc1de2bf6cc11ce8051f139b0999');
    // Replay the five settings bytes changed by selecting SCP only in Custom D.
    const saved = readFileSync(banks);
    saved[0x101ae]=2;
    saved[0x2070c]=saved[0x22e34]=0;
    saved[0x20710]=saved[0x22e35]=1;
    writeFileSync(grid,saved);
    const panel = session('--settings',grid,'OK','WAIT','MENU','MENU','FN','WAIT','OK','OK','WAIT');
    assert.equal(panel[2].sha256,'8ae5a2d0520f3eeb44bd06cadf666fee1c1758177ed4a57abc9f066afba48a4a');
    assert.equal(panel[5].sha256,flat);
    assert.equal(panel[6].sha256,flat);
    assert.equal(panel.at(-1).sha256,panel[2].sha256);
  });
}

test('Direct film: six English labels and confirmed CINE 800', {skip:!existsSync(updater(directFilm))}, t=>{
  const result = run(t,['--candidate',directFilm,'--card','blank',
    'MENU','UP','RIGHT','DOWN','RIGHT','DOWN','OK','MENU',
    ...fnMenu,...Array(10).fill('DOWN'),'OK','MENU','MENU','MENU',
    'FN',...Array(12).fill('RIGHT'),'OK','FN','WAIT']);
  assert.equal(result.status,0,result.stderr);
  const frames = result.stdout.trim().split('\n').map(line=>JSON.parse(line));
  assert.deepEqual(frames.slice(-9,-3).map(f=>f.sha256),[
    'cb3cba955084f5f5c4247a485ecac93065c913ca845cd56d1784cfb8e25883b3',
    '0ed88274d51a194317c75173e1916769053a77429c21416e48051bf9ebede5c3',
    'f707aae58b5f80348859caa4051a526cd27e955fb6092bc3bc0e475dccadb64e',
    '58f519efad4cc831bcc97f21ce259328b5638a0a8329667b678fb4d16ce37ea8',
    '44d4ae1b8edf7f9e9276f4b01fbdc5ed7912ca933bc96062e0d42ecfc3d9c052',
    'af9100a276d1862aac331f2054b793df32947d4bbc5a556506f439fdc3f76c55',
  ]);
  assert.equal(frames.at(-1).sha256,'8a82df03ea9d996d2773077b1d07ba5574c8e86fb5e4247e919ff8fbca33d1e6');
});

const integration = 'e-pl8-v27-integration-1';
const integrationCard = new URL(`../../build/${integration}/card/DCOLYMP/E1269999.BIN`,import.meta.url);
test('Integrated Fn cycles all nine aspects in both banks', {skip: !existsSync(integrationCard)}, t => {
  const result = run(t,['--candidate',integration,'--card','blank',...fnMenu,...Array(9).fill('DOWN'),
    'OK','MENU','MENU','MENU',...Array(10).fill('FN')]);
  assert.equal(result.status,0,result.stderr);
  const frames = result.stdout.trim().split('\n').map(line=>JSON.parse(line));
  assert.deepEqual(frames.slice(-11).map(f=>f.aspectBanks),
    [1,3,2,4,9,5,6,8,7,1,3].map(id=>[id,id]));
});

const builtInExif = 'e-pl8-v27-crops-exif';
const rawExif = 'e-pl8-v27-crops-exif-2';
for (const candidate of ['e-pl8-v27-film','e-pl8-v27-crops-film',builtInExif,rawExif,'e-pl8-v27-crops-sd-exif',integration]) {
  const card = new URL(`../../build/${candidate}/card/DCOLYMP/E1269999.BIN`,import.meta.url);
  test(`${candidate}: six English Live Control labels in M`, {skip: !existsSync(card)}, t => {
    const select = candidate === integration
      ? [...fnMenu,...Array(10).fill('DOWN'),'OK','MENU','MENU','MENU','FN'] : ['OK','UP'];
    const result = run(t,['--candidate',candidate,'--card','blank',
      'MENU','UP','RIGHT','DOWN','RIGHT','DOWN','OK','MENU',...select,...Array(12).fill('RIGHT')]);
    assert.equal(result.status,0,result.stderr);
    const frames = result.stdout.trim().split('\n').map(line=>JSON.parse(line));
    assert.deepEqual(frames.slice(-6).map(f=>f.sha256),[
      'd337edb0fc8033a042bd7610ba67bd465693d7d9e7f923f9eb44b9bcc6949c3c',
      '48e1ca9d699395387f8d57f5c03029c26af8a5c0714e1ce216358db3488bf845',
      '0b8e90cf295c4daa1163b8065fea4dad1ba2e2e3247fc5e8250dde63687b10c4',
      '47266d3ece887ffb365850f1c4e97462e10ba260b0ce31b825938ee30a036ae1',
      '69485a4815067bb10bffa4a6dfd0c5b346cd7319ec5242391de2c1e9d0bd91dc',
      '9dc8303e2e1900a32658a108cf8c4b24e95dd0b2bcb6a98c7fca5995286c32bc',
    ]);
  });
}
for (const [name, steps, args, card] of [
  ['Image Aspect',9,fnArgs,fnCard], ['Picture Mode',10,fnArgs,fnCard],
  ['Picture Mode on Trial 4',10,['--candidate',cropFn,'--card','blank'],cropFnCard],
]) {
  test(`Fn: assign ${name} in Custom B and reboot`, {skip: !existsSync(card)}, t => {
    const dir = mkdtempSync(join(tmpdir(), 'e126-fn-'));
    t.after(() => rmSync(dir, {recursive:true, force:true}));
    const banks = join(dir,'settings');
    const aspect = steps === 9;
    const actions = aspect ? Array(6).fill('FN') : ['FN','RIGHT','OK'];
    const result = run(t,[...args,'--save-settings',banks,...fnMenu,...Array(steps).fill('DOWN'),
      'OK','MENU','MENU','MENU',...actions]);
    assert.equal(result.status,0,result.stderr);
    const frames = result.stdout.trim().split('\n').map(line=>JSON.parse(line));
    const presses = frames.filter(f=>f.key==='FN');
    const events = [0x0200000b,0x0201000b];
    if (aspect) {
      for (const press of presses) assert.deepEqual(press.keyEvents,events);
      assert.equal(new Set(presses.map(f=>f.sha256)).size,5);
      assert.equal(presses[0].sha256,presses[5].sha256);
      assert.equal(presses[4].sha256,frames.at(-7).sha256);
      const saved = readFileSync(banks);
      assert.deepEqual([saved[0x1001b],saved[0x2075c]],[3,3]);
    } else {
      events.push(0x02000004,0x02010004);
      assert.deepEqual(presses[0].keyEvents,events);
      assert.equal(frames.at(-2).sha256,'738d5d76a02b86150f82a2a4ee6208036bb726b48c488d2db29ea40732ced611');
    }
    const restored = run(t,[...args,'--settings',banks,'FN',aspect?'MENU':'RIGHT']);
    assert.equal(restored.status,0,restored.stderr);
    const after = restored.stdout.trim().split('\n').map(line=>JSON.parse(line));
    assert.deepEqual(after[1].keyEvents,events);
    assert.equal(after[2].sha256,aspect
      ? 'bc1d9713c1e70a4a58290fe7396b2000f1bdda98ae7b81fff2711b896a0994bd'
      : '68cc238f4ea8538935faea9a0f3b7a68a6084dc9d519d4b83182a6b56bcd57fb');
  });
}

const cropCard = new URL('../../build/e-pl8-v27-crops/card/DCOLYMP/E1269999.BIN', import.meta.url);
test('Trial crop icons survive OK, reopening Live Control and moving off the aspect row', {skip:!existsSync(cropCard)}, t=>{
  const result = run(t, ['--candidate','e-pl8-v27-crops','--trial-crop-icons','--card','blank',
    'OK','DOWN','DOWN','LEFT','OK','OK','WAIT','UP','OK','OK','WAIT','DOWN',
    'LEFT','OK','OK','WAIT','LEFT','OK','OK','WAIT','LEFT','OK','OK','WAIT']);
  assert.equal(result.status,0,result.stderr);
  assert.match(result.stderr,/Lab only:/);
  const frames = result.stdout.trim().split('\n').map(line=>JSON.parse(line));
  assert.ok(frames.every(f=>f.trialCropIcons));
  // Guest-rendered badges in the strip and the separate white shooting icon.
  for (const [start,id,strip,shooting] of [
    [4,7,'ea1e33e2b9e9b320','e1d5f1042295e015'],
    [13,8,'389e572e20a421ad','c70705ec338de6d3'],
    [17,6,'e9ed52f91069ab68','c3fb8e043b7e7060'],
    [21,5,'c70f68392262b336','36c800c1b6889aab'],
  ]) {
    const [selection,closed,reopened,settled] = frames.slice(start,start+4);
    assert.equal(selection.sha256.slice(0,16),strip);
    assert.equal(closed.sha256.slice(0,16),shooting);
    assert.deepEqual(settled.aspectBanks,[id,id]);
    assert.deepEqual(settled.keyEvents,[]);
    assert.equal(settled.ms-reopened.ms,400);
    assert.equal(settled.sha256,selection.sha256);
  }
  assert.equal(frames[11].sha256.slice(0,16),'f57b065ba14e0614'); // XPN, drive row selected
});

const display = 'e-pl8-v27-crops-display-2';
const panel = 'e-pl8-v27-crops-display-3';
const panelCard = new URL(`../../build/${panel}/card/DCOLYMP/E1269999.BIN`, import.meta.url);
test('Crop panel shows each saved addition on and off the aspect tile', {skip:!existsSync(panelCard)}, t=>{
  // Custom D > Control Settings > P/A/S/M > LV Super Control Panel.
  const enable = ['MENU','DOWN','DOWN','DOWN','RIGHT','DOWN','DOWN','DOWN','RIGHT',
    'DOWN','DOWN','RIGHT','DOWN','RIGHT','DOWN','OK','MENU','MENU','MENU','MENU'];
  const result = run(t,['--candidate',panel,'--card','blank',...enable,'OK','DOWN','DOWN',
    ...Array(4).fill(['LEFT','INFO','UP','DOWN','INFO']).flat()]);
  assert.equal(result.status,0,result.stderr);
  const frames = result.stdout.trim().split('\n').map(line=>JSON.parse(line)).slice(-20);
  for (const [i,[id,selected,inactive]] of [
    [7,'3046fd2c3ffb3764','2934bc0d19e796e0'],
    [8,'c9b526c281860855','7c094f13d1fbdcb0'],
    [6,'327dfc8707e12e09','b73019c6c6be80c7'],
    [5,'c7041482e3c0e1bc','342ab922beca2312'],
  ].entries()) {
    const [strip,tile,up,down,back] = frames.slice(i*5,i*5+5);
    assert.deepEqual(tile.aspectBanks,[id,id]);
    assert.equal(tile.sha256.slice(0,16),selected);
    assert.equal(up.sha256.slice(0,16),inactive);
    assert.equal(down.sha256,tile.sha256);
    assert.equal(back.sha256,strip.sha256);
  }
});

const badgeTrial = 'e-pl8-v27-crops-film-2';
for (const [name,id,height] of [['stock',3,326],[badgeTrial,7,214],[builtInExif,7,214],[rawExif,7,214],['e-pl8-v27-crops-sd-exif',7,214]]) {
  const args = name==='stock' ? [] : ['--candidate',name];
  test(`First native crop: ${name} restores the saved ratio before the first frame comparison`,
    {skip:!existsSync(name==='stock' ? stock : updater(name))}, t=>{
      const dir = mkdtempSync(join(tmpdir(),'e126-first-'));
      t.after(()=>rmSync(dir,{recursive:true,force:true}));
      const banks = join(dir,'settings');
      const save = run(t,[...args,'--card','blank','--save-settings',banks,
        'OK','DOWN','DOWN',id===7?'LEFT':'RIGHT','OK']);
      assert.equal(save.status,0,save.stderr);
      // Live Control reopens on the saved aspect row. Return to 4:3,
      // then restart the stream to catch a repeated settings restore.
      const result = run(t,[...args,'--native','--card','blank','--settings',banks,
        'WAIT','MENU','MENU','HALF','OK',id===7?'RIGHT':'LEFT','OK','MENU','MENU','HALF']);
      assert.equal(result.status,0,result.stderr);
      const frames = result.stdout.trim().split('\n').map(line=>JSON.parse(line));
      const expected = [id,320,218,640,height];
      assert.deepEqual(frames[0].live.firstThrough,expected);
      assert.deepEqual(frames[1].live.through,expected);
      assert.deepEqual(frames.at(-1).live.firstThrough,expected);
      assert.deepEqual(frames.at(-1).aspectBanks,[1,1]);
      assert.deepEqual(frames.at(-1).live.through,[1,320,218,640,436]);
    });
}

test('Direct aspect badge follows all nine choices from the grid and wraps',
  {skip:!existsSync(updater(badgeTrial))}, t=>{
    // Custom D: enable the grid, disable Live Control, then OK on Image Aspect.
    const result = run(t,['--candidate',badgeTrial,'--card','blank',
      'MENU','DOWN','DOWN','DOWN','RIGHT','DOWN','DOWN','DOWN','RIGHT',
      'DOWN','DOWN','RIGHT','DOWN','RIGHT','DOWN','OK','UP','OK',
      'MENU','MENU','MENU','MENU','OK','DOWN','DOWN','DOWN','RIGHT','RIGHT','OK',
      'WAIT',...Array(9).fill('RIGHT')]);
    assert.equal(result.status,0,result.stderr);
    const frames = result.stdout.trim().split('\n').slice(-10).map(line=>JSON.parse(line));
    assert.deepEqual(frames.map(f=>f.aspectBanks),[1,3,2,4,9,5,6,8,7,1].map(id=>[id,id]));
    // First five frames match the parent. Only the right-hand badge changed
    // on the four additions, independently of the yellow selection below.
    assert.deepEqual(frames.map(f=>f.sha256.slice(0,16)),[
      'd3b1475fbfb3b2db','6aebe65d66b08bd6','52427a8301fba454','1045230636112275',
      '6f0b7c4061a58d15','b1e07d6ab26bb59c','a3c453ec0dab6d13','899e76887ac8f6f5',
      '099dc1687cc4c361','d3b1475fbfb3b2db',
    ]);
  });

test('Native crop panel: rotating through frames follow all nine selections', {skip:!existsSync(panelCard)}, t=>{
  const result = run(t,['--candidate',panel,'--native','--card','blank','MENU','MENU','HALF',
    'OK','DOWN','DOWN',...Array(8).fill('RIGHT'),'OK','WAIT']);
  assert.equal(result.status,0,result.stderr);
  const frames = result.stdout.trim().split('\n').map(line=>JSON.parse(line)).slice(-11);
  const sizes = [[1,640,436],[3,640,326],[2,640,386],[4,480,436],[9,360,436],
    [5,600,436],[6,640,290],[8,640,248],[7,640,214],[7,640,214],[7,640,214]];
  let previous = 0;
  for (const [i,[id,w,h]] of sizes.entries()){
    const {aspectBanks,live} = frames[i];
    assert.deepEqual(aspectBanks,[id,id]);
    assert.ok(live.processed>previous);
    previous=live.processed;
    assert.deepEqual(live.through,[id,320,218,w,h]);
  }
});

const displayCard = new URL(`../../build/${display}/card/DCOLYMP/E1269999.BIN`, import.meta.url);
test('Pinned crop display keeps XPN on the shooting screen before OK after restart', {skip:!existsSync(displayCard)}, t=>{
  const dir = mkdtempSync(join(tmpdir(),'e126-crop-'));
  t.after(()=>rmSync(dir,{recursive:true,force:true}));
  const banks = join(dir,'settings');
  const args = ['--candidate',display,'--card','blank'];
  const first = run(t,[...args,'--save-settings',banks,'OK','DOWN','DOWN','LEFT','OK']);
  assert.equal(first.status,0,first.stderr);
  const result = run(t,[...args,'--settings',banks,'WAIT','OK','WAIT','UP','OK','OK','WAIT']);
  assert.equal(result.status,0,result.stderr);
  const frames = result.stdout.trim().split('\n').map(line=>JSON.parse(line));
  for (const frame of frames) assert.deepEqual(frame.aspectBanks,[7,7]);
  // Startup uses the alternate map, which omits 4:3. Check it before
  // opening the overlay, since OK switches back to the full shooting map.
  assert.deepEqual(frames.map(f=>f.sha256.slice(0,16)).filter((_,i)=>[0,1,3,5,7].includes(i)),[
    '291d84d3fb6a9798','af53d12f558445af','ea1e33e2b9e9b320','e1d5f1042295e015','f57b065ba14e0614',
  ]);
});

test('Live Control renders each added crop and its Large dimensions', { skip: !existsSync(cropCard) }, t => {
  const result = run(t, ['--candidate', 'e-pl8-v27-crops', '--card', 'blank',
    'OK', 'DOWN', 'DOWN', 'LEFT', 'LEFT', 'LEFT', 'LEFT', 'LEFT']);
  assert.equal(result.status, 0, result.stderr);
  const frames = result.stdout.trim().split('\n').map(line => JSON.parse(line));
  assert.deepEqual(frames.slice(-5).map(frame => frame.sha256), [
    '440e5f39aab7dea7e5f62095a65b4598812146f350a24c11c1c41861ef390c90',
    'bbe320db6663664568f543d9d70e2a7f2405b3e84c26234f562875f28b586643',
    'fd2378a755c93ecc4bd16bbd798f28ff399a51704c1fb2d3545fe4bc7ee8a8c5',
    'e020927f5af10275d79e4ad998043b26c771192810b5cc31df977d2e4eeb34c7',
    'e8fb9c9dfb7598edd8489bf0f2371f051ba703aa394c1e1e733fd3fc56931cee',
  ]);
});
test('E126 candidate displays the four additional crops and retains portrait', { skip: !existsSync(cropCard) }, t => {
  const result = run(t, ['--candidate', 'e-pl8-v27-crops', '--card', 'blank',
    'MENU', 'RIGHT', 'DOWN', 'DOWN', 'DOWN', 'DOWN', 'RIGHT', 'UP', 'UP', 'UP', 'UP', 'UP']);
  assert.equal(result.status, 0, result.stderr);
  const frames = result.stdout.trim().split('\n').map(line => JSON.parse(line));
  // Wrap from 4:3 through XPN, 21:9, 2:1 and 5:4 to stock portrait 3:4.
  assert.deepEqual(frames.slice(-5).map(frame => frame.sha256), [
    'ce0058ca25b3330189e1d5b1a4a71820d714c22fa4bba396ed8190853c486b1c',
    '72347edb178de242c0e957531585fa06ed133d12999fa15ae1e128a818c4fb52',
    '48cedd13f3cc7500aa8f1bac533387b3d0fd6c8f35c0a40fd84b674a01b5b38b',
    '950e55f74f3f712046d91747e3e6eabc87c8a13785a055c657cc564524008139',
    'cb70c1a604afeb479227c0331c8feb3be58116a7ef118727b8fd36830bdaec42',
  ]);
});

test('E126 remounts its album and restores the selected aspect ratio', { skip: !existsSync(stock) }, t => {
  const dir = mkdtempSync(join(tmpdir(), 'e126-state-'));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const card = join(dir, 'sd.img'), settings = join(dir, 'settings.bin');
  const first = run(t, ['--card', 'blank', '--save-card', card, '--save-settings', settings,
    'MENU', 'RIGHT', 'DOWN', 'DOWN', 'DOWN', 'DOWN', 'RIGHT', 'DOWN', 'OK', 'MENU']);
  assert.equal(first.status, 0, first.stderr);
  const start = JSON.parse(first.stdout.split('\n')[0]);
  assert.deepEqual(start.sd, { reads: 90, writes: 685, unknown: [] });
  const files = listFat(readFileSync(card));
  assert.deepEqual(files.map(f => [f.path, f.size]), [['/ALBM/ALB67ZZ5.BIN', 279248]]);
  const banks = readFileSync(settings);
  assert.equal(banks.length, 0x30000);
  assert.equal(banks[0x1001b], 3);
  assert.equal(banks[0x2075c], 3);

  const second = run(t, ['--card', card, '--settings', settings, 'MENU']);
  assert.equal(second.status, 0, second.stderr);
  const [remount, menu] = second.stdout.trim().split('\n').map(line => JSON.parse(line));
  assert.deepEqual(remount.sd, { reads: 631, writes: 547, unknown: [] });
  // Shooting Menu 1 with Card Setup available and aspect ratio 16:9.
  assert.equal(menu.sha256, '97eb527843d970584582a02b43c63f6a54654b5eebb2f7053799ac4c435c0817');
});

test('E126 native TAKE replies, frame events, shutter contacts and stream restart', { skip: !existsSync(stock) }, t => {
  const result = run(t, ['--native', '--card', 'blank', 'FULL', 'MENU', 'MENU', 'HALF']);
  assert.equal(result.status, 0, result.stderr);
  const [start, full, menu, restart, half] = result.stdout.trim().split('\n').map(line => JSON.parse(line));
  assert.deepEqual(start.live.requests, [0, 25]);
  assert.deepEqual(start.live.completed, [0, 25]);
  assert.equal(start.live.ticks, 40);
  assert.equal(start.live.images, 60);
  assert.ok(start.live.faces > 15);
  assert.equal(start.sha256, '68f3e27aed388a63c3c54705ed993ee3e3ee34880897cf3958217a427ce283b5');
  assert.deepEqual(full.keyEvents, [0x02000100, 0x02000101, 0x02010101, 0x02010100]);
  assert.deepEqual(half.keyEvents, [0x02000100, 0x02010100]);
  assert.equal(menu.paletteBank, 0x800);
  assert.equal(menu.live.ticks, full.live.ticks);
  assert.deepEqual(restart.live.completed, [0, 25, 25]);
  assert.ok(restart.live.ticks > menu.live.ticks);
  assert.ok(half.live.images > restart.live.images);
  for (const frame of [start, full, menu, restart, half]) {
    assert.equal(frame.live.processed, frame.live.ticks);
    assert.deepEqual(frame.sd.unknown, []);
    assert.ok(!frame.diagnostics.some(line => /^face |^take /.test(line)));
  }
});

test('E126 shooting display, menu tabs, selection and return', { skip: !existsSync(stock) }, t => {
  const result = run(t, ['--interactive', 'MENU'], 'bad\ndown\nOK\nMENU\nQUIT\nUP\n');
  assert.equal(result.status, 0, result.stderr);
  assert.match(result.stderr, /Unknown key: BAD/);
  const frames = result.stdout.trim().split('\n').map(line => JSON.parse(line));
  assert.deepEqual(frames.map(f => f.key), ['START', 'MENU', 'DOWN', 'OK', 'MENU']);
  // A missing release can leave the same pixels as a complete press.
  assert.deepEqual(frames.slice(1).map(f => f.keyEvents), [
    [0x02000089, 0x02010089],
    [0x02000006, 0x02010006],
    [0x02000004, 0x02010004],
    [0x02000089, 0x02010089],
  ]);
  // Raw RGB of visually checked frames: shooting, Shooting Menu 1, Shooting
  // Menu 2, first row selected, shooting with the exposure indicator updated.
  assert.deepEqual(frames.map(f => f.sha256), [
    'e9b7bd548e3aa32bbab8965a29a19dd94a1d2bc7f98619361cb7d62d1177010b',
    '7f5927618d5e93f09824e8eb51a332194c23a3dec562289c44d6d36a03da610c',
    '2506c96dc61ea1c867ac725efa1b2db65e595b06a0c74bf2e58abc6195a12150',
    '43e395a0e4a45f88b9aefad1e63e4de13211c5a58db310f4250dc775b0b240ba',
    '9d275a5fe13883d8d363a066b69edc36bdab35a37ae4dc26ff582dba540c9b1d',
  ]);
  assert.deepEqual(frames.map(f => f.paletteBank), [0xa00, 0x800, 0x800, 0x800, 0xa00]);
  const png = readFileSync(result.png);
  assert.equal(png.subarray(1, 4).toString(), 'PNG');
  assert.deepEqual([png.readUInt32BE(16), png.readUInt32BE(20)], [720, 480]);
});
