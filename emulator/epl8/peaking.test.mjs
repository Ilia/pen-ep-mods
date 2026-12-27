// Bounded guest replays, not a claim that TAKE or the ISP ran in the lab.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {existsSync,mkdtempSync,readFileSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import test from 'node:test';
import {readBin} from '../../third_party/om-emu/emu/host/boot.mjs';
import {MODELS} from '../../third_party/om-emu/emu/src/fw/models.mjs';
import {R,S,PC,SP,MDR,A0,D0} from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import {run,resetInterp,setBreakpoints,RUN_BP} from '../../third_party/om-emu/emu/src/core/interp.mjs';
import {initMemory,addRegion,DRAM_OFF,K_RAM,dbgWrite,dbgRead,ld8,ld16,ld32,st8,st16,st32}
  from '../../third_party/om-emu/emu/src/core/mem.mjs';

const file='build/OLY_E_126_1100_0000_0000/b0.bin';
const base=0x7d971020, record=0x62200000, model=record+0x1000, image=record+0x2000;
const params=record+0x6000, job=record+0x7000, output=record+0x8000, block=output+6056;
const stack=record+0xe000, done=stack+256, selection=record+0xf000, entry=record+0x10000;
const bytes=(a,n)=>Buffer.from(dbgRead(a,n));

function memory(address,size){
  initMemory(32<<20);
  resetInterp();
  let off=DRAM_OFF;
  for(const [start,length] of [[address,size],[record,0x20000],[0x60740000,0x10000],
    [0xa0ac0000,0x10000],[0x9e000000,0x10000]]){
    addRegion({base:start,size:length,kind:K_RAM,off,name:'peaking fixture'});
    off+=length;
  }
}

const baseline='build/e-pl8-v27-crops-exif-2/card/DCOLYMP/E1269999.BIN';
MODELS.E126={rom_len:0x11fffc0,rom_sha256:'14c68eba790445f4b33692a80eafd10b1265eb6633c1e180b6089c8c225fedbd'};
function setup(candidate=false){
  const main=candidate?readBin(baseline,'E126').rom:readFileSync(file);
  assert.equal(createHash('sha256').update(main).digest('hex'),candidate?
    '40b1e137add6820469f0d77cf103cf80579c4e5d34a49d115ea680e1f97cc222':
    MODELS.E126.rom_sha256);
  memory(base,0x1200000);
  dbgWrite(base,main);
}

function execute(start,frame,a0,a1=0,d0=0,d1=0,stop=done,finalFrame=0,origin=base,extra={}){
  R.fill(0);
  Object.assign(R,extra);
  R[PC]=origin+start; R[SP]=stack-frame; R[MDR]=done;
  R[A0]=a0; R[A0+1]=a1; R[D0]=d0; R[D0+1]=d1;
  st32(stack,done);
  st32(stack-256,0xba5eba11);
  S.insns=0; S.fault=null; S.limit=10000;
  setBreakpoints([stop]);
  assert.equal(run(S.limit),RUN_BP,`PC ${R[PC].toString(16)}: ${JSON.stringify(S.fault)}`);
  assert.equal(R[PC],stop);
  assert.equal(R[SP],stack-finalFrame);
  assert.equal(ld32(stack-256)>>>0,0xba5eba11);
}

// Return from the setting and service lookups only. Stop immediately
// before the virtual startMFAssist call and inspect its colour argument.
function assist(start,settings,normalised){
  R.fill(0);
  R[PC]=base+start; R[SP]=stack; S.insns=0; S.limit=1000; S.fault=null;
  const stop=base+(start===0x8d1d38?0x8d1d6f:0x8c58cb);
  const resume=base+(start===0x8d1d38?0x8d1d52:0x8c589e);
  setBreakpoints([base+0x8bbced,base+0x8d5cf3,stop,resume]);
  for(const [id,value] of settings){
    assert.equal(run(100),RUN_BP);
    assert.equal(R[PC],base+0x8bbced);
    assert.equal(R[D0],id);
    R[D0]=value; R[PC]=R[MDR]; R[SP]+=24;
  }
  if(settings.at(-1)[0]===566){
    assert.equal(run(100),RUN_BP);
    assert.equal(R[PC],resume);
    assert.equal(R[D0],normalised??settings.at(-1)[1]);
    setBreakpoints([base+0x8d5cf3,stop]);
  }
  assert.equal(run(100),RUN_BP);
  assert.equal(R[PC],base+0x8d5cf3);
  assert.equal(bytes(R[A0],14).toString(),'startMFAssist\0');
  st32(job,params);
  R[A0]=job; R[PC]=R[MDR]; R[SP]+=12;
  assert.equal(run(100),RUN_BP);
  assert.equal(R[PC],stop);
  assert.equal(R[SP],stack);
  return R[A0+1];
}

