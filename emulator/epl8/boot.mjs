// Run in a dedicated process: om-emu chooses its board at import time.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { parseArgs } from 'node:util';
import { createInterface } from 'node:readline';
import { MODELS } from '../../third_party/om-emu/emu/src/fw/models.mjs';
import { FACTS, PORTS } from '../../third_party/om-emu/emu/src/fw/ports.mjs';
import { traceCardWrites, trialBufferedLut } from './sd-read.mjs';

const keys={MENU:0x89,OK:4,UP:5,DOWN:6,LEFT:7,RIGHT:8,INFO:0x1205,FN:11,WAIT:null,REPORT:null};
const {values:options,positionals:[output,...args]}=parseArgs({allowPositionals:true,options:{
  interactive:{type:'boolean'},native:{type:'boolean'},card:{type:'string'},'save-card':{type:'string'},
  settings:{type:'string'},'save-settings':{type:'string'},candidate:{type:'string'},
  'assume-patched-head':{type:'boolean'},'trial-crop-icons':{type:'boolean'},
  'trial-buffered-lut':{type:'boolean'},'trial-sd-bank':{type:'string'},
}});
const {interactive,card,native}=options;
if(native) Object.assign(keys,{HALF:0x100,FULL:0x101});
assert.match(output??'',/\.png$/i,'Usage: node emulator/epl8/boot.mjs screen.png [--interactive] [MENU DOWN OK ...]');
assert.ok(!options['save-card'] || card,'--save-card requires --card');
const saves=[options['save-card'],options['save-settings']].filter(Boolean);
const paths=[output,...saves,card,options.settings].filter(Boolean).map(path=>resolve(path));
assert.equal(new Set(paths).size,paths.length,'Choose separate input and output files');
for(const file of saves) assert.ok(!existsSync(file),`Already exists: ${file}`);
// Descriptors at 0x60a1cb0c and +4 point to contiguous 64 and 128 KiB banks.
const bankStart=0x609eaac0, bankSize=0x30000;
const settings=options.settings && readFileSync(options.settings);
if(settings) assert.equal(settings.length,bankSize,'Expected E126 settings banks');
for(const name of args) assert.ok(Object.hasOwn(keys,name),`Unknown key: ${name}`);

const base = 0x7d971020;
MODELS.E126 = {...MODELS.E101, name:'E-PL8', image_base:base, rom_len:0x11fffc0,
  bin:'OLY_E_126_1100_0000_0000.BIN',
  rom_sha256:'14c68eba790445f4b33692a80eafd10b1265eb6633c1e180b6089c8c225fedbd'};
