import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {existsSync,mkdtempSync,rmSync,writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {test} from 'node:test';
import {fileURLToPath} from 'node:url';
import {buildFat16} from '../../third_party/om-emu/emu/src/boot/e101card.mjs';

function lut(i) {
  const data = Buffer.alloc(722);
  data.write('LUT1');
  data.writeUInt16LE(63,6);
  for (let j=0;j<256;j++) data.writeUInt16LE(j*3+i+21,16+j*2);
  data.writeUInt16LE(256,570);
  data.writeUInt16LE(256,572);
  data.write(i ? `FILM ${i+1}` : 'TEST 1234567890',706);
  return data;
}

function card(files) {
  const entries = files.flatMap((data,i)=>data ? [{name:`ART${i+1}.LUT`,data}] : []);
  return buildFat16({entries:[{name:'LOOKS',dir:{entries}}]}).img;
}

const boot = fileURLToPath(new URL('./boot.mjs',import.meta.url));
for (const trial of ['e-pl8-v27-integration-2','e-pl8-v27-integration-3']) {
const built = existsSync(new URL(`../../build/${trial}/card/DCOLYMP/E1269999.BIN`,import.meta.url));
function session(t,files,keys=[]) {
  const dir = mkdtempSync(join(tmpdir(),'e126-sd-'));
  t.after(()=>rmSync(dir,{recursive:true,force:true}));
  const img = join(dir,'card.img');
  writeFileSync(img,card(files));
  const result = spawnSync(process.execPath,[boot,join(dir,'screen.png'),'--candidate',trial,
    '--card',img,...keys],{encoding:'utf8',timeout:180000});
  assert.ifError(result.error);
  assert.equal(result.status,0,result.stderr);
  const frames = result.stdout.trim().split('\n').map(line=>JSON.parse(line));
  assert.deepEqual(frames[0].sd.unknown,[]);
  return frames;
}

test(`${trial}: six LUT1 names via Fn in M`, {skip:!built}, t=>{
  const frames = session(t,Array.from({length:6},(_,i)=>lut(i)),[
    'MENU','UP','RIGHT','DOWN','RIGHT','DOWN','OK','MENU',
    'MENU','DOWN','DOWN','DOWN','RIGHT','DOWN','RIGHT','RIGHT','RIGHT',...Array(10).fill('DOWN'),
    'OK','MENU','MENU','MENU','FN',...Array(12).fill('RIGHT')]);
  assert.deepEqual(frames[0].looks,{mask:63,first:[21,22,23,24,25,26]});
  assert.deepEqual(frames.slice(-6).map(f=>f.sha256),[
    'eb32938a18455a2c343737ce08278d58b580a8cef505b7f3d301419e3fc2112c',
    '951e2adff3f6b7f587f4adb1bd0919ad454a33a7098583a500d13abe47dd594a',
    '254236a908c9177f3322ac7c2ab3579099e36166967857660f5e1763ff9ac598',
    '1883a2b33de742b4be728c7b959f351d0f2e074ac4ed3a4bb24d29e38618bcec',
    '439611ff2d89ea76159d38560ff220a8dcac7a9af9b8f45acf374fcb3498c8d2',
    'cf4593f2fcf2ff698cf37379b73dc8a2dc0696db94507b913a51c07d705c7bd0',
  ]);
});

test(`${trial}: missing, short, oversized and bad names fall back independently`, {skip:!built}, t=>{
  const files = [lut(0),null,lut(2).subarray(0,721),Buffer.concat([lut(3),Buffer.alloc(303)]),
    lut(4).fill(65,706),lut(5)];
  assert.deepEqual(session(t,files)[0].looks,{mask:33,first:[21,8,12,20,4,26]});
  assert.deepEqual(session(t,[])[0].looks,{mask:0,first:[0,8,12,20,4,12]});
});
}