test('E126: Peaking Settings menu values and both MF Assist callers',{skip:!existsSync(file)},()=>{
  setup();
  const lang=readFileSync(file.replace('b0.bin','b1.bin'));
  const text=id=>{
    const start=lang.readUInt32LE(0x55da48+4*id)-0xbfd09820+0x540600;
    return lang.toString('utf16le',start,start+64).split('\0')[0];
  };
  assert.equal(text(ld16(base+0xcb699e)),'Peaking Settings');
  assert.equal(ld16(base+0xcb6994),566);
  assert.equal(ld16(base+0xcb6996),2);
  for(const table of [0xcb69ac,0xceb05c]){
    const first=ld32(base+table);
    assert.deepEqual([0,12].map(i=>[ld32(first+i),text(ld16(first+i+6))]),[[1,'White'],[2,'Black']]);
  }
  for(const [id,value] of [[566,1],[567,0]]){
    execute(0x279cff,4,0,0,id);
    assert.equal(R[D0],value);
  }
  assert.equal(assist(0x8d1d38,[[567,0]]),0);
  for(const [setting,api] of [[1,2],[2,1],[3,1],[4,1]]){
    assert.equal(assist(0x8d1d38,[[567,1],[566,setting]]),api);
    assert.equal(assist(0x8c5894,[[566,setting]]),api);
  }
});

test('E126: only enabled colour changes request a refresh in the peaking comparator',{skip:!existsSync(file)},()=>{
  setup();
  for(const [enabled,field,expected] of [[1,564,2],[0,564,0],[1,565,0],[1,566,0]]){
    dbgWrite(record,Buffer.alloc(636));
    st8(record+302,enabled);
    st8(record+564,1);
    dbgWrite(model,bytes(record,636));
    st8(model+field,2);
    st16(output,0xffff);
    execute(0x4d40f6,20,record,model,output);
    assert.equal(ld16(output),expected);
  }
});

function request(colour,enabled,level=2,highlight=1){
  dbgWrite(record,Buffer.alloc(0xc000));
  st16(0xa0ac4878,0);
  const source=0xa0ac48c8;
  dbgWrite(source,Buffer.alloc(636));
  st8(source+302,enabled);
  dbgWrite(source+471,Buffer.from([colour,level,highlight]));
  execute(0x4cce0b,0,0,0,0,0,base+0x4ccebc,40);
  assert.deepEqual([...bytes(source+564,3)],[colour,level,highlight]);
  dbgWrite(record,bytes(source,636));
  st8(model+23,0xa5);
  execute(0x4d34bd,40,record,model+8,model+12,model+23);
  assert.equal(R[D0],0);
  return ld8(model+23);
}

test('E126: the image settings transfer skips the level and highlight bytes',{skip:!existsSync(file)},()=>{
  setup();
  for(const enabled of [0,1]){
    let reference;
    for(const [level,highlight] of [[0,0],[1,0],[2,0],[3,0],[3,1],[255,255]]){
      assert.equal(request(2,enabled,level,highlight),enabled?2:0xa5);
      st32(model+12,record);
      dbgWrite(output,Buffer.alloc(2048,0xa5));
      execute(0x4d5818,164,model,output);
      assert.equal(R[D0],0);
      assert.deepEqual([...bytes(output+1723,2)],enabled?[level,highlight]:[0,0]);
      st8(output+1721,0x71);
      st8(output+1725,0x75);
      st32(stack-32+4,output);
      st32(stack-32+8,image);
      execute(0x4e5d6c,32,0,0,0,0,base+0x4e5dec,32);
      assert.equal(ld8(image+5480),0x71);
      assert.equal(ld8(image+5482),0x75);
      reference ??=bytes(image,0x4000);
      assert.deepEqual(bytes(image,0x4000),reference);
    }
  }
});

test('E126: stock colour guards skip unknown types instead of creating two extra colours',{skip:!existsSync(file)},()=>{
  setup();
  for(const colour of [0,1,2,3,4,255]){
    for(const enabled of [0,1]){
      const expected=enabled && (colour===1 || colour===2) ? colour : 0xa5;
      assert.equal(request(colour,enabled),expected);
      st32(stack-32+8,record);
      R[A0+2]=image;
      st8(image,0xa5);
      R[PC]=base+0x4dec8c; R[SP]=stack-32;
      setBreakpoints([base+0x4decac]);
      assert.equal(run(100),RUN_BP);
      assert.equal(R[PC],base+0x4decac);
      assert.equal(ld8(image),expected);
    }
  }
});

