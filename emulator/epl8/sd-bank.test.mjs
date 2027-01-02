// Exercise the guest's ownership and publication decisions separately from
// the physical cache, filesystem and scheduling behaviour.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {existsSync} from 'node:fs';
import {installBank,bankReplay,base,builtins,bank,tail,start,open,read,close,sites} from './sd-bank.mjs';
import test from 'node:test';
import {exif} from './replay.mjs';
import {readBin} from '../../third_party/om-emu/emu/host/boot.mjs';
import {MODELS} from '../../third_party/om-emu/emu/src/fw/models.mjs';
import {R,S,PC,SP,MDR,A0,D0} from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import {run,resetInterp,setBreakpoints,RUN_BP} from '../../third_party/om-emu/emu/src/core/interp.mjs';
import {initMemory,addRegion,DRAM_OFF,K_RAM,dbgWrite,dbgRead,ld32,ld8,st16,st32,setWatchpoints}
  from '../../third_party/om-emu/emu/src/core/mem.mjs';

const mainFile='build/e-pl8-v27-crops-exif-2/card/DCOLYMP/E1269999.BIN';
const stack=0x605c15a4, done=stack+256, album=0x60960c7c, mode=0x7e7f4f76;
function bytes(a,n){
  const data=dbgRead(a,n);
  assert.ok(data,`unmapped read at ${(a>>>0).toString(16)}`);
  return Buffer.from(data);
}

function firmware(){
  MODELS.E126={rom_len:0x11fffc0,rom_sha256:'14c68eba790445f4b33692a80eafd10b1265eb6633c1e180b6089c8c225fedbd'};
  return readBin(mainFile,'E126');
}

let resources;
function setup(wide=false){
  const {rom:main,blocks}=firmware();
  resources=Buffer.from(blocks[1].data);
  const sym=installBank(main,wide);
  initMemory(32<<20);
  resetInterp();
  for(const [address,size,offset] of [[base,0x1200000,0],[0x605c0000,65536,0x1200000],
    [0xa0ab0000,65536,0x1210000],[0xa0000000,0x490000,0x1300000],[0x60200000,0x60000,0x1230000],
    [0x60490000,0x20000,0x1290000],[0xbfd00000,0x40000,0x12b0000]]){
    addRegion({base:address,size,off:DRAM_OFF+offset,kind:K_RAM,name:'SD bank fixture'});
  }
  dbgWrite(base,main);
  // Keep +22c7 and both stock bitmap routines. Supply just the OS lock
  // operations and the three file service replies in this bounded test.
  for(const [offset,mask,size] of [[0x66e48,128,8],[0x51305,240,32],[0x513f8,128,8]]){
    dbgWrite(base+offset,Buffer.from([0xdf,mask,size]));
  }
  // The last OS call may clobber d0, which Start_Through needs back.
  dbgWrite(base+0x66e91,Buffer.from([0x00,0xdf,128,8]));
  for(const [pc,mask,size] of [[open,0,4],[read,240,24],[close,176,16]]){
    dbgWrite(pc+1,Buffer.from([0xdf,mask,size]));
  }
  setWatchpoints([{lo:base,hi:base+main.length,kind:2}],{log:()=>assert.fail('guest wrote MAIN')});
  return sym;
}

test('native bank instrumentation delays only queued reads during loading', {skip:!existsSync(mainFile)},()=>{
  const {rom:main}=firmware();
  assert.throws(()=>bankReplay(main,'-1'),assert.AssertionError);
  assert.throws(()=>installBank(main.subarray(1)),assert.AssertionError);
  assert.throws(()=>bankReplay(main,'1',Buffer.from(main)),/packed SD bank differs/);
  const packed=Buffer.from(main);
  installBank(packed);
  for(const delay of [0,5]){
    const replay=delay?bankReplay(packed,String(delay),Buffer.from(main)):bankReplay(Buffer.from(main),'0');
    let timer,watch,phase=0,command=17,type=3,word=0;
    const hooks={},posted=[];
    const clock={t:123,add:dev=>{ timer=dev; }};
    const e={m:{devices:{clock}},labMs:()=>12.3456,
      hook:(pc,name,fn)=>{ hooks[pc]=hooks[name]=fn; },
      r8:a=>a===tail+3?phase:a===bank+0x1ff1?16:undefined,
      r16:a=>a===114?type:a-(word===0x030007ff?bank:builtins),
      r32:a=>a===140?command:a===tail?word:undefined};
    replay.attach(e,{setWatchpoints:(ranges,hooks)=>{
      assert.deepEqual(ranges,[
        ...[0x7d971020,0xbd971020].map(lo=>({id:'MAIN',lo,hi:lo+0x11fffc0,kind:2})),
        ...[0xa0366fc0,0x60366fc0].map(lo=>({id:'slot 42 guard',lo,hi:lo+64,kind:2}))
      ]);
      watch=hooks.log;
    }},(...args)=>posted.push(args));
    assert.throws(()=>watch({id:'MAIN',addr:base,pc:42}),/MAIN store/);
    assert.throws(()=>watch({id:'slot 42 guard',addr:bank+0x4000,pc:42}),/slot 42 guard store/);
    for(const offset of [0x5ccc1,0x66fc1,0x50f1f,0x278c,0x1401d4]) assert.throws(hooks[base+offset],/fault path/);
    hooks[base+0x725f9]();
    replay.submit(1,100,0);
    hooks.claim();
    type=17; replay.submit(2,100,0);
    type=3; command=24; replay.submit(3,100,1);
    command=0x51; replay.submit(4,100,2);
    command=18; replay.submit(5,100,3);
    if(delay){
      assert.equal(posted.length,3);
      assert.equal(timer.next(),5000123);
      timer.fire(); timer.fire();
    }
    assert.equal(timer.next(),Infinity);
    assert.equal(replay.snapshot().reading,true);
    hooks.complete(); hooks.done();
    replay.submit(6,100,4);
    assert.deepEqual(posted,[[1,100,0],[2,100,0],[3,100,1],[4,100,2],[5,100,3],[6,100,4]]);
    for(word of [0x02000400,0x030007ff,0x03000000,0x03000c00,0x04000400]){
      phase=word>>>24;
      hooks.seal(); hooks.sealed();
      const b=replay.snapshot();
      assert.deepEqual(b.watchdog,[12.35]);
      assert.deepEqual(b.events.at(-1),{name:'sealed',ms:12.35,word,reads:2});
      assert.deepEqual([b.reads,b.reading,b.phase,b.word,b.mask],[2,false,phase,word,word===0x030007ff?16:0]);
      assert.deepEqual(b.first,[0,512,1024,1536,2048,2560]);
    }
  }
});

