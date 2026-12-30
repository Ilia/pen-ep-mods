import assert from 'node:assert/strict';
import {spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {existsSync,mkdtempSync,readFileSync,rmSync,writeFileSync} from 'node:fs';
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
  const img = Array.isArray(files)?join(dir,'card.img'):files;
  if(Array.isArray(files)) writeFileSync(img,card(files,config));
  const timeout=180000+keys.filter(k=>k==='REPORT').length*45000;
  const result = spawnSync(process.execPath,[boot,join(dir,'screen.png'),...(trial?['--candidate',trial]:[]),
    ...(/integration-[45]$/.test(trial) ? ['--assume-patched-head'] : []),
    ...(img?['--card',img]:[]),...keys],{encoding:'utf8',timeout});
  assert.ifError(result.error);
  assert.equal(result.status,0,result.stderr);
  const frames = result.stdout.trim().split('\n').map(line=>JSON.parse(line));
  if(img) assert.deepEqual(frames[0].sd.unknown,[]);
  return frames;
}

const stockFn = 'e-pl8-v27-crops-sd-exif';
const baseline='e-pl8-v27-crops-exif-2';
const bankImage=process.env.E126_PACKED_BANK==='1'?'e-pl8-v27-crops-sd-bank-4':baseline;
const nativeBank={skip:bankImage===baseline&&!existsSync(`build/${baseline}/card/DCOLYMP/E1269999.BIN`)};
const defaults=[0,8,12,20,4,12];
const artLive='e-pl8-v27-crops-sd-14-4';
const expanded=process.env.E126_ART_LIVE==='1'?artLive:
  process.env.E126_ART_SINGLE==='1'?'e-pl8-v27-crops-sd-14-3':
  process.env.E126_ART_PASSES==='1'?'e-pl8-v27-crops-sd-14-2':'e-pl8-v27-crops-sd-14';
const has14=existsSync(`build/${expanded}/card/DCOLYMP/E1269999.BIN`);

// The shared CLI checks all rows, including unlabelled settings and bank values.
function settingsChecks(t){
  const dir=mkdtempSync('build/epl8-settings-');
  t.after(()=>rmSync(dir,{recursive:true,force:true}));
  const reader=process.env.PEN_CAMERA ?? 'camera/pen_camera.py';
  function cli(...args){
    const r=spawnSync('python3',['-I',reader,...args],{encoding:'utf8'});
    assert.ifError(r.error);
    assert.equal(r.status,0,`${args.join(' ')}\n${r.stderr || r.stdout}`);
    return r.stdout;
  }
  function capture(name,frames){
    return frames.filter(f=>f.key==='REPORT').map(({report,keyEvents},i)=>{
      assert.deepEqual(keyEvents,[]);
      const path=join(dir,`${name}-${i}`);
      writeFileSync(path+'.txt',report);
      writeFileSync(path+'.json',cli('snapshot','e-pl8',path+'.txt'));
      return path+'.json';
    });
  }
  function check(before,after,expected){
    const path=join(dir,'expected.json');
    if(expected) writeFileSync(path,JSON.stringify(expected));
    cli('check',before,after,...(expected?['--expect',path]:[]));
  }
  return {dir,capture,check};
}