function prepare(mode,colour){
  if(colour) assert.equal(request(colour,1),colour);
  else dbgWrite(record,Buffer.alloc(0xc000));
  execute(0x3d5772,8,model,image);
  assert.equal(ld8(image+27),colour);
  for(const state of [6,7,8,9]){
    st8(image+11986,state);
    execute(0x4611b1,0,image);
    assert.equal(R[D0],Number(colour!==0 && (state===7 || state===8)));
  }
  st32(job+4,params);
  st32(job+8,output);
  st8(params+16,mode);
}

function render(mode,colour,bank){
  prepare(mode,colour);
  // Supply one image resource to the stock 64-entry search.
  st32(image+5840+76,0x4010);
  execute(0x4613a1,0,image,params);
  assert.equal(R[D0],0);
  assert.equal(ld8(params+(mode===3?602:1085)),colour);
  assert.equal(ld16(params+(mode===3?576:1064)),0xff00);
  execute(0x46b543,20,job);
  assert.equal(ld32(block+4),0x0eee1002);
  dbgWrite(bank,Buffer.alloc(224,0x5a));
  execute(0x441de5,8,bank,block);
  const expected=Buffer.alloc(224,0x5a);
  bytes(block,4).copy(expected,12);
  bytes(block+4,160).copy(expected,56);
  assert.deepEqual(bytes(bank,224),expected);
  return bytes(block,164);
}

function firstPass(colour){
  prepare(0,colour);
  st16(params+12,0xf012);
  st8(params+1085,colour);
  execute(0x46b543,20,job);
  assert.equal(ld32(block+4),0x2000);
  return bytes(block,164);
}

function install(t){
  const dir=mkdtempSync(tmpdir()+'/e126-peaking-');
  t.after(()=>rmSync(dir,{recursive:true,force:true}));
  const prefix='build/toolchain/bin/mn10300-elf-',elf=dir+'/probe';
  execFileSync(prefix+'as',['-o',elf+'.o','emulator/epl8/peaking.S']);
  execFileSync(prefix+'ld',['-Ttext='+entry.toString(16),'-e','entry',
    '--defsym=selection='+selection,'--defsym=get_setting='+(base+0x8bbced),
    '--defsym=white_resume='+(base+0x46ba2e),'--defsym=black_resume='+(base+0x46ba11),
    elf+'.o','-o',elf]);
  execFileSync(prefix+'objcopy',['-O','binary',elf,elf+'.bin']);
  dbgWrite(entry,readFileSync(elf+'.bin'));
  const symbols=execFileSync(prefix+'nm',[elf],{encoding:'utf8'});
  for(const [offset,name] of [[0x46ba28,'white'],[0x46ba0b,'black']]){
    const site=base+offset;
    assert.equal(bytes(site,6).toString('hex'),'fcccffffff00');
    const target=symbols.match(new RegExp(`^([0-9a-f]+) T ${name}$`,'m'));
    assert.ok(target);
    const jump=Buffer.alloc(5,0xdc);
    jump.writeInt32LE(parseInt(target[1],16)-site,1);
    dbgWrite(site,jump);
  }
  for(const offset of [0x8d1d4b,0x8c5897]){
    const site=base+offset;
    assert.equal(site+bytes(site,7).readInt32LE(1),base+0x8bbced);
    const call=Buffer.from('dd000000000004','hex');
    call.writeInt32LE(entry-site,1);
    dbgWrite(site,call);
  }
}

// In API order. Each row holds the common offset, packed colour and gain.
const colours=[[1,-40,0xffffff,1024],[2,40,0xffffff,-1024],[3,40,0xff,1024],[4,-40,0xffff,1024]];
function checkColour(command,offset,packed,gain){
  assert.equal(command.readUInt32LE(4),0x0eee1002);
  assert.deepEqual([56,58,60].map(i=>command.readInt16LE(i)),Array(3).fill(offset));
  assert.equal(command.readUInt32LE(96),packed);
  assert.deepEqual([112,114,116].map(i=>command.readInt16LE(i)),Array(3).fill(gain));
}

const pen=process.env.PEN_F_BIN ?? '../firmware-archive/PEN-F/OLY_E_122_3101_0000_0000.BIN';
const origin=0x60021020;
function referenceBody(){
  const fw=readBin(pen,'E122');
  assert.ok(fw.stock);
  // Map the relevant processing routines and their tables only.
  memory(origin+0x400000,0x300000);
  dbgWrite(origin+0x400000,fw.rom.subarray(0x400000,0x700000));
  return fw;
}