function begin(pc,frame=0,sp=stack){
  R.fill(0);
  R[PC]=pc; R[SP]=sp-frame; R[MDR]=done;
  st32(sp,done);
  S.insns=0; S.fault=null; S.limit=500000;
}

function stop(pc,...unexpected){
  setBreakpoints([pc,open,read,close,base+0x1eb9,base+0x67cb,...unexpected]);
  assert.equal(run(S.limit),RUN_BP,`at ${R[PC].toString(16)}: ${JSON.stringify(S.fault)}`);
  assert.equal(R[PC],pc);
  if([open,read,close].includes(pc)) R[PC]++;
}

function seal(){
  begin(start,0,stack+1024);
  R[A0+2]=0x60200000;
  stop(base+0x22e3); // Exactly one locked callback, even on stream restart.
  stop(start+6,base+0x22c7);
  assert.deepEqual([R[SP],R[D0],R[A0],R[A0+2]],[stack+1024,1,0x7dcd108b,0x60200000]);
}

function checkDispatch(expected){
  const sp=stack+1024, ctx=sp+256;
  for(let i=0;i<6;i++){
    begin(base+0x476f55,24,sp);
    R[D0+1]=0x01010064+i;
    R[A0]=ctx;
    st16(ctx+14,0x100);
    stop(done);
    assert.deepEqual([R[SP],R[A0]>>>0],[sp,expected+512*i]);
    if(i===4) continue;
    begin(base+0x4751c6,0,sp);
    R[D0+1]=0x01010064+i;
    stop(base+0x475487);
    const pair=expected+0xc00+24*i;
    assert.deepEqual([R[A0+1]>>>0,R[D0]>>>0],[pair,pair+12]);
  }
  for(const variant of [1,2]){
    begin(base+0x477291,4,sp);
    R[A0]=ctx;
    st32(ctx+4,ctx+128);
    st32(ctx+48,0x01000068+(variant<<16));
    st16(ctx+140,0x101);
    stop(done);
    assert.deepEqual([R[SP],R[A0]>>>0],[sp,variant===1?expected+2048:base+0x5b780e]);
  }
  for(const id of [0x01010064,0x01020064,0x0200008f]){
    begin(base+0x4741ef,0,sp);
    R[D0+3]=id;
    R[A0+2]=0x1234;
    stop(base+0x47424f);
    if(id===0x01010064){
      assert.equal(R[D0],0x1234);
      assert.equal(R[A0+1]>>>0,expected+0xe20);
    }else assert.equal(R[A0+1],base+(id===0x0200008f?0x5c11a6:0x5c1182));
  }
}

const handle=0x60200000;
function load(files,{site=sites[0],during=()=>{},closeError=-1,wide=false,lastSlot=wide?13:5,io=[]}={}){
  begin(site);
  R[A0]=album; R[A0+1]=mode;
  for(let i=0;i<=lastSlot;i++){
    stop(open);
    const path=`C:\\LOOKS\\ART${i+1}.LUT\0`;
    assert.equal(bytes(R[A0],path.length).toString(),path);
    assert.equal(bytes(R[A0+1],2).toString(),'r\0');
    const file=files[i];
    R[A0]=file?handle:0;
    if(!file) continue;
    const {length=file.length,position=0,returned=file.length,end=returned,finalSize=length}=io[i]??{};
    st32(handle+268,length);
    st32(handle+308,position);
    if(length>=528 && length<=1024 && position===0){
      stop(read);
      assert.deepEqual([R[A0]>>>0,R[A0+1],R[D0],R[D0+1]],[bank+(wide?0x2400:0x2100+1028*i),handle,1,length]);
      const saved=R.slice();
      during(i);
      R.set(saved);
      dbgWrite(R[A0]>>>0,file.subarray(0,returned));
      R[D0]=returned;
      st32(handle+308,end);
      st32(handle+268,finalSize);
    }
    stop(close);
    assert.equal(R[A0],handle);
    R[D0]=i===closeError?-1:0;
  }
  stop(open);
  assert.deepEqual([R[A0],R[A0+1],R[SP]],[album,mode,stack-4]);
}

function bypass(site){
  begin(site,0,stack+1024);
  R[A0]=album; R[A0+1]=mode;
  stop(open);
  assert.deepEqual([R[A0],R[A0+1],R[SP]],[album,mode,stack+1020]);
}

function allocate(){
  begin(base+0x245d,0,stack+1024);
  stop(done);
  return R[A0]>>>0;
}

function fresh(word=0){
  st32(tail-4,0);
  st32(tail,word);
  dbgWrite(bank,Buffer.alloc(0x4040,0xa5));
}
const samples=address=>Array.from({length:6},(_,i)=>bytes(address+i*512,2).readUInt16LE());

const names=['LEICA M','PRO-MIST','ORANGE & TEAL','EVERYTHING','TRI-X 400','CINE 800'];
const plainIds=[67,68,66,65,64,69],iconIds=[597,598,599,600,601,602];
function language(index){
  const start=resources.readUInt32LE(index*16)-0x41500020;
  const size=resources.readUInt32LE(index*16+4);
  const chunk=resources.subarray(start,start+size);
  const table=chunk.readUInt32LE();
  dbgWrite(0xbfd0a000,chunk);
  st16(0x604953b8,0);
  st32(0x604a01f4,table);
  return id=>chunk.readUInt32LE(table-0xbfd0a000+id*4);
}