FACTS.E126 = structuredClone(FACTS.E101);
FACTS.E126.board.vector_page = 0x7d980000;
PORTS.E126 = {};
process.env.OM_EMU_MODEL = 'E126';
const om = new URL('../../third_party/om-emu/emu/', import.meta.url);
const { BOARD } = await import(new URL('src/fw/board.mjs',om));
// +0x51326: four byte locks at 0x8fe00000, +2, +4, +6.
BOARD.isc = {...BOARD.isc,stride:2,groups:4};
// Channels 1..3 are enabled on banks 0..2 respectively (IRQs 58..60).
BOARD.timer.irq_base = 57;
BOARD.intc = {...BOARD.intc,banks:[0x99200000,0x99300000,0x99b00000],irq_ipi:120,kick_cross:false};
const { readBin, writePng } = await import(new URL('host/boot.mjs', om));
const { BootLab } = await import(new URL('src/boot/bootlab.mjs', om));
const { R,S,PC,SP,D0,A0,MDR } = await import(new URL('src/core/cpu.mjs', om));
const { BLOCKS } = await import(new URL('src/boot/e101.mjs', om));
const devices = await import(new URL('src/boot/e101dev.mjs', om));
function loadFirmware(name=options.candidate){
  if(name===undefined){
    const stock=readBin(new URL(`../../firmware/${MODELS.E126.bin}`,import.meta.url),'E126');
    assert.ok(stock.stock);
    return stock;
  }
  assert.match(name,/^e-pl8-[a-z0-9-]+$/);
  const spec=JSON.parse(readFileSync(new URL(`../../builds/${name}.json`,import.meta.url)));
  assert.equal(spec.stock,MODELS.E126.bin);
  const file=new URL(`../../build/${name}/card/DCOLYMP/E1269999.BIN`,import.meta.url);
  const bin=readFileSync(file);
  assert.equal(createHash('sha256').update(bin).digest('hex'),spec.sha256,'candidate pin mismatch');
  const fw=readBin(file,'E126');
  assert.ok(bin.equals(readFileSync(file)),'candidate changed during load');
  // Only the later flash transfers are requested by the guest. The lab
  // cannot prove that the physical loader supplies patches in the prefix.
  const head=createHash('sha256').update(fw.rom.subarray(0,0xefe0)).digest('hex');
  if(head!=='2d12bf93ac905995ecd6d6ee28a4f0ec1a9db138968da615f3b73fde84d1523e'){
    assert.ok(options['assume-patched-head'],'Unverified E126 reset preload: candidate changes MAIN before +0xefe0');
    console.error('Historical replay only: assuming a patched E126 reset preload');
  }
  return {...fw, candidateDigest:spec.sha256};
}
const fw=loadFirmware();
let bankTrial;
if(options['trial-sd-bank']!==undefined){
  assert.ok(native,'SD bank replay requires --native');
  const {bankReplay}=await import('./sd-bank.mjs');
  const wide=options.candidate==='e-pl8-v27-crops-sd-14-4'?'live':
    options.candidate==='e-pl8-v27-crops-sd-14-3'?'single':
    options.candidate==='e-pl8-v27-crops-sd-14-2'?'passes':options.candidate==='e-pl8-v27-crops-sd-14';
  const parent=wide || options.candidate==='e-pl8-v27-crops-sd-bank-4' ? loadFirmware('e-pl8-v27-crops-exif-2').rom : undefined;
  bankTrial=bankReplay(fw.rom,options['trial-sd-bank'],parent,wide);
}
if(options['trial-buffered-lut']){
  trialBufferedLut(fw);
  console.error('Lab only: buffered LUT reads in the decoded SD/EXIF trial');
}
if (options['trial-crop-icons']) {
  const {trialIcons}=await import('./crop-icons.mjs');
  trialIcons(fw);
  console.error('Lab only: experimental crop icons in decoded memory');
}
const e = new BootLab({rom:fw.rom, blocks:fw.blocks, cores:{second:1,vectorPage:0x7d9b0000},
  ram:[{base:0x47000000,size:0x10000,name:'SRAM'},
    {base:0x28a00000,size:0x100000,name:'cache purge'}]});
