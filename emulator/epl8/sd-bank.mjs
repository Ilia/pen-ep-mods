// Share one linker between the updater builder, bounded replay and startup.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {mkdtempSync,readFileSync,rmSync,writeFileSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {fileURLToPath} from 'node:url';

export const base=0x7d971020, builtins=base+0xe5a30, bank=0xa0362fc0, tail=0xa0ab04ac;
export const open=base+0x510c65, read=base+0x510df7, close=base+0x510c6e;
export const sites=[base+0xe0bdc8,base+0xe0d658], start=base+0x2ae82e;

const singleHooks=[
  [0x49ca65,'request_variant','fad2c9498001f050'],
  [0x4aceda,'output_variant','5c0897fa40c949'],
  [0x44e38a,'job_effects','fcca65000101'],
  [0x4a620e,'shot_effects','5808fac00b47'],
  [0x469e77,'partial','fcc87a000101'],
  [0x4742bf,'vintage_matrix','fccb79000101'],
  [0x475d48,'vintage_tone','fcc879000101'],
  [0x475e7d,'partial_two','fcc87a000201']
];
const resumes={
  variant_one:0x49ca73,variant_read:0x49ca6d,output_store:0x4acee1,
  mono:0x44e3fa,cleanup:0x44e45c,effects_resume:0x44e390,shot_colour:0x4a6214,
  partial_return:0x469e98,partial_resume:0x469e7d,matrix_clear:0x4742de,
  vintage_resume:0x4742c5,ordinary_tone:0x475d70,tone_resume:0x475d4e,
  partial_filter:0x475f92,ordinary_filter:0x47603b
};

function link(dir,wide,single){
  const cwd=fileURLToPath(new URL('../../',import.meta.url));
  const tool=(name,...args)=>execFileSync('build/toolchain/bin/mn10300-elf-'+name,args,{cwd,encoding:'utf8'});
  const elf=dir+'/bank';
  const flags=wide?['--defsym','ART14=1']:[];
  if(wide==='passes'||single) flags.push('--defsym','ART_PASSES=1');
  if(single) flags.push('--defsym','ART_SINGLE=1');
  if(wide==='live') flags.push('--defsym','ART_LIVE=1');
  const cc=['-Os','-ffreestanding','-fno-builtin',...(wide?['-DART14']:[])];
  tool('as',...flags,'-o',elf+'.o','emulator/epl8/sd-bank.S');
  tool('as','--defsym',`lut_phase=${tail+3}`,'-o',dir+'/open.o','tools/epl8_sd.S');
  tool('gcc',...cc,'-Dload=stage','-c','tools/epl8_sd.c','-o',dir+'/stage.o');
  const symbols={fw_open:open,fw_read:read,fw_close:close,locked:base+0x22c7,
    release_slot:base+0x266d,resume:start+6,wheel_resume:base+0x475487,
    matrix_resume:base+0x47424d,exif_resume:base+0x3d6fc,builtins,builtin_matrix:builtins+0xe20,
    builtin_labels:base+0x3d400,_curves:bank,_wheels:bank+0xc00,_matrix:bank+0xe20,
    _labels:bank+0x1000,_started:bank+0x1ff0,_accepted:bank+0x1ff1,_progress:bank+0x1ff2,_files:bank+0x2100};
  const extra=[];
  if(single) for(const [name,offset] of Object.entries(resumes)) symbols[name]=base+offset;
  if(wide){
    tool('as',...flags,'-o',dir+'/photo.o','tools/epl8_exif.S');
    tool('gcc',...cc,'-c','tools/epl8_exif.c','-o',dir+'/name.o');
    extra.push(dir+'/photo.o',dir+'/name.o');
    Object.assign(symbols,{curve_lookup:base+0x476f71,wheel_lookup:base+0x4751df,photo_resume:base+0x4c492a,
      stock_white:base+0x47713f,
      _ownership:tail,_builtin_labels:symbols.builtin_labels,_wheels:bank+0x1c00,
      _matrix:bank+0x1e20,_accepted:bank+0x1ff4,_labels:bank+0x2000,_files:bank+0x2400});
  }
  writeFileSync(elf+'.ld',`SECTIONS {
    .text ${base+0x3a400} : { *(.text*) *(.rodata*) . = ALIGN(4); }
    path_rom = .;
    . += 20;
    .passes : { *(.passes) }
    .data ${bank+(wide?0x2300:0x2000)} : AT(path_rom) { path_ram = .; *(.data*) . = ALIGN(4); }
    ASSERT(SIZEOF(.data) == 20, "unexpected path size")
  }`);
  tool('ld','-T',elf+'.ld','-e','entry',...Object.entries(symbols).map(([k,v])=>`--defsym=${k}=${v}`),
    elf+'.o',dir+'/open.o',dir+'/stage.o',...extra,'-o',elf);
  tool('objcopy','-O','binary',elf,elf+'.bin');
  const code=readFileSync(elf+'.bin');
  const sym=Object.fromEntries(tool('nm',elf).trim().split('\n').map(line=>{
    const [address,,name]=line.split(/\s+/);
    return [name,parseInt(address,16)];
  }));
  const pos=sym.mode-sym.claim;
  assert.equal(code.subarray(pos,pos+3).toString(),'rd\0');
  code[pos+1]=0;
  const path=sym.path_rom-sym.claim;
  assert.equal(code.subarray(path,path+20).toString(),(wide?'C:\\LOOKS\\ART10.LUT':'C:\\LOOKS\\ART1.LUT').padEnd(20,'\0'));
  return {code,sym};
}