function lookup(id){
  const sp=stack+1024; // Menu task, separate from the suspended album open.
  begin(base+0x8ee45b,8,sp);
  st32(sp-4,0x12345678);
  R[D0]=id;
  stop(done);
  assert.deepEqual([R[D0+2],R[SP]],[0x12345678,sp]);
  return R[A0]>>>0;
}

const stock='OLYMPUS DIGITAL CAMERA';
function descriptions(i,expected=names[i],changes={}){
  const machine={base,done,ctx:0x60200000,out:0x60220000,stack:0x6025f000,until:stop,
    enter(pc,frame){
      dbgWrite(machine.ctx,Buffer.alloc(0x60000));
      begin(pc,frame,machine.stack);
    }};
  const effect=[2,1,3,4,6,5,9,10,14,20,25,33,36,39][i];
  const effectDetail=[1280,4352,1280,1280,1280,4352,4352,1280,4352,4352,4352,4352,4352,4352][i];
  // ORF clears the first ART pair, while the JPEG path keeps it.
  return [0,1,2].map(type=>exif(machine,type,{id:i<10?100+i:109+i,variant:1,input:stock,
    art:type===2?0:effect,effect,effectDetail,expected,...changes}));
}

const artIds=[100,101,102,103,104,105,106,107,108,109,119,120,121,122];
const shot=handle+0x2000, dest=handle+0x1000;
function requests(id,variant){
  dbgWrite(shot+18187,Buffer.of(id));
  dbgWrite(shot+18889,Buffer.of(variant));
  begin(base+0x49ca4b,8);
  R[A0]=dest; R[A0+1]=dest+1; R[D0]=dest+2; R[D0+1]=shot;
  stop(done);
  assert.equal(R[SP],stack);
  const first=bytes(dest,4);
  begin(base+0x4ace9b,28);
  R[A0]=handle; R[A0+1]=dest+4;
  st32(handle+124,shot);
  stop(done);
  assert.equal(R[SP],stack);
  assert.equal(ld8(shot+18889),variant);
  return [first,bytes(dest+4,4)];
}

function effectWord(id,variant,flags,kind=1){
  begin(base+0x44e36b,40);
  R[A0+3]=dest; R[A0+2]=dest+12; R[D0+3]=dest+20;
  st32(stack-32,dest+4); st32(stack-24,dest+11952);
  st32(dest+11952,kind*0x1000000+variant*65536+id);
  st16(dest+12,variant*256+kind); st16(dest+14,id);
  st32(dest+16,flags); st16(dest+20,0);
  stop(base+0x44e4c5);
  assert.equal(R[SP],stack-40);
  return ld32(dest+16)>>>0;
}

function maker(id,variant){
  dbgWrite(shot,Buffer.alloc(19000));
  dbgWrite(shot+18187,Buffer.of(id));
  dbgWrite(shot+18878,Buffer.of(0x5a,...Array(10).fill(1),variant,0xa5));
  begin(base+0x4a620e,40);
  R[A0+3]=shot+3554; R[A0+2]=shot+3754; R[D0+2]=shot+3632;
  st32(stack-32,shot);
  dbgWrite(stack-24,Buffer.of(1));
  stop(base+0x4a68df);
  assert.equal(ld8(shot+18187),id);
  return {settings:bytes(shot+18878,13),art:bytes(shot+3554,2).readUInt16LE(),
    effect:bytes(shot+3754,2).readUInt16LE(),effectDetail:bytes(shot+3756,2).readUInt16LE()};
}

test('E126 live: direct jobs normalise both copies only for accepted ART files',
  {skip:!existsSync(mainFile)},()=>{
  const sym=setup('live');
  for(const state of [0x03000400,0x030007ff,0x01000400,0x03000000,0x03000c00]){
    for(const mask of [0x3fff,0x1555,0x2aaa,0]){
      st32(tail,state); st16(sym._accepted,mask);
      for(const kind of [0,1,2]) for(const id of [...artIds,110,118,123]) for(const v of [0,1,2,3]){
        const active=state===0x03000400||state===0x030007ff;
        const index=artIds.indexOf(id);
        const accepted=active && kind===1 && index>=0 && (mask&(1<<index));
        const expected=accepted?1:v;
        const word=effectWord(id,v,0x8bfc0,kind);
        assert.deepEqual(bytes(dest+12,4),Buffer.of(kind,expected,id,0));
        assert.equal(ld32(dest+11952),kind*0x1000000+expected*65536+id);
        if(accepted) assert.equal(word,id===104?0x80000:0);
      }
    }
  }
});

for(const version of ['single','live']) test(`E126 single: both ART request builders, job effects and MakerNotes follow the accepted bit (${version})`,
  {skip:!existsSync(mainFile)},()=>{
  const input=artIds.map((id,i)=>{
    const data=Buffer.alloc(722); data.write('LUT1'); data[6]=32;
    data.write(`LOOK ${i+1}`,706);
    return data;
  });
  const ids=[...artIds,110,111,112,113,114,115,116,117,118,123,255];
  const cases=ids.flatMap(id=>[0,1,2,3].map(v=>[id,v]));
  const flags=0xfabfffff;
  function capture(id,v){
    const req=requests(id,v);
    return [req,effectWord(id,req[0][1],flags),maker(id,v)];
  }
  setup('passes');
  fresh();
  const original=cases.map(([id,v])=>capture(id,v));
  const sym=setup(version);
  fresh();
  assert.deepEqual(cases.map(([id,v])=>capture(id,v)),original);
  // Both non-ART exceptions in the output builder take priority over a file.
  st32(tail,0x03000400); st16(sym._accepted,0x3fff);
  for(const mode of [8193,8198]){
    st16(handle+68,mode); st16(handle+78,2);
    assert.deepEqual(requests(121,3)[1].subarray(0,2),Buffer.of(0,0));
  }
  st16(handle+68,0); st16(handle+78,0);
  for(const mask of [0x3fff,0x1555,0x2aaa,0]){
    fresh(0x104);
    load(input.map((file,i)=>mask&(1<<i)?file:i%2?null:Buffer.alloc(722)),{wide:true});
    assert.equal(bytes(sym._accepted,2).readUInt16LE(),mask);
    for(const [index,[id,v]] of cases.entries()){
      const i=artIds.indexOf(id);
      const actual=capture(id,v);
      if(i<0 || !(mask&(1<<i))){
        assert.deepEqual(actual,original[index]);
        continue;
      }
      const [req,word,fields]=actual;
      const packed=Buffer.of(1,1,id,0);
      assert.deepEqual(req,[packed,packed]);
      assert.equal(word,((flags&~0xebfc0)|(id===104?0x80000:0))>>>0);
      assert.equal(effectWord(id,1,0),id===104?0x80000:0);
      assert.deepEqual(fields.settings,Buffer.of(0x5a,...Array(10).fill(0),1,0xa5));
      const code=[2,1,3,4,6,5,9,10,14,20,25,33,36,39][i];
      assert.deepEqual([fields.art,fields.effect],[code,code]);
      descriptions(i,`LOOK ${i+1}`,{variant:fields.settings[11],effect:fields.effect,effectDetail:fields.effectDetail});
    }
    if(mask===0x3fff){
      for(const state of [0x01000400,0x03000000,0x03000c04]){
        st32(tail,state);
        assert.deepEqual(cases.map(([id,v])=>capture(id,v)),original);
      }
    }
  }
});