test('PEN-F 3.1: verify the four stock FF00 commands against the reference body',{skip:!existsSync(pen)},()=>{
  const fw=referenceBody();
  const names=Buffer.from(fw.rom.subarray(0x97294c,0x9729e8)).toString();
  for(const [id,offset,packed,gain] of colours){
    assert.match(names,new RegExp(`PEAKING_COLOR_${['NONE','BLACK','WHITE','RED','YELLOW'][id]} +:${id}`));
    for(const mode of [0,3]){
      dbgWrite(record,Buffer.alloc(0xc000));
      st32(job+4,params);
      st32(job+8,output);
      st8(params+16,mode);
      st16(params+(mode===3?576:1092),0xff00);
      st8(params+(mode===3?608:1118),id);
      st8(params+1120,1);
      execute(0x4c929a,20,job,0,0,0,done,0,origin);
      checkColour(bytes(block,164),offset,packed,gain);
      assert.equal(ld32(block+64),0x150000);
    }
  }
});

test('PEN-F 3.1: level changes a separate F012 command byte',{skip:!existsSync(pen)},()=>{
  referenceBody();
  st32(stack-32+4,output);
  st32(stack-32+12,model);
  st32(model,job);
  st32(job+4,params);
  for(const [level,threshold] of [[1,48],[2,36],[3,24],[0,36],[255,36]]){
    st8(output+1723,level);
    st8(output+1724,1);
    st32(stack-32+8,image+36);
    execute(0x54e9bf,32,0,0,0,0,origin+0x54e9d7,32,origin);
    assert.deepEqual([...bytes(image+36+5705,2)],[level,1]);
    st32(stack-32+8,image);
    execute(0x4b662c,32,0,0,0,0,origin+0x4b6640,32,origin,{[A0+2]:params});
    assert.deepEqual([...bytes(params+1119,2)],[level,1]);
    for(const [type,resource,active] of [[0xf012,932,true],[0xf011,932,false],[0xf012,931,false]]){
      st16(params+12,type);
      st16(output,resource);
      st32(image+72,0x5a123456);
      st32(record,0);
      execute(0x491314,32,0,0,0,0,origin+0x49142b,32,origin,{[D0+3]:record});
      assert.equal(ld32(record),active?0x1000:0);
      assert.equal(ld32(image+72),active?0x5a0000ff+(threshold<<16):0x5a123456);
    }
  }
});

function checkProbe(t,candidate){
  setup(candidate);
  const bank=0x9e000800;
  const stock=[0,1,2].map(c=>render(0,c,bank));
  const stockFirst=[0,1,2].map(firstPass);
  assert.notDeepEqual(stockFirst[1],stockFirst[2]);
  install(t);
  for(const [setting,api,override] of [[3,2,3],[1,2,0],[4,1,4],[2,1,0],[0,1,0],[5,1,0],[259,1,0],[260,1,0]]){
    for(const start of [0x8d1d38,0x8c5894]){
      st8(selection,0xa5);
      const replies=start===0x8d1d38?[[567,1],[566,setting]]:[[566,setting]];
      assert.equal(assist(start,replies,override?3-api:setting),api);
      assert.equal(ld8(selection),override);
    }
    assert.equal(assist(0x8d1d38,[[567,0]]),0);
    for(const colour of [0,1,2]) assert.deepEqual(firstPass(colour),stockFirst[colour]);
    assert.deepEqual(render(0,0,bank),stock[0]);
    for(const [mode,target] of [[0,bank],[3,bank+0x4000]]){
      assert.deepEqual(render(mode,3-api,bank),stock[3-api]);
      const expected=Buffer.from(stock[api]);
      if(override===3) stock[1].copy(expected,112,112,120);
      if(override) expected.writeUInt32LE(override===3?0xff:0xffff,96);
      const command=render(mode,api,target);
      assert.deepEqual(command,expected,`mode=${mode} setting=${setting}`);
      assert.equal(command.readUInt32LE(64),0x2a0000);
      checkColour(command,...colours[(override||api)-1].slice(1));
    }
  }
}

test('E126: apply the PEN-F packed colours only on matching requests',
  {skip:!existsSync(file)},t=>checkProbe(t,false));
test('E126: repeat the colour probe on the camera-tested crops and EXIF baseline',
  {skip:!existsSync(baseline)},t=>checkProbe(t,true));