// Port 4 low boots the USB media path. High selects shooting startup.
e.ports = 0x1c;
if(card){
  const {attachCard,buildFat16}=await import(new URL('src/boot/e101card.mjs',om));
  const img=card==='blank'?buildFat16({entries:[]},{label:'E126EMU'}).img:readFileSync(card);
  assert.equal(img.length,64<<20,'Expected a 64 MiB SD image');
  // E126 keeps the type at +14 and callback at +8, but moves the
  // command, data and status fields four bytes later (MAIN +0x526ca7).
  const sd=Object.create(e);
  sd.pins=new Map();
  const trace=traceCardWrites(e,base,fw.rom.length);
  sd.wr=trace.write;
  sd.r16=a=>e.r16(a-4); // attachCard only reads the type as a halfword.
  e.card=attachCard(sd,img);
  e.card.mainTransfers=trace.transfers;
  e.ports&=~4;
  function exchange(c){
    const status=sd.sdCmd(c+4);
    e.w16(c+92,status);
    return status;
  }
  e.hook(0x7de97cc7,'SD exchange',()=>e.ret(exchange(R[A0+1]>>>0)));
  e.hook(0x7de9719c,'SD submit',()=>{
    const c=R[A0]>>>0,status=exchange(c),callback=e.r32(c+8);
    if(callback) {
      if(bankTrial) bankTrial.submit(callback,c,status);
      else post(callback,c,status);
    }
    e.ret(0);
  });
}
// E126 moved the timer and deferred-call registers to 0x9b80. The
// deferred post at +0x60955 selects IRQ 31 before writing +0xf8.
function route(factory, delta){
  const lab = Object.create(e);
  const intc = e.m.devices.intc;
  lab.m = {...e.m,devices:{...e.m.devices,intc:{
    drive:n=>intc.drive(n+delta), setLine:(n,v)=>intc.setLine(n+delta,v)
  }}};
  lab.hook = ()=>{}; // E101 timer setup PC does not apply.
  const device = factory(lab);
  if(lab.osd) e.draw = lab.osd;
  if(lab.vsc) e.vsc = lab.vsc;
  return device;
}
const gio = route(devices.gio,7);
e.block(0x9b800000,'GIO',{
  read:a=>gio.read(a-0x1700000),
  write:(a,v)=>gio.write(a-0x1700000,v)
});
const mem = await import(new URL('src/core/mem.mjs', om));
bankTrial?.attach(e,mem,post);
e.block(0x98900000,'counter',{write(){},read(a){
  if(a===0x98900074) return 0x3fffffff-(S.insns&0x3fffffff);
}});
// +0x5e38c polls bit 4 until cache maintenance completes.
e.takeOver(0x98100000,'cache',{write(){},read(a){
  if((a&0x3ff)===0) return (e.store.get(a)??0)&~16;
}});
// Set the clock for card sessions so the guest can timestamp new files.
e.takeOver(0x98e00000,'system', devices.systemController(e,{rtc:card?1767225600:null}));
e.block(0x98a00000,'panel registers');
e.block(0x98f00000,'startup registers');
const osd = route(devices.osdEngine,-2);
e.block(0x9c100000,'OSD',{
  read:a=>osd.read(a-0x1700000),
  write(a,v){
    if(a===0x9c100018) e.store.set(0x9aa00018,v);
    return osd.write(a-0x1700000,v);
  }
});
const adc=route(devices.adc,-3);
// +0x5a447 polls a second conversion start bit.
e.block(0x98c00000,'ADC',{read:a=>a===0x98c00020?0:adc.read(a),write:adc.write});
e.block(0x99000000,'SD',devices.sdHost(e));
for (const [address,name] of BLOCKS) if(address!==0x99b00000 && address!==0x9c000000) e.block(address,name);
const display = route(devices.displayController,7);
let paletteBank;
e.block(0x9c000000,'display',{
  read:a=>display.read(a-0x1700000),
  write(a,v){
    // Like E101, use the last bank the guest loaded.
    if(a>=0x9c000800 && a<0x9c000c00) paletteBank=a&0xe00;
    return display.write(a-0x1700000,v);
  }
});
e.wr(base+0xefe0,new Uint8Array(fw.rom.length-0xefe0));
const marks = [];
// Observe what reaches the guest queue, independently of the injected bytes.
const keyEvents=[];
e.hook(base+0x210f3,'UI queue write',()=>{
  if(R[D0]>>>24===2) keyEvents.push(R[D0]);
});
// Like E101 S-TAKEAPI: reply on the guest API_EVENT queue in place
// of starting the missing sensor pipeline. Never edit the request.
let replies=0;
const live={requests:[],completed:[],ticks:0,processed:0,faces:0,images:0};
const pending=new Map();
// TAKE 25 is already too late: both startup rectangles have been computed.
// Seed the native session once, before the first still/movie pair is built.
if(native && settings) {
  let restored=false;
  e.hook(base+0x724a79,'restore saved settings',()=>{
    if(restored) return;
    e.wr(bankStart,settings);
    restored=true;
  });
}
// Menu background: acknowledge the image engine's completion flag.
// The video plane remains empty; the firmware renders the OSD separately.
e.hook(base+0x1850f,'image completion',()=>{
  if(R[MDR]!==base+0x44b3e2 || R[1]>>>0!==0x80000000) return;
  if(native && R[D0]===0x200a) live.images++;
  else if(R[D0]!==204) return;
  e.w32(R[A0],R[1]);
  e.ret(0);
});
e.hook(base+0x2997e0,'sensor start',()=>{
  const slot=R[SP]+24, request=e.r32(slot);
  if(R[D0]!==108 || ![0,0x19].includes(e.r32(request+8))) return;
  // Supply a nominal rate for the recording-time calculation at +0x4de28a.
  if(card) e.w8(0xa0ac6d14,30);
  if(native){
    const command=e.r32(request+8);
    live.requests.push(command);
    pending.set(e.r32(request+4),command);
    return;
  }
  // Keep the menu-only fixture at the first simulated live-view reply.
  if(settings && replies===1 && e.r32(request+8)===0x19) e.wr(bankStart,settings);
  const reply=0x12000+16*(replies++&63);
  e.w32(reply,0);
  e.w32(reply+4,e.r32(request+4));
  e.w32(reply+8,0);
  e.w32(slot,reply);
  e.w32(slot+4,12);
  R[D0]=6;
});
e.hook(0x7d9c7acd,'charged battery',()=>e.ret(0x100));
for(const block of [0x991,0x9b0,0x9b1,0x9b2,0x9b3,0x9b4,0x9b9,0x9ba,0x9bb,0x9bd,0x9be,0x9c5,0x9e0,0x9c2]){
  e.block(block*0x100000,'startup registers');
}
e.hook(base+0x1117,'flash status',()=>e.ret(0));
e.hook(base+0x7176c,'delay',()=>e.ret(0));
// Alex response fixture: return the expected bytes to the receive buffer.
e.hook(base+0x5d59a,'Alex response',()=>{
  const n = R[D0]&255;
  e.wr(R[A0],e.rd(R[A0+1],n));
});
e.block(0x9bf00000,'Alex transfer',{read(a){if(a===0x9bf00044) return 0x30;},write(){}});
// IO expander: complete the startup transaction through the firmware's
// deferred queue (+0x609cf), consumed by IRQ 32.
function post(callback,arg,value=0){
  const ring = 0x6058c8c8;
  const head = (e.r32(ring+384)+1)&31;
  assert.notEqual(head,e.r32(ring+388));
  e.w32(ring+384,head);
  e.w32(ring+head*12,callback);
  e.w32(ring+head*12+4,arg);
  e.w16(ring+head*12+8,value);
  ic.setLine(32,true);
}
e.hook(base+0x67210,'IO expander',()=>{
  const callback = e.r32(R[A0]+20);
  if(callback!==base+0x67d05) return;
  post(callback,R[A0]);
  e.ret(0);
});
e.hook(0x7dab65c1,'body controller',()=>{
  post(e.r32(R[A0]),R[A0]);
  if(native && e.r32(R[A0]+8)===0x7dab9d29) post(0x7dab9d29,R[A0]);
  e.ret(0);
});
e.hook(0x7d9e0897,'serial transmit',()=>{
  const q=R[A0];
  if(e.r8(q+1)!==1) return;
  const cb=e.r32(q+12);
  if(cb && cb!==0xffffffff) post(cb,e.r32(q+16));
  e.ret(0);
});
e.hook(base+0x6dc28,'panel bus',()=>{
  if(R[A0]!==base+0x2c501d) return;
  post(R[A0],0);
  e.ret(0);
});
for(const pc of [0x7d9d7432,0x7d9d7472]){
  e.hook(pc,'I2C',()=>{
    if(native && R[D0]===7 && R[MDR]===base+0x6ab7d){
      post(0x7d9dbc3e,0);
      return e.ret(0);
    }
    if(R[MDR]===base+0x59fcb || R[MDR]===base+0x5a0ca){
      post(base+0x5a0cd,0);
      e.ret(0);
      return;
    }
    if(R[MDR]<base+0x2c5100 || R[MDR]>=base+0x2c5300) return;
    if(pc===0x7d9d7472) e.w8(R[A0+1],0);
    post(base+0x2c5051,0);
    e.ret(0);
  });
}
e.store.set(0x9870001c,16);
let serial = '';
e.wHooks.set(0x98700018,v=>{serial+=String.fromCharCode(v&255);});
e.hook(base+0x2b0a,'mark',()=>{ marks.push(e.cstr(R[A0],8)); });
e.hook(base+0x401,'fill',()=>{
  const [start,end] = [R[D0],R[D0+1]].map(v=>(v&0x3fffffff)|0x40000000);
  const length = end-start;
  assert.ok(length>0 && length<0x1000000,e.regs());
  e.wr(start,new Uint8Array(length));
  e.ret();
});
e.hook(base+0x13f9,'flash init',()=>e.ret(0));
e.hook(base+0x14e4,'flash read',()=>{
  const n = R[D0+1];
  assert.ok(n>0 && n<=0x2000000);
  e.wr(R[A0+1],e.flash.read(R[A0],n));
  e.ret(0);
});
const cores = e.m.cores;
e.hook(base+0x65c1,'secondary fill',e.hooks.get(base+0x401).fn);
const ic = e.m.devices.intc;
const pressed=new Set();
// The guest arbitrates Fn with the movie and zoom buttons. Floating
// contacts report a held movie button and suppress both Fn transitions.
const contacts=new Set([keys.FN,0x120a,0x120b,0x2202]);
if(native) contacts.add(keys.HALF).add(keys.FULL);
e.hook(base+0x14a73d,'active-low button contacts',()=>{
  if(contacts.has(R[D0])) e.ret(pressed.has(R[D0])?0:1);
});
if(native){
  e.block(0x99600000,'face detector');
  e.wHooks.set(0x99600004,v=>{if(v) ic.setLine(107,true);});
  e.wHooks.set(0x99600008,()=>ic.setLine(107,false));
  e.hook(base+0x4ba478,'face interrupt',()=>{live.faces++;});
  e.hook(base+0x71e5b,'mechanism serial transfer',()=>{
    assert.equal(R[A0],0x607248de);
    post(0x7dbf7688,0);
    e.ret(0);
  });
  // With no sensor statistics the guest multiplies -FLT_MAX by 369.
  // Substitute a neutral sample at this call site only.
  e.hook(base+0x1032ba,'empty sensor sample',()=>{
    if(R[MDR]===0x7db54377 && R[D0]>>>0===0xff7fffff) R[D0]=0;
  });
  e.hook(base+0x299899,'guest API reply',()=>{
    const id=e.r32(R[A0]+4);
    if(!pending.has(id)) return;
    live.completed.push(pending.get(id));
    pending.delete(id);
  });
  const events=[];
  function later(fn){
    events.push({at:e.m.devices.clock.t+16683000,fn});
  }
  e.m.devices.clock.add({next:()=>events[0]?.at??Infinity,fire:()=>events.shift().fn()});
  // IRQ 32 supplies a0 and d0. Load the event bit in d1 before jumping
  // to the guest stream callback. Each event needs its own return pad.
  let active;
  function stream(packet){
    assert.ok(!active,'overlapping CAM streams');
    const session={packet,callback:e.r32(packet+56)};
    active=session;
    assert.equal(e.r32(packet+68),0x7db7cd7a);
    for(const bit of [1,2]){
      const pad=0x13800+16*(bit-1),delta=0x7db7cd7a-pad-6;
      e.wr(pad,[0xfc,0xcd,bit,0,0,0,0xdc,delta,delta>>>8,delta>>>16,delta>>>24]);
    }
    function tick(){
      if(active!==session) return;
      live.ticks++;
      post(0x13800,packet);
      post(0x13810,packet);
      later(tick);
    }
    later(tick);
  }
  e.hook(0x7db05608,'CAM submit',()=>{
    const p=R[A0],cmd=e.r16(p),cb=e.r32(p+56);
    if(cmd===5 && active){
      post(active.callback,active.packet);
      active=undefined;
    }
    if(!cb) return;
    if(cmd!==7) post(cb,p);
    else if(e.r32(p+68)) stream(p);
    else later(()=>post(cb,p));
    e.ret(0);
  });
  e.hook(base+0x20bea0,'guest frame end',()=>{live.processed++;});
  // The frame comparison reads the still-image rectangle after the guest
  // has copied Update_Through into its rotating records. These are not LCD pixels.
  e.hook(base+0x4d3f16,'through image',()=>{
    const p=R[A0+1];
    live.through=[e.r8(p+29),e.r16(p+4),e.r16(p+6),e.r16(p+8),e.r16(p+10)];
    live.firstThrough ??= live.through;
  });
}
const {Cores} = await import(new URL('src/core/cores.mjs',om));
// Reuse the engine's context allocator. Both workers share core 0's bus.
const irq0 = ic.setIrq;
cores.ctx[2] = new Cores(e.m,ic,{second:2,vectorPage:0x7da60000}).ctx[2];
ic.setIrq = irq0;
const pages = [mem.LOW_OFF,cores.ctx[1].pages.get(0).rp,cores.ctx[2].pages.get(0).rp];
ic.onMask = (bank,mask)=>{
  const cpu = bank ? ic.b2 : 0;
  for(let i=0;i<7;i++){
    const a = pages[cpu]+0x8940+4*i;
    mem.U8[a] = (mem.U8[a]&~16) | ((mask>>i&1)<<4);
  }
};
function selectWorker(cpu){
  cores.second = cpu;
  ic.enableSecond(cpu,req=>cores._request(cpu,req));
}
const turn = cores.turn.bind(cores);
cores.turn = budget=>{
  for(const cpu of [1,2]){
    selectWorker(cpu);
    turn(budget);
    if(cores.problem()) throw cores.problem();
  }
};
for(const [cpu,release,slot,offset] of [[1,0x988000f0,0x98d00140,0x5c99],[2,0x9880010c,0x98d00144,0x617d]]){
 e.wHooks.set(release,v=>{
  if (!(v&1) || cores.ctx[cpu].started) return;
  const entry = e.store.get(slot);
  assert.equal(entry,base+offset);
  selectWorker(cpu);
  cores.start(entry,0,{stops:[...e.hooks.keys()],halts:[base+0x1616b],
    polls:[[base+0x51084,0x8ff000b4,0x28]]});
  cores.onStop = pc=>e.onCore1Stop(pc);
  cores.interleave = true;
  e.cpu1Started = true;
 });
}
R[PC] = base;
R[SP] = 0x47000ffc;
e.hook(base+0x1616b,'idle',()=>{
  if(e.onCpu1 || S.irqReq) return;
  cores.turn(cores.quantum);
  if(cores.ctx[1].halted && cores.ctx[2].halted) e.idleSkip(50000000);
  else e.m.devices.clock.advance(e.m.devices.clock.t+cores.quantum*e.nsPerInsn,false);
});
e.hook(base+0x4895b,'halt',e.hooks.get(base+0x1616b).fn);
function advance(maxLabMs){
  const stop = e.run({maxInsns:60000000,maxMs:45000,maxLabMs});
  assert.equal(stop.why,'labtime',JSON.stringify({stop,fault:S.fault,denied:e.denied,regs:e.regs()}));
}