function branch(from,packed,...targets){
  begin(base+from);
  R[A0]=dest; R[D0]=packed; R[D0+3]=packed;
  st32(dest+48,packed);
  setBreakpoints(targets.map(t=>base+t));
  assert.equal(run(400),RUN_BP,`${from.toString(16)}: ${JSON.stringify(S.fault)}`);
  return R[PC]-base;
}
for(const version of ['single','live']) test(`E126 single: bypass only the loaded Vintage and Partial Color branches (${version})`,
  {skip:!existsSync(mainFile)},()=>{
  const sym=setup(version);
  for(const state of [0x03000400,0x030007ff,0x01000400,0x03000000,0x03000c00]){
    for(const mask of [0x3fff,0x1000,0x2000,0xfff]){
      st32(tail,state); st16(sym._accepted,mask);
      const valid=state===0x03000400||state===0x030007ff;
      for(const v of [1,2,3]) for(const id of [102,121,122]){
        const packed=0x01000000+v*65536+id;
        const vintage=id===121 && !(valid && mask&0x1000);
        const partial=id===122 && !(valid && mask&0x2000);
        st32(dest,0x12345678);
        branch(0x4742bf,packed,0x4742e6);
        assert.equal(ld32(dest),vintage?0x12345778:0x12345678);
        assert.equal(branch(0x475d48,packed,0x475d6d,0x475d70),vintage?0x475d6d:0x475d70);
        assert.equal(branch(0x469e77,packed,0x46a0bd,0x469e98),partial?0x46a0bd:0x469e98);
        assert.equal(branch(0x475e7d,packed,0x475f92,0x47603b),partial&&v===2?0x475f92:0x47603b);
      }
    }
  }
});

for(const version of ['passes','single','live']) test(`E126 Key Line and Watercolor: preserve white passes and apply the LUT to image passes (${version})`,
  {skip:!existsSync(mainFile)},()=>{
  const sym=setup(version);
  fresh(0x104);
  const files=Array.from({length:14},(_,i)=>{
    if(i!==10 && i!==11) return null;
    const data=Buffer.alloc(528);
    data.write('LUT1');
    for(let j=0;j<256;j++) data.writeUInt16LE(i+j,16+j*2);
    return data;
  });
  load(files,{wide:true});
  assert.equal(bytes(sym._accepted,2).readUInt16LE(),0xc00);
  const ctx=handle+1024,flag=ctx+2048;
  const white=base+0x5d3740;
  assert.deepEqual(bytes(white,512),Buffer.alloc(512,Buffer.of(255,3)));
  function request(id,pass,attributes,variant){
    // Enter before the request is packed. The firmware supplies a1 itself.
    begin(base+0x476dff,24);
    R[A0]=ctx; R[A0+1]=flag;
    st16(ctx+8,1+256*variant); st16(ctx+10,id);
    st16(ctx+12,pass); st16(ctx+14,attributes);
    dbgWrite(flag-1,Buffer.of(0xaa,0,0x55));
    setBreakpoints([done,base+0x477172]);
    assert.equal(run(2000),RUN_BP,JSON.stringify(S.fault));
    assert.equal(R[SP],R[PC]===done?stack:stack-24);
    assert.deepEqual([ld8(flag-1),ld8(flag+1)],[0xaa,0x55]);
    return [R[PC]===done?R[A0]>>>0:R[PC],ld8(flag)];
  }
  for(const id of [119,120]) for(const pass of [0,0x101,0x500,0x501,0x502,0x601,0x602])
    for(const attr of [0,0x40,0x100,0x201,0x1241,0xf1ef,0x80,0xffff]){
      for(const variant of [1,2]){
        st16(sym._accepted,0x1000);
        const stock=request(id,pass,attr,variant);
        st16(sym._accepted,0xc00);
        const result=request(id,pass,attr,variant);
        if(variant===2 || stock[0]===white) assert.deepEqual(result,stock);
        else assert.deepEqual(result,[bank+512*(id-109),0]);
        if(stock[0]===white) assert.equal(stock[1],1);
      }
    }
});