export function installBank(main,wide=false){
  assert.equal(createHash('sha256').update(main).digest('hex'),
    '40b1e137add6820469f0d77cf103cf80579c4e5d34a49d115ea680e1f97cc222');
  const dir=mkdtempSync(tmpdir()+'/e126-bank-');
  try {
    const single=wide==='single'||wide==='live';
    const {code,sym}=link(dir,wide,single);
    assert.ok(code.length<=0x3000);
    const rom=Buffer.from(main.buffer,main.byteOffset,main.length);
    assert.deepEqual(rom.subarray(sym.claim-base,sym.claim-base+code.length),Buffer.alloc(code.length,255));
    rom.set(code,sym.claim-base);
    if(single) for(const [site,name,original] of singleHooks){
      assert.equal(rom.subarray(site,site+original.length/2).toString('hex'),original);
      rom[site]=0xdc;
      rom.writeInt32LE(sym[name]-base-site,site+1);
    }
    for(const site of sites){
      assert.equal(rom.readInt32LE(site-base+1)+site,open);
      rom.writeInt32LE(sym.entry-site,site-base+1);
    }
    function redirect(site,target,original){
      assert.equal(rom.readUInt32LE(site-base+2),original);
      rom[site-base]=0xdc;
      rom.writeInt32LE(target-site,site-base+1);
    }
    redirect(start,sym.through,0x7dcd108b);
    for(const i of [0,1,2,3,5]){
      const stub=builtins+0xd00+32*i;
      redirect(stub,sym[`curve${i}0`],builtins+512*i);
      redirect(stub+10,sym[`wheel${i}`],builtins+0xc00+24*i);
    }
    redirect(base+0x47706a,sym.curve40,builtins+2048);
    redirect(base+0x4772e1,sym.curve41,builtins+2048);
    redirect(builtins+0xe0e,sym.matrix,builtins+0xe20);
    if(wide){
      assert.equal(rom.readInt32LE(0x4c4923)+0x4c4922,0x3d600);
      rom.writeInt32LE(sym.photo-base-0x4c4922,0x4c4923);
      redirect(base+0x476f6b,sym.extra_curves,(-16842851)>>>0);
      assert.equal(rom.subarray(0x4751d8,0x4751df).toString('hex'),'84f8e07ff8c003');
      rom[0x4751d8]=0xdc;
      rom.writeInt32LE(sym.extra_wheels-base-0x4751d8,0x4751d9);
    }else redirect(base+0x3d6f6,sym.exif_labels,base+0x3d400);
    const lookup=0x8ee46d;
    assert.equal(rom.subarray(lookup,lookup+5).toString('hex'),'f388df8008');
    rom[lookup]=0xdc;
    rom.writeInt32LE(sym.menu_label-base-lookup,lookup+1);
    return sym;
  } finally {
    rmSync(dir,{recursive:true,force:true});
  }
}

// Delay completion interrupts only. The card model has already copied the
// data. Keep observing the guest through completion and stream restart.
export function bankReplay(main,delay,parent,wide=false){
  assert.match(delay,/^(0|1|5|50|150)$/,'Expected SD delay of 0, 1, 5, 50 or 150 ms');
  const sym=installBank(parent??main,wide);
  // For a packed trial derive the probes separately, leaving guest code intact.
  if(parent) assert.ok(Buffer.from(main).equals(parent),'packed SD bank differs from linked MAIN');
  const queue=[],events=[],watchdog=[];
  let reading=false,reads=0;
  const trial={attach};
  return trial;

  function attach(e,mem,post){
    const clock=e.m.devices.clock;
    clock.add({next:()=>queue[0]?.at??Infinity,fire:()=>post(...queue.shift().args)});
    trial.submit=(callback,c,status)=>{
      if(reading && e.r16(c+14)===3 && [17,18].includes(e.r32(c+40)&63)){
        reads++;
        if(Number(delay)){
          queue.push({at:clock.t+Number(delay)*1e6,args:[callback,c,status]});
          return;
        }
      }
      post(callback,c,status);
    };
    const now=()=>Math.round(e.labMs()*100)/100;
    e.hook(base+0x725f9,'watchdog service',()=>watchdog.push(now()));
    for(const address of [0x5ccc1,0x66fc1,0x50f1f,0x278c,0x1401d4]){
      e.hook(base+address,'startup fault',()=>assert.fail(`E126 fault path +${address.toString(16)}`));
    }
    for(const name of ['claim','complete','done','seal','sealed']){
      e.hook(sym[name],name,()=>{
        if(name==='claim') reading=true;
        if(name==='done') reading=false;
        events.push({name,ms:now(),word:e.r32(tail),reads});
      });
    }
    const stores=[base,base+0x40000000].map(lo=>({id:'MAIN',lo,hi:lo+main.length,kind:2}));
    for(const lo of [bank+0x4000,bank+0x4000-0x40000000]){
      stores.push({id:'slot 42 guard',lo,hi:lo+64,kind:2});
    }
    mem.setWatchpoints(stores,{
      log:r=>assert.fail(`${r.id} store at ${r.addr.toString(16)} from ${r.pc.toString(16)}`)
    });
    trial.snapshot=()=>{
      const phase=e.r8(tail+3);
      const word=e.r32(tail);
      const active=(word&0xfffffc00)===0x03000400;
      const source=active?bank:builtins;
      return {events,watchdog,reads,reading,phase,word,
        mask:active?(wide?e.r16(sym._accepted):e.r8(sym._accepted)):0,
        first:Array.from({length:wide&&active?14:6},(_,i)=>e.r16(source+i*512))};
    };
  }
}