// E126 uses byte indices even for the frame and shade planes.
function frame(){
  const w=720,h=480,rgb=new Uint8Array(w*h*3).fill(40);
  for(const [reg,palette,mask] of [[0x44,0x600,31],[0x48,0x680,31],[0x4c,paletteBank,127]]){
    const addr=e.store.get(0x9c000000+reg);
    assert.ok(addr,'missing display plane');
    const data=e.rd(addr,896*h);
    for(let y=0;y<h;y++) for(let x=0;x<w;x++){
      const v=e.store.get(0x9c000000+palette+4*(data[y*896+x]&mask));
      const alpha=(v>>>24&31)/31;
      if(!alpha) continue;
      const l=v&255,cr=(v>>16&255)-128,cb=(v>>8&255)-128;
      const i=(y*w+x)*3;
      const blend=(k,c)=>{rgb[k]=Math.max(0,Math.min(255,rgb[k]*(1-alpha)+alpha*c));};
      blend(i,l+1.402*cr);
      blend(i+1,l-0.344*cb-0.714*cr);
      blend(i+2,l+1.772*cb);
    }
  }
  return {w,h,rgb};
}

// Queue writes fail in interrupt context. Reserve a return slot at the next
// idle stop, run the guest call, then restore SP and jump back to idle.
function atIdle(pad,call,ms){
  const halt=base+0x4895b, idle=e.hooks.get(halt).fn;
  e.wr(pad,[0xf8,0xfe,0xfc,...call,0xf8,0xfe,4,0xfc,0xdc,0x7b,0x99,0x9b,0x7d,0xf0,0xf4]);
  e.hook(halt,'inject',()=>{
    if(e.onCpu1 || S.irqReq) return idle();
    e.hook(halt,'halt',idle);
    R[PC]=pad;
  });
  advance(ms);
  assert.equal(e.hooks.get(halt).fn,idle,'Timed out waiting for idle');
}
// Run E126's getmodeinfo, intercepting only its four print calls.
// The guest reads the settings and formats every row, including the bank fields.
function settingsReport(){
  const pad=0x11840, delta=base+0x291007-(pad+3);
  const print=base+0x1eb9, callers=[0x291028,0x29108d,0x2910d3,0x2910e8];
  let text='';
  e.hook(print,'settings output',()=>{
    if(!callers.includes(R[MDR]-base)) return;
    text+=e.cstr(R[A0],120);
    e.ret(0);
  });
  atIdle(pad,[0xdd,delta,delta>>>8,delta>>>16,delta>>>24,0xf0,64],400);
  e.unhook(print);
  assert.ok(text.endsWith('@E\n'),'Incomplete E126 settings report');
  return text;
}
function press(name){
  if(name==='REPORT') return settingsReport();
  // Let a pending display update finish without sending another contact.
  if(name==='WAIT') return advance(400);
  const sequence=name==='FULL' ? [['HALF',0],['FULL',0],['FULL',1],['HALF',1]] : [[name,0],[name,1]];
  for(const [key,release] of sequence){
    assert.equal(pressed.has(keys[key]),Boolean(release),`Unmatched ${key} contact`);
    if(release) pressed.delete(keys[key]);
    else pressed.add(keys[key]);
    const pad=0x11800+release*32;
    const event=0x02000000|(release<<16)|keys[key];
    const delta=0x7dabc4eb-(pad+11);
    atIdle(pad,[0xfc,0xcc,event,event>>>8,event>>>16,2,0x85,0,
      0xdd,delta,delta>>>8,delta>>>16,delta>>>24,0xf0,24],release?250:80);
  }
}
function snapshot(key,report){
  assert.deepEqual(e.draw.log,[],'Unsupported OSD command: '+e.draw.log.join('; '));
  const image=frame();
  writePng(output,image);
  console.log(JSON.stringify({key,report,keyEvents:keyEvents.splice(0),ms:Math.floor(e.labMs()),commands:e.draw.cmds,
    sdBank:bankTrial?.snapshot(),
    trialCropIcons:options['trial-crop-icons'],
    aspectBanks:[e.r8(bankStart+0x1001b),e.r8(bankStart+0x2075c)],
    looks:key==='START' && e.r8(base+0x3b3fc)===1 ? {
      mask:e.r8(base+0x3b3fd),first:Array.from({length:6},(_,i)=>e.r16(base+0xe5a30+i*512))
    } : undefined,
    live:native?live:undefined,
    sd:e.card && {reads:e.card.reads,writes:e.card.writes,unknown:[...e.card.unknown],
      mainTransfers:e.card.mainTransfers.length ? e.card.mainTransfers : undefined},
    paletteBank,sha256:createHash('sha256').update(image.rgb).digest('hex'),
    diagnostics:[...new Set(serial.split(/[\r\n]+/).filter(line=>/error|damage|timeout|^res |^take |^face /i.test(line)))]}));
  serial='';
}

// Boot in bounded slices. Lab time alone also advances on the USB path.
advance(400);
advance(500);
assert.ok([1,2].every(i=>cores.ctx[i].started) && serial.includes('Pr5') &&
  marks.includes('MIE') && (native?live.completed.length===2:replies===2) && e.vsc.inten && paletteBank && e.draw.cmds>100,
  `Shooting display not ready: ${serial.slice(-300)}`);
snapshot('START');
for(const name of args) snapshot(name,press(name));
if(interactive){
  console.error(`Keys: ${Object.keys(keys).join(' ')} or QUIT. Each line updates ${output}.`);
  const lines=createInterface({input:process.stdin});
  for await(const line of lines){
    const key=line.trim().toUpperCase();
    if(key==='QUIT') break;
    if(!Object.hasOwn(keys,key)){
      console.error(`Unknown key: ${key}`);
      continue;
    }
    snapshot(key,press(key));
  }
}
if(options['save-card']) writeFileSync(options['save-card'],e.card.img,{flag:'wx'});
if(options['save-settings']) writeFileSync(options['save-settings'],e.rd(bankStart,bankSize),{flag:'wx'});