// Reviewed on E126 1.1. Only current and user values changed. Include the
// unnamed companion settings; the last three fields must stay identical.
const art14Changes=[
  {id:111,name:'Picture Mode',before:[2,2,2,2,0],after:[122,122,2,2,0]},
  {id:362,name:null,before:[0,0,0,0,0],after:[2,2,0,0,0]},
  {id:394,name:null,before:[0,0,0,0,0],after:[1,1,0,0,0]},
  {id:397,name:null,before:[0,0,0,0,0],after:[1,1,0,0,0]},
  {id:660,name:'ART14 Filter Type',before:[1,1,1,1,0],after:[2,2,1,1,0]},
  {id:661,name:'ART14 Add Effects',before:[0,0,0,0,0],after:[1,1,0,0,0]},
];
const hueChanges=[
  {id:262,name:null,before:[6,6,6,6,0],after:[111,111,6,6,0]},
  {id:294,name:null,before:[9,9,9,9,0],after:[111,111,9,9,0]},
  {id:662,name:'ART14 Hue',before:[0,0,0,0,0],after:[1,1,0,0,0]},
];
const art13Changes=[
  {id:111,name:'Picture Mode',before:[122,122,2,2,0],after:[121,121,2,2,0]},
  {id:362,name:null,before:[2,2,0,0,0],after:[3,3,0,0,0]},
  {id:658,name:'ART13 Filter Type',before:[1,1,1,1,0],after:[3,3,1,1,0]},
  {id:659,name:'ART13 Add Effects',before:[0,0,0,0,0],after:[1,1,0,0,0]},
];
test('E126 settings: preserve ART preferences across SD override, cancel and fallback',
  {skip:process.env.E126_ART_LIVE!=='1'&&!existsSync(`build/${artLive}/card/DCOLYMP/E1269999.BIN`)},t=>{
    const {dir,capture,check}=settingsChecks(t);
    const full=Array.from({length:14},(_,i)=>lut(i));
    const menu=['MENU','RIGHT','DOWN','DOWN','RIGHT'];
    const effect=['OK','DOWN','RIGHT','DOWN','OK','OK','OK','MENU','REPORT'];
    const img=join(dir,'card.img');
    function replay(trial){
      const label=trial??'stock';
      const options=trial?['--native','--trial-sd-bank','1']:['--native'];
      const banks14=join(dir,label+'-14'), banks13=join(dir,label+'-13');
      function run(name,files,mask,keys){
        writeFileSync(img,card(files));
        const frames=session(t,trial,img,[...options,...keys]);
        if(trial) for(const f of frames.filter(f=>f.key==='REPORT')) assert.equal(f.sdBank.mask,mask);
        return capture(`${label}-${name}`,frames);
      }
      const first=run('select',full,0x3fff,['--save-settings',banks14,'REPORT','REPORT',
        ...menu,'UP','UP','UP','RIGHT','RIGHT','DOWN','REPORT','MENU','REPORT',
        'RIGHT','DOWN',...effect,'WAIT','OK','UP','INFO','RIGHT','REPORT','OK','REPORT']);
      const [idle,repeat,preview,cancel,selected,hue,confirmed]=first;
      for(const same of [repeat,preview,cancel]) check(idle,same);
      check(cancel,selected,art14Changes);
      check(selected,hue,hueChanges);
      check(hue,confirmed);
      const second=run('restart',full,0x3fff,['--settings',banks14,'--save-settings',banks13,
        'REPORT',...menu,'UP','RIGHT','RIGHT','DOWN','DOWN',...effect]);
      check(confirmed,second[0]);
      check(second[0],second[1],art13Changes);
      const results=[...first,...second];
      for(const [name,files,mask,banks,previous] of [
        ['both',full,0x3fff,banks13,second[1]],
        ['missing13',full.slice(0,12),0xfff,banks13,second[1]],
        ['missing14',full.slice(0,12),0xfff,banks14,confirmed],
        ['invalid13',[...full.slice(0,12),Buffer.alloc(722),full[13]],0x2fff,banks13,second[1]],
        ['invalid14',[...full.slice(0,13),full[13].subarray(0,721)],0x1fff,banks14,confirmed],
      ]){
        const [restored]=run(name,files,mask,['--settings',banks,'REPORT']);
        check(previous,restored);
        results.push(restored);
      }
      return results;
    }
    const stock=replay(),candidate=replay(artLive);
    assert.equal(stock.length,14);
    assert.equal(candidate.length,14);
    stock.forEach((before,i)=>check(before,candidate[i]));
  });