for(const revision of [true,'passes']) test(`E126 fourteen ART slots: routing, fallback and shot names (${revision===true?'original':'passes'})`,{skip:!existsSync(mainFile)},()=>{
  const sym=setup(revision);
  const ids=[100,101,102,103,104,105,106,107,108,109,119,120,121,122];
  const plain=[...plainIds,61,60,63,62,1584,1849,1161,1162];
  const icons=[...iconIds,603,582,650,583,1585,1850,1163,1164];
  const files=ids.map((id,i)=>{
    const data=Buffer.alloc(722);
    data.write('LUT1'); data[6]=33;
    for(let j=0;j<256;j++) data.writeUInt16LE(3*j+id,16+2*j);
    for(let j=0;j<12;j++) data.writeUInt16LE(i+j,528+2*j);
    data.write(i===13?'LAST 1234567890':`TEST ${i+1}`,706);
    return data;
  });
  function route(id,variant,wheel){
    const sp=stack+1024,ctx=sp+256;
    begin(base+(wheel?0x4751c6:0x476f55),wheel?0:24,sp);
    R[D0+1]=0x01000000+variant*65536+id;
    R[A0]=ctx; R[A0+1]=ctx+12; R[D0+3]=ctx+128;
    st16(ctx+12,0x601);
    st16(ctx+14,0x100);
    const dest=wheel?base+0x475487:done;
    setBreakpoints([dest,base+0x477172,base+0x475438,base+0x47534e]);
    assert.equal(run(S.limit),RUN_BP,`${id}/${variant}/${wheel}: ${JSON.stringify(S.fault)}`);
    if(R[PC]!==dest) return R[PC];
    assert.equal(R[SP],sp);
    if(wheel) return [R[A0+1]>>>0,R[D0]>>>0];
    return R[A0]>>>0;
  }
  const pair=(id,v)=>[route(id,v,false),route(id,v,true)];
  fresh();
  const original=language(8);
  const fallback=ids.map(id=>pair(id,1));
  assert.deepEqual(fallback.slice(6).map(([y])=>y-base),
    [0x5b6a0e,0x5b6c0e,0x5b700e,0x5b7a0e,0x477172,0x5acc04,0x5b8c0e,0x5acc04]);
  assert.deepEqual(fallback.slice(6).map(([,w])=>(Array.isArray(w)?w[0]:w)-base),
    [0x5c1320,0x475438,0x475438,0x47534e,0x5c11b8,0x5c13f0,0x5c1338,0x5c1338]);
  const alternatives=()=>ids.flatMap(id=>[pair(id,2),pair(id,3)]);
  const alt=alternatives();
  const before=ids.map((_,i)=>descriptions(i,names[i]??stock));
  for(const mask of [0x3fff,0,0x1555,0x2aaa,...ids.map((_,i)=>1<<i)]){
    fresh(0x104);
    const input=files.map((f,i)=>mask&(1<<i)?f:i%2?null:Buffer.alloc(722));
    load(input,{wide:true,during:i=>{
      assert.equal(ld32(tail),0x01000504);
      assert.deepEqual(pair(ids[i],1),fallback[i]);
      assert.equal(lookup(icons[i]),original(icons[i]));
    }});
    assert.equal(bytes(sym._accepted,2).readUInt16LE(),mask);
    assert.equal(ld32(tail),mask?0x03000504:0x08000104);
    assert.deepEqual(bytes(bank+0x4000,64),Buffer.alloc(64,0xa5));
    for(const [i,id] of ids.entries()){
      const selected=!!(mask&(1<<i));
      const name=files[i].subarray(706).toString().split('\0')[0];
      const [curve,colour]=pair(id,1);
      if(selected || (mask && i<6)){
        assert.equal(curve,bank+i*512);
        const w=bank+0x1c00+24*i;
        if(i!==4) assert.deepEqual(colour,[w,w+12]);
        if(selected){
          assert.deepEqual(bytes(curve,512),files[i].subarray(16,528));
          if(i!==4) assert.deepEqual(bytes(w,24),files[i].subarray(528,552));
        }else{
          assert.deepEqual(bytes(curve,512),bytes(builtins+i*512,512));
          assert.deepEqual(bytes(w,24),bytes(builtins+0xc00+i*24,24));
        }
      }else assert.deepEqual([curve,colour],fallback[i]);
      for(const entry of [plain[i],icons[i]]){
        const address=lookup(entry);
        if(!selected) assert.equal(address,original(entry));
        else{
          const prefix=entry===icons[i]?12:0;
          if(prefix) assert.deepEqual(bytes(address,prefix),bytes(original(entry),prefix));
          assert.equal(bytes(address+prefix,2*(name.length+1)).toString('utf16le'),name+'\0');
        }
      }
      if(mask===0x3fff || mask===0x1555 || mask===0x2aaa){
        const expected=selected?name:names[i]??stock;
        const after=descriptions(i,expected);
        for(const type of [0,1,2]) assert.ok(before[i][type].equals(after[type]));
        descriptions(i,[1,3,8].includes(i)?expected:stock,{variant:0});
        descriptions(i,stock,{variant:2});
        descriptions(i,stock,{effectDetail:1});
        descriptions(i,'My caption',{input:'My caption'});
      }
    }
    if(mask!==0x3fff) continue;
    assert.deepEqual(alternatives(),alt);
    for(const i of [1,3,8]){
      // Replay stock's variant normalisation from the real shot byte.
      for(const v of [0,1,2]){
        begin(base+0x49ca4b,8);
        R[D0]=handle+32; R[D0+1]=handle; R[A0]=handle+34; R[A0+1]=handle+35;
        dbgWrite(handle+18187,Buffer.of(ids[i])); dbgWrite(handle+18889,Buffer.of(v));
        stop(done);
        assert.deepEqual([...bytes(handle+32,4)],[ids[i],0,1,v||1]);
      }
    }
    for(let id=0;id<2536;id++) if(![...plain,...icons].includes(id)) assert.equal(lookup(id),original(id));
    for(const id of [0,99,110,111,112,113,114,115,116,117,118,123,255]) descriptions(0,stock,{id});
    for(const word of [0x03000004,0x03000c04,0x01000400]){
      st32(tail,word);
      assert.deepEqual(ids.map(id=>pair(id,1)),fallback);
      assert.equal(lookup(1164),original(1164));
      descriptions(13,stock);
    }
  }
  fresh();
  const short=Buffer.from(files[13].subarray(0,528));
  short[6]=0;
  load([...files.slice(0,13),short],{wide:true,closeError:10,io:{11:{returned:528}}});
  assert.equal(bytes(sym._accepted,2).readUInt16LE(),0x33ff);
  assert.equal(lookup(1164),original(1164));
  descriptions(13,stock);
  assert.deepEqual(bytes(bank+0x1c00+13*24,24),Buffer.alloc(24));
  // All optional sections present, then one invalid value per section.
  const rich=Buffer.from(files[0]);
  rich[6]=63;
  for(const off of [552,560,568,570,572]) rich.writeUInt16LE(256,off);
  const malformed=[16,528,552,570,574,702,703,704,706].map(off=>{
    const f=Buffer.from(rich);
    f.writeUInt16LE(0x7f7f,off);
    return f;
  });
  fresh();
  load([rich,...malformed,...Array(3).fill(null),files[13]],{wide:true});
  assert.equal(bytes(sym._accepted,2).readUInt16LE(),0x2001);
  assert.deepEqual(bytes(bank+0x1e20,18),rich.subarray(552,570));
  begin(base+0x4741ef);
  R[D0+3]=0x01010064;
  stop(base+0x47424f);
  assert.equal(R[A0+1]>>>0,bank+0x1e20);
  seal();
  bypass(sites[1]);
  for(const change of [{art:99},{effect:0},{variant:255}]) descriptions(13,stock,change);
  for(const bad of ['\x1f','ü','1234567890123456']){
    dbgWrite(sym._labels+13*44+12,Buffer.from(bad,'utf16le'));
    descriptions(13,stock);
  }
  for(const record of [1,4,10,34]){
    const local=language(record);
    for(const id of [...plain,...icons]) assert.equal(lookup(id),local(id));
  }
});

