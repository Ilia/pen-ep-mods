import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {existsSync,mkdtempSync,rmSync,writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {test} from 'node:test';
import {fileURLToPath} from 'node:url';
import {buildFat16} from '../../third_party/om-emu/emu/src/boot/e101card.mjs';
import {traceCardWrites,trialBufferedLut} from './sd-read.mjs';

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

function card(files,config) {
  const entries = files.flatMap((data,i)=>data ? [{name:`ART${i+1}.LUT`,data}] : []);
  if (config) entries.push({name:'HUD.CFG',data:Buffer.from(config)});
  return buildFat16({entries:[{name:'LOOKS',dir:{entries}}]}).img;
}

const boot = fileURLToPath(new URL('./boot.mjs',import.meta.url));
function session(t,trial,files,keys=[],config) {
  const dir = mkdtempSync(join(tmpdir(),'e126-sd-'));
  t.after(()=>rmSync(dir,{recursive:true,force:true}));
  const img = join(dir,'card.img');
  writeFileSync(img,card(files,config));
  const result = spawnSync(process.execPath,[boot,join(dir,'screen.png'),'--candidate',trial,
    ...(/integration-[45]$/.test(trial) ? ['--assume-patched-head'] : []),
    '--card',img,...keys],{encoding:'utf8',timeout:180000});
  assert.ifError(result.error);
  assert.equal(result.status,0,result.stderr);
  const frames = result.stdout.trim().split('\n').map(line=>JSON.parse(line));
  assert.deepEqual(frames[0].sd.unknown,[]);
  return frames;
}

const stockFn = 'e-pl8-v27-crops-sd-exif';
test('SD transfer trace includes partial overlaps and passes the complete payload through',()=>{
  const calls=[];
  const trace=traceCardWrites({wr:(address,data)=>calls.push([address,data])},1024,2048);
  const sector=Buffer.alloc(512,0xa5);
  const starts=[512,513,1024,3071,3072];
  for (const address of starts) trace.write(address,sector);
  assert.deepEqual(calls,starts.map(address=>[address,sector]));
  assert.deepEqual(trace.transfers,[-511,0,2047].map(offset=>({offset,bytes:512})));
});

test('Buffered LUT experiment changes only the pinned wrapper mode',()=>{
  const fw={rom:Buffer.alloc(0x40000)};
  assert.throws(()=>trialBufferedLut(fw),/requires the withdrawn/);
  fw.candidateDigest='f302eb94ba621fb56d5240fd05e51639f666481e4f60a08c0103b8a925c5d12f';
  assert.throws(()=>trialBufferedLut(fw),assert.AssertionError);
  fw.rom.write('rd\0',0x3a456);
  const expected=Buffer.from(fw.rom);
  expected.write('r\0',0x3a456);
  trialBufferedLut(fw);
  assert.deepEqual(fw.rom,expected);
});

test('E126 buffered LUT reads avoid direct card transfers into MAIN', {
  skip:!existsSync(new URL(`../../build/${stockFn}/card/DCOLYMP/E1269999.BIN`,import.meta.url)),
}, t=>{
  const files=Array.from({length:6},(_,i)=>lut(i));
  const [direct]=session(t,stockFn,files,['--native']);
  const [buffered]=session(t,stockFn,files,['--native','--trial-buffered-lut']);
  assert.deepEqual(direct.sd.mainTransfers,files.map((_,i)=>({offset:0x3b400+1028*i,bytes:512})));
  assert.equal(buffered.sd.mainTransfers,undefined);
  assert.deepEqual(direct.looks,{mask:63,first:[21,22,23,24,25,26]});
  assert.deepEqual(buffered.looks,direct.looks);
  assert.equal(buffered.live.processed,40);
  assert.equal(buffered.sha256,direct.sha256);
  assert.equal(buffered.sd.writes,direct.sd.writes);
});

for (const stage of [2,3,4,5,6,null]) {
const trial = stage===null ? stockFn : `e-pl8-v27-integration-${stage}`;
const built = existsSync(new URL(`../../build/${trial}/card/DCOLYMP/E1269999.BIN`,import.meta.url));
if (stage>=4) {
  const checks = {
    '00':'ee4774423802d129b0e79f979d0ddf6ae626787321b1c9a8ea484262cc51203e',
    '10':'1e99b67d7f0210aa4149413765d9db5c95c173cebd42ca2914922e711ac26d3a',
    '01':'953b7a6b172b4997b327a1836c5f555b163bb42928d555fc4b112cc0ef080136',
    '11':'62973059bbacea83c20c7f0141d339455db99fc575b6489507fd949cbc7c0032',
  };
  if(stage===5) test('Reject Integration 5 under normal boot assumptions',{skip:!built},t=>{
    const dir=mkdtempSync(join(tmpdir(),'e126-prefix-'));
    t.after(()=>rmSync(dir,{recursive:true,force:true}));
    const result=spawnSync(process.execPath,[boot,join(dir,'screen.png'),'--candidate',trial],{encoding:'utf8'});
    assert.notEqual(result.status,0);
    assert.match(result.stderr,/Unverified E126 reset preload/);
  });
  for (const cfg of stage===5 ? Object.keys(checks) : ['10']) {
    test(`${trial}: HUD ${cfg} and clean INFO`,{skip:!built},t=>{
      const frames=session(t,trial,[],['OK','UP',...Array(7).fill('RIGHT'),'OK',
        'INFO','INFO','INFO','INFO','MENU','MENU'],stage===5 ? `HUD1:${cfg}` : undefined);
      assert.equal(frames.at(-7).sha256,checks[cfg]);
      assert.equal(frames.at(-5).sha256,'233db384f1359872bea315ec4e53faaa3b532265efa65042d95def260e4e8789');
      assert.equal(frames.at(-1).sha256,checks[cfg]);
    });
  }
}
test(`${trial}: six LUT1 names via ${trial===stockFn?'OK':'Fn'} in M`, {skip:!built}, t=>{
  const select = trial===stockFn ? ['OK','UP'] : [
    'MENU','DOWN','DOWN','DOWN','RIGHT','DOWN','RIGHT','RIGHT','RIGHT',...Array(10).fill('DOWN'),
    'OK','MENU','MENU','MENU','FN'];
  const frames = session(t,trial,Array.from({length:6},(_,i)=>lut(i)),[
    'MENU','UP','RIGHT','DOWN','RIGHT','DOWN','OK','MENU',
    ...select,...Array(12).fill('RIGHT')]);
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
  assert.deepEqual(session(t,trial,files)[0].looks,{mask:33,first:[21,8,12,20,4,26]});
  assert.deepEqual(session(t,trial,[])[0].looks,{mask:0,first:[0,8,12,20,4,12]});
});
}