test('E126 Picture Mode: all fourteen first-variant labels change independently',{skip:!has14},t=>{
  const keys=['--native','--trial-sd-bank','1','MENU','UP','RIGHT','DOWN','RIGHT','DOWN',
    'OK','MENU','OK','UP',...Array(20).fill('RIGHT')];
  const screens=mask=>{
    const files=Array.from({length:14},(_,i)=>mask&(1<<i)?lut(i):null);
    const frames=session(t,expanded,files,keys);
    assert.equal(frames.at(-1).sdBank.mask,mask);
    return frames.slice(-14).map(f=>f.sha256);
  };
  const stock=screens(0),full=screens(0x3fff);
  for(let i=0;i<14;i++) assert.notEqual(full[i],stock[i],`ART${i+1}`);
  assert.deepEqual(screens(0x1555),full.map((v,i)=>i%2?stock[i]:v));
});
for(const [kind,mask,delay] of [['full',16383,1],['slow',16383,150],['high only',8192,5],
  ['mixed',0x2555,1],['original',16,1],['empty',0,0]]){
  test(`E126 native fourteen ART: ${kind}`,{skip:!has14},t=>{
    const files=kind==='original'?art5Card():Array.from({length:14},(_,i)=>
      mask&(1<<i)?lut(i):kind==='mixed'&&i%2?Buffer.alloc(722):null);
    const frames=session(t,expanded,files,['--native','--trial-sd-bank',String(delay),
      ...Array(delay===150?32:6).fill('WAIT'),'MENU','MENU','HALF']);
    const last=frames.at(-1),b=last.sdBank;
    assert.ok(last.live.processed>59 && b.watchdog.some(ms=>ms>=3000));
    assert.equal(b.phase,mask?3:4);
    assert.equal(b.mask,mask);
    assert.equal(b.reading,false);
    assert.ok(b.events.filter(e=>e.name==='sealed').length>=2);
    for(const {sdBank:s} of frames){
      const active=mask && s.events.some(e=>e.name==='done');
      assert.equal(s.mask,active?mask:0);
      if(!active) assert.deepEqual(s.first,defaults);
      else for(let i=0;i<14;i++){
        if(mask&(1<<i)) assert.equal(s.first[i],kind==='original'?4:21+i);
        else if(i<6) assert.equal(s.first[i],defaults[i]);
      }
    }
    t.diagnostic(`${b.reads} reads, completed at ${b.events.find(e=>e.name==='complete').ms} ms`);
  });
}
test('SD bank replay rejects menu sessions and invalid delays',nativeBank,t=>{
  const dir=mkdtempSync(join(tmpdir(),'e126-reject-'));
  t.after(()=>rmSync(dir,{recursive:true,force:true}));
  for(const [args,reason] of [[['1'],/requires --native/],[['8','--native'],/Expected SD delay/]]){
    const result=spawnSync(process.execPath,[boot,join(dir,'screen.png'),'--candidate',baseline,
      '--trial-sd-bank',...args],{encoding:'utf8'});
    assert.notEqual(result.status,0);
    assert.match(result.stderr,reason);
  }
});
function checkBoot(frames,mask,first,finalPhase=mask?3:4){
  const last=frames.at(-1);
  assert.ok(last.live.processed>59);
  assert.ok(last.sdBank.watchdog.some(ms=>ms>=3000));
  assert.ok(last.sdBank.events.filter(e=>e.name==='sealed').length>=2);
  assert.equal(last.sdBank.reading,false);
  assert.equal(last.sdBank.phase,finalPhase);
  for(const {sdBank:b,sd} of frames){
    assert.equal(sd?.mainTransfers,undefined);
    const selected=mask!==0 && b.events.some(e=>e.name==='done');
    assert.notEqual(b.phase,2);
    if(selected) assert.equal(b.phase,3);
    assert.equal(b.mask,selected?mask:0);
    assert.deepEqual(b.first,selected?first:defaults);
  }
  assert.equal(last.sdBank.mask,mask);
  return last.sdBank;
}
function art5Card(){
  const spec=JSON.parse(readFileSync(`builds/${baseline}.json`));
  const curve=spec.ops.find(op=>op.block===0 && Number(op.offset)===0xe6230);
  const fixture=Buffer.alloc(722);
  fixture.write('LUT1'); fixture[6]=32; fixture.write('SD TRI-X',706);
  fixture.write(curve.new,16,512,'hex');
  assert.equal(createHash('sha256').update(fixture).digest('hex'),
    'de665479a08a8c16001300c50daedcbd6a4c3d02cf3c29c399a15952529bff63');
  return [null,null,null,null,fixture];
}
test('E126 native SD bank: original ART5 card at creation and remount',nativeBank,t=>{
  const dir=mkdtempSync(join(tmpdir(),'e126-remount-'));
  t.after(()=>rmSync(dir,{recursive:true,force:true}));
  const keys=['--native','--trial-sd-bank','1',...Array(6).fill('WAIT'),'MENU','MENU','HALF'];
  const img=join(dir,'album.img');
  const frames=session(t,bankImage,art5Card(),['--save-card',img,...keys]);
  for(const run of [frames,session(t,bankImage,img,keys)]){
    const b=checkBoot(run,16,defaults);
    assert.ok(b.reads>0);
    assert.equal(b.word&1024,1024);
  }
});
test('E126 native SD bank: only ART5 changes on the English Picture Mode screen',nativeBank,t=>{
  function screens(files,delay,mask){
    const frames=session(t,bankImage,files,['--native','--trial-sd-bank',String(delay),
      'MENU','UP','RIGHT','DOWN','RIGHT','DOWN','OK','MENU','OK','UP',...Array(12).fill('RIGHT')]);
    const b=checkBoot(frames,mask,defaults);
    assert.ok(b.reads>0 && b.watchdog.some(ms=>ms>=6000));
    return frames.slice(-6).map(f=>f.sha256);
  }
  const diagnostic=screens([],1,0);
  assert.notEqual(diagnostic[4],'69485a4815067bb10bffa4a6dfd0c5b346cd7319ec5242391de2c1e9d0bd91dc');
  const expected=diagnostic.slice();
  expected[4]='4973e8b40b4ec7f756bc4eceadedbd0b62034ab6bf5f0dbe0c7b5e2af4c5b835';
  assert.deepEqual(screens(art5Card(),50,16),expected);
});
test('E126 native SD bank: empty slot, blank card and malformed files',nativeBank,t=>{
  const keys=['--native','--trial-sd-bank','0',...Array(6).fill('WAIT'),'MENU','MENU','HALF'];
  const empty=checkBoot(session(t,bankImage,null,keys),0,defaults,0);
  assert.equal(empty.events.some(e=>e.name==='claim'),false);
  const blank=checkBoot(session(t,bankImage,'blank',keys),0,defaults);
  assert.ok(blank.events.some(e=>e.name==='complete'));
  assert.equal(blank.word&1024,0);
  const files=[lut(0),null,lut(2).subarray(0,721),Buffer.concat([lut(3),Buffer.alloc(303)]),
    lut(4).fill(65,706),lut(5)];
  checkBoot(session(t,bankImage,files,keys),33,[21,8,12,20,4,26]);
});
test('E126 native SD bank: accept only complete files within the size limits',nativeBank,t=>{
  const files=[527,528,722,1024,1025,2048].map((size,i)=>{
    const data=Buffer.alloc(size);
    lut(i).copy(data);
    data[6]=0;
    return data;
  });
  const frames=session(t,bankImage,files,
    ['--native','--trial-sd-bank','1',...Array(6).fill('WAIT'),'MENU','MENU','HALF']);
  const b=checkBoot(frames,14,[0,22,23,24,4,12]);
  assert.ok(b.reads>0 && b.reads<22); // The old 1025-byte probe needed 22 queued reads.
  t.diagnostic(`${b.reads} queued reads including directory lookups`);
});
for(const delay of [1,5,50,150]){
  test(`E126 native SD bank: six files, ${delay} ms per queued read`,nativeBank,t=>{
    const frames=session(t,bankImage,Array.from({length:6},(_,i)=>lut(i)),
      ['--native','--trial-sd-bank',String(delay),...Array(9).fill('WAIT'),'MENU','MENU','HALF']);
    const timely=delay===1;
    const b=checkBoot(frames,63,[21,22,23,24,25,26]);
    assert.ok(b.reads>=12);
    const complete=b.events.find(e=>e.name==='complete');
    const seal=b.events.find(e=>e.name==='seal');
    t.diagnostic(`${b.reads} queued reads, stream ${seal.ms} ms, load finished ${complete.ms} ms`);
    assert.equal(complete.ms<seal.ms,timely);
    assert.equal(b.word&1024,1024);
    const streams=b.events.filter(e=>e.name==='sealed');
    assert.equal(streams[0].word>>>24,timely?3:1);
    assert.equal(complete.word>>>24,1);
    const done=b.events.find(e=>e.name==='done');
    assert.equal(done.word>>>24,3);
    assert.ok(done.ms<streams[1].ms);
    assert.equal(frames.filter(f=>f.key==='WAIT').at(-1).sdBank.mask,63);
  });
}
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