test('E126 guest SD bank', {skip:!existsSync(mainFile)}, async t=>{
  const sym=setup();
  const files=Array.from({length:6},(_,i)=>{
    const f=Buffer.alloc(722);
    f.write('LUT1'); f[6]=32; f.write(`LOOK ${i+1}`,706);
    for(let j=0;j<256;j++) f.writeUInt16LE(j*3+21+i,16+j*2);
    return f;
  });
  await t.test('the stock pool checker accepts both outcomes and catches a damaged bank guard',()=>{
    function inspect(bad=false){
      begin(base+0x14016a,40);
      S.limit=1000000;
      const failure=base+0x1401d4;
      if(bad) stop(failure,done);
      else stop(done,failure);
    }
    // The native lab starts with zeros. Seed the six pools as the
    // firmware's separate checker expects, using the stock descriptors.
    fresh(4);
    for(let i=0;i<6;i++){
      const d=base+0x5960+16*i;
      const pool=(ld32(d)&0x1fffffff)+0xa0000000;
      const size=ld32(d+4),count=ld32(d+8);
      for(let slot=0;slot<count;slot++){
        const guard=pool+slot*(size+64)+size;
        for(let k=0;k<64;k+=4) st32(guard+k,ld32(d+12)|slot);
      }
    }
    inspect();
    load(files);
    seal();
    checkDispatch(bank);
    inspect();
    for(const offset of [0,60]){
      const address=bank+0x4000+offset;
      st32(address,0);
      inspect(true);
      assert.equal(R[A0]>>>0,address);
      st32(address,0xdeb4002a);
    }
    st32(tail,4);
    load([]); // Release an unused reservation before checking the guards again.
    assert.equal(ld32(tail),0x04000004);
    inspect();
  });
  await t.test('only the twelve English menu entries follow the selected bank',()=>{
    fresh();
    const original=language(8);
    const ids=[...plainIds,...iconIds];
    const checkOriginal=()=>{for(const id of ids) if(id!==64 && id!==601) assert.equal(lookup(id),original(id));};
    checkOriginal();
    load(files,{during:checkOriginal});
    const count=(resources.readUInt32LE(0x540de4)-resources.readUInt32LE(0x540de0))/4;
    assert.equal(count,2536);
    for(let id=0;id<count;id++){
      if(!ids.includes(id)) assert.equal(lookup(id),original(id),`English ID ${id}`);
    }
    for(let i=0;i<6;i++){
      const icon=lookup(iconIds[i]),plain=lookup(plainIds[i]);
      assert.equal(icon,bank+0x1000+44*i);
      assert.equal(plain,icon+12);
      assert.deepEqual(bytes(icon,12),bytes(original(iconIds[i]),12));
      assert.equal(bytes(plain,14).toString('utf16le'),`LOOK ${i+1}\0`);
    }
    for(let record=1;record<=34;record++){
      if(record===8) continue;
      const local=language(record);
      for(const id of ids) assert.equal(lookup(id),local(id),`record ${record}, ID ${id}`);
      // Record 4's table starts 14 entries later. Its ID 50 occupies
      // the same RAM address as English ART5, but is a different string.
      if(record===4) assert.equal(lookup(50),local(50));
    }
    fresh();
    language(8);
    load(files,{during:seal});
    assert.equal(lookup(64),sym._labels+44*4+12);
  });
  await t.test('English ART5 status follows the loader without leaking into EXIF or other languages',()=>{
    const messages=['SD NO ALBUM','SD READING','SD READY','SD LOST','SD NO FILE','SD BUSY',
      'SD LOST','SD READ ERR','SD INVALID','SD LOW MEM'];
    const english=language(8);
    for(const phase of [...messages.keys(),10,255]){
      fresh(phase<<24);
      const message=messages[phase]??'SD LOST';
      const plain=lookup(64),icon=lookup(601);
      assert.equal(plain,icon+12);
      assert.deepEqual(bytes(icon,12),bytes(english(601),12));
      assert.equal(bytes(plain,2*(message.length+1)).toString('utf16le'),message+'\0');
      descriptions(4);
    }
    fresh();
    for(let id=0;id<2536;id++) if(id!==64 && id!==601) assert.equal(lookup(id),english(id));
    for(let record=1;record<=34;record++){
      if(record===8) continue;
      const local=language(record);
      for(const id of [64,601,50]) assert.equal(lookup(id),local(id));
    }
  });
  await t.test('distinguish no opens, failed reads, failed closes and rejected contents',()=>{
    for(const [input,opts,phase] of [
      [[],{},4],[[files[0]],{io:[{returned:0}]},7],[[files[0]],{closeError:0},7],
      [[Buffer.alloc(722),files[0].subarray(0,527)],{},8]
    ]){
      fresh(0x104);
      load(input,opts);
      seal();
      assert.equal(ld32(tail),(phase<<24)|0x104);
      checkDispatch(builtins);
      bypass(sites[1]);
    }
  });
  await t.test('the file reader uses its destination argument and returns zero on cancellation',()=>{
    const dst=bank+0x2100;
    for(const state of [1,4]){
      fresh((state<<24)|0x400);
      begin(sym._read_lut);
      R[D0]=bank+0x2000;
      R[D0+1]=dst;
      R[D0+2]=722;
      R[A0+2]=0x123456;
      if(state===1){
        stop(open);
        R[A0]=handle;
        st32(handle+268,722);
        st32(handle+308,0);
        stop(read);
        assert.deepEqual([R[A0]>>>0,R[D0],R[D0+1]],[dst,1,722]);
        R[D0]=722;
        st32(handle+308,722);
        stop(close);
        R[D0]=0;
      }
      stop(done);
      assert.deepEqual([R[D0],R[D0+2],R[A0+2],R[SP]],[state===1?722:0,722,0x123456,stack]);
    }
  });
  await t.test('the physical ART5 fixture changes only its own name without a second stream start',()=>{
    const art5=Buffer.alloc(722);
    art5.write('LUT1'); art5[6]=32; art5.write('SD TRI-X',706);
    bytes(builtins+4*512,512).copy(art5,16);
    assert.equal(createHash('sha256').update(art5).digest('hex'),
      'de665479a08a8c16001300c50daedcbd6a4c3d02cf3c29c399a15952529bff63');
    fresh(0x104);
    seal();
    language(8);
    load([null,null,null,null,art5],{during:()=>{
      checkDispatch(builtins);
      assert.equal(bytes(lookup(64),22).toString('utf16le'),'SD READING\0');
    }});
    assert.equal(ld32(tail),0x03000504);
    checkDispatch(bank);
    assert.equal(ld8(sym._accepted),16);
    assert.deepEqual(bytes(bank,0xc90),bytes(builtins,0xc90));
    assert.deepEqual(bytes(sym._matrix,18),bytes(builtins+0xe20,18));
    const expected=bytes(base+0x3d400,264);
    expected.write('SD TRI-X\0',4*44+12,'utf16le');
    assert.deepEqual(bytes(bank+0x1000,264),expected);
    assert.deepEqual(bytes(bank+0x1108,16),Buffer.alloc(16,0xa5));
    assert.equal(bytes(lookup(64),18).toString('utf16le'),'SD TRI-X\0');
    assert.equal(bytes(lookup(67),16).toString('utf16le'),'LEICA M\0');
    descriptions(4,'SD TRI-X');
    descriptions(0);
  });
  await t.test('all JPEG and ORF descriptions follow the selected bank and preserve other metadata',()=>{
    fresh();
    const before=names.map((_,i)=>descriptions(i));
    const custom=files.map(f=>Buffer.from(f));
    custom[0].write('CARD 1234567890',706);
    load(custom);
    for(let i=0;i<6;i++){
      const after=descriptions(i,i===0?'CARD 1234567890':`LOOK ${i+1}`);
      // exif verifies the IFD entry and masks just its 32-byte payload.
      for(let type=0;type<3;type++) assert.ok(after[type].equals(before[i][type]));
      descriptions(i,stock,{variant:2});
      descriptions(i,'User text',{input:'User text'});
    }
    for(const id of [0,106,113]) descriptions(0,stock,{id});
  });
  await t.test('all six remain private until completion, then survive remount and restart',()=>{
    fresh();
    load(files,{site:sites[1],during:i=>{
      assert.equal(ld32(tail),0x01000400);
      checkDispatch(builtins);
      if(i===3) bypass(sites[0]);
    }});
    assert.equal(ld32(tail),0x03000400);
    checkDispatch(bank);
    seal();
    assert.equal(ld32(tail),0x03000400);
    // Start at slot 42: the stock allocator must wrap, not alias the bank.
    st32(0xa0ab02ac,41);
    for(let i=0;i<42;i++) assert.equal(allocate(),0xa02ba540+16448*i);
    assert.equal(ld32(tail-4)>>>0,0xffffffff);
    assert.equal(ld32(tail),0x030007ff);
    bypass(sites[0]);
    seal();
    checkDispatch(bank);
    assert.equal(ld8(sym._accepted),63);
    assert.deepEqual(samples(bank),[21,22,23,24,25,26]);
    for(let i=0;i<6;i++) assert.equal(bytes(sym._labels+i*44+12,14).toString('utf16le'),`LOOK ${i+1}\0`);
    assert.deepEqual(bytes(bank+0x4000,64),Buffer.alloc(64,0xa5));
  });
  await t.test('preserve earlier allocations including FAT16 and exFAT startup words',()=>{
    for(const word of [1,4,7,0x104,0x380]){
      fresh(word);
      load(files,{during:()=>assert.equal(ld32(tail),0x01000400|word)});
      seal();
      assert.equal(ld32(tail),0x03000400|word);
      checkDispatch(bank);
    }
  });
  await t.test('pool headroom depends on free count, not which slots the filesystem uses',()=>{
    for(let word=0;word<1024;word++){
      const used=word.toString(2).replaceAll('0','').length;
      st32(tail,word);
      begin(sym.claim);
      stop(done);
      assert.equal(R[A0]>>>0,used<=3?bank:0);
      assert.equal(ld32(tail),word|(used<=3?0x01000400:0x05000000));
      for(const afterOpen of [false,true]){
        begin(sym._read_lut);
        R[D0]=bank+0x2000;
        R[D0+1]=bank+0x2100;
        dbgWrite(sym._progress,Buffer.from([4]));
        st32(tail,0x01000400|(afterOpen?0:word));
        if(!afterOpen && used>8){
          stop(done);
          assert.equal(R[D0],0);
          assert.equal(ld8(sym._progress),9);
          continue;
        }
        stop(open);
        st32(tail,0x01000400|word);
        R[A0]=handle;
        st32(handle+268,722);
        st32(handle+308,0);
        stop(used<=8?read:close);
        assert.equal(ld8(sym._progress),used<=8?7:9);
      }
    }
  });
  await t.test('pool pressure before and during open skips reads without leaking the handle',()=>{
    for(const occupied of [0x1ff,0x3fe,0x3ff]){
      fresh(4);
      begin(sites[0]);
      R[A0]=album; R[A0+1]=mode;
      stop(open);
      st32(tail-4,0xffffffff);
      st32(tail,ld32(tail)|occupied);
      R[A0]=handle;
      st32(handle+268,722);
      st32(handle+308,0);
      stop(close);
      assert.equal(R[A0],handle);
      R[D0]=0;
      stop(open);
      assert.deepEqual([R[A0],R[A0+1],R[SP]],[album,mode,stack-4]);
      assert.equal(ld32(tail),0x09000004|occupied);
      assert.equal(ld32(tail-4)>>>0,0xffffffff);
      seal();
      checkDispatch(builtins);
    }
  });
  await t.test('lost ownership cannot publish, release or serve stale data on restart',()=>{
    fresh();
    load(files);
    seal();
    const original=language(8);
    st32(tail,0x030007ff);
    descriptions(0,'LOOK 1');
    assert.equal(lookup(67),bank+0x1000+12);
    for(const word of [0x03000004,0x03000c04]){
      st32(tail,word);
      checkDispatch(builtins);
      descriptions(0);
      assert.equal(lookup(67),original(67));
      seal();
      assert.equal(ld8(tail+3),6);
      st32(tail,0x06000404);
      seal();
      checkDispatch(builtins);
    }
    st32(tail,0x02000004);
    seal();
    assert.equal(ld32(tail),0x06000004);
    fresh();
    load(files,{lastSlot:0,during:()=>st32(tail,0x01000004)});
    assert.equal(ld32(tail),0x06000004);
    assert.equal(ld8(sym._progress),7);
    assert.equal(ld8(sym._accepted),0);
    assert.deepEqual(bytes(bank,512),bytes(builtins,512));
    seal();
    checkDispatch(builtins);
  });
  await t.test('late completion publishes all six before a second stream boundary',()=>{
    fresh(4);
    load(files,{during:i=>{
      if(i!==2) return;
      st32(0xa0ab02ac,31);
      assert.equal(allocate(),0xa02ba540+32*16448);
      seal();
      checkDispatch(builtins);
    }});
    assert.equal(ld32(tail),0x03000405);
    checkDispatch(bank);
    descriptions(4,'LOOK 5');
    seal();
    bypass(sites[1]);
    assert.equal(ld32(tail),0x03000405);
    checkDispatch(bank);
    descriptions(4,'LOOK 5');
    st32(0xa0ab02ac,41);
    assert.equal(allocate(),0xa02ba540);
  });
  await t.test('an album open after live view activates without a restart',()=>{
    fresh(4);
    seal();
    assert.equal(ld32(tail),4);
    load(files);
    assert.equal(ld32(tail),0x03000404);
    assert.equal(ld8(sym._accepted),63);
    checkDispatch(bank);
  });
  await t.test('ownership lost during open closes the handle and stops before reading',()=>{
    fresh(4);
    begin(sites[0]);
    R[A0]=album; R[A0+1]=mode;
    stop(open);
    assert.equal(bytes(R[A0],18).toString(),'C:\\LOOKS\\ART1.LUT\0');
    const saved=R.slice();
    st32(tail,0x01000004);
    seal();
    R.set(saved);
    R[A0]=handle;
    st32(handle+268,722);
    st32(handle+308,0);
    stop(close);
    assert.equal(R[A0],0x60200000);
    R[D0]=0;
    stop(open);
    assert.deepEqual([R[A0],R[A0+1],R[SP]],[album,mode,stack-4]);
    assert.equal(ld32(tail),0x06000004);
    assert.equal(ld8(sym._accepted),0);
    checkDispatch(builtins);
  });
  await t.test('exact length, fresh handle and complete read are required per file',()=>{
    const sized=[527,528,722,1024,1025,2048].map((n,i)=>{
      const data=Buffer.alloc(n);
      files[i].copy(data);
      data[6]=0;
      return data;
    });
    fresh();
    load(sized);
    seal();
    assert.equal(ld8(sym._accepted),14);
    assert.deepEqual(samples(bank),[0,22,23,24,4,12]);
    fresh();
    load(files,{io:[
      {length:1024,returned:722}, // Valid LUT1 prefix of a longer file.
      {end:721},{finalSize:723},{position:1},{length:1024,finalSize:722}
    ]});
    seal();
    assert.equal(ld8(sym._accepted),32);
    assert.deepEqual(samples(bank),[0,8,12,20,4,26]);
    descriptions(0);
    descriptions(5,'LOOK 6');
  });
  await t.test('missing, truncated, oversized and failed closes keep their built-ins',()=>{
    fresh();
    load([files[0],null,files[2].subarray(0,721),Buffer.concat([files[3],Buffer.alloc(303)]),
      files[4],files[5]],{closeError:5});
    seal();
    checkDispatch(bank);
    assert.equal(ld8(sym._accepted),17);
    assert.deepEqual(samples(bank),[21,8,12,20,25,12]);
    descriptions(0,'LOOK 1');
    descriptions(2);
    descriptions(5);
    assert.deepEqual(bytes(sym._labels+44,132),bytes(base+0x3d400+44,132));
    assert.deepEqual(bytes(sym._wheels+24,120),bytes(builtins+0xc00+24,120));
  });
  await t.test('no accepted files, no card and a busy pool never activate private data',()=>{
    fresh();
    load([]);
    assert.equal(ld32(tail),0x04000000);
    seal();
    checkDispatch(builtins);
    for(const word of [0,15,0x3c0,0x400,0x7ff]){
      fresh(word);
      if(word) bypass(sites[0]);
      seal();
      if(word) bypass(sites[0]);
      checkDispatch(builtins);
      assert.equal(ld32(tail),word?0x05000000|word:0);
      assert.deepEqual(bytes(bank,0x4040),Buffer.alloc(0x4040,0xa5));
    }
  });
});
