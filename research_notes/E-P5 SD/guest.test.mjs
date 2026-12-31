// Execute the pinned bytes with controlled file-service returns. The
// startup tests separately run the native services and allocator lock.
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import test from 'node:test';
import {image,mode,pool,ram,slots} from './card.mjs';
import '../../build/lab/emulator/e108/boot.mjs';
import {readBin} from '../../third_party/om-emu/emu/host/boot.mjs';
import {R,S,PC,SP,MDR} from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import {resetInterp,run,setBreakpoints,setProbes,RUN_BP} from '../../third_party/om-emu/emu/src/core/interp.mjs';
import {initMemory,addRegion,DRAM_OFF,K_RAM,dbgWrite,ld8,ld16,ld32,st8,st16,st32} from '../../third_party/om-emu/emu/src/core/mem.mjs';

const base=0x7e101020, code=0x7e120000, stack=0x60205000, done=stack+256;
const handle=0x60200000, ctx=handle+1024, shot=0xb0200000, directory=0xbff44784;
const open=0x7e291515, read=0x7e2915ea, close=0x7e291557;
function tagShot(tag){
  st8(shot+18145,tag&255);
  st8(shot+18146,tag>>>8);
}
function setup(){
  const {rom}=readBin(image(),'E108');
  initMemory(32<<20);
  resetInterp();
  let off=DRAM_OFF;
  for(const [addr,size] of [[base,0x1000000],[handle,0x6000],[shot,0x6000],[0x60523000,4096],
    [0x605e8000,0x3000],[0xa087a000,0x2000],[0xa01a3000,0x5000],[0xbff44000,0x4000]]){
    addRegion({base:addr,size,kind:K_RAM,off,name:addr.toString(16)});
    off+=size;
  }
  dbgWrite(base,rom);
  for(const [pc,regs,n] of [[open,0x30,28],[read,0xf0,40],[close,0x20,16],[0x7e23267b,0xc0,12]]){
    dbgWrite(pc,Uint8Array.of(0xdf,regs,n));
  }
}
function enter(offset,frame=0){
  R.fill(0);
  R[PC]=code+offset;
  R[SP]=stack-frame;
  R[MDR]=done;
  st32(stack,done);
  S.insns=0; S.limit=500; S.fault=null;
}
function stop(...targets){
  setBreakpoints(targets.length?targets:[done]);
  assert.equal(run(500),RUN_BP);
  assert.equal(R[SP],stack);
  return R[PC];
}
function reserve(){
  for(let free=0;free<=26;free++){
    for(const mask of [(1<<(26-free))-1,0x03ffffff^((1<<free)-1)]){
      st32(pool,mask);
      enter(0x674); stop();
      const busy=mask|(free>=8?0x0c000000:0x18000000);
      assert.deepEqual([ld32(pool),R[4]>>>0],[busy,free>=8?ram:0]);
      enter(0x674); stop();
      assert.deepEqual([ld32(pool),R[4]],[busy,0]);
    }
  }
  st32(pool,0x4000001);
  enter(0x674); stop();
  assert.deepEqual([ld32(pool),R[4]],[0x1c000001,0]);
  for(const state of [0,1,2,3,4,5,6,7,8,16,32,63]){
    for(const loaded of [0,1]){
      const word=((state<<26)|0x12345)>>>0;
      st32(pool,word); st8(ram+0x1f00,loaded);
      enter(0x6e4); stop();
      assert.equal(ld32(pool)>>>0,state===3?(loaded?0x14012345:0x18012345):word);
      if(state>=2){
        st32(pool,word);
        enter(0x674); stop();
        assert.deepEqual([ld32(pool)>>>0,R[4]],[word,0]);
      }
    }
  }
}
function service(watch=[],probe=()=>{}){
  const io={};
  const reply=pc=>{
    if(pc===open){
      assert.equal(ld16(R[5]),114);
      R[4]=io.missing?0:handle;
      st32(handle+268,io.n);
      st32(handle+308,io.start??0);
      st32(handle+312,io.direct?17:1);
    } else if(pc===read){
      assert.deepEqual([R[4]>>>0,R[5],R[0],R[1]],[ram+8192,handle,1,io.n]);
      io.reads++;
      R[0]=io.returned??io.n;
      st32(handle+308,io.end??io.n);
      st32(handle+268,io.final??io.n);
    } else {
      assert.equal(R[4],handle);
      io.closes++;
      R[0]=io.error??0;
    }
  };
  try {
    for(const [changes,count,want] of [
      [{n:528},1,528],[{n:1024},1,1024],[{missing:true},0,0],[{n:527},0,0],[{n:1025},0,0],
      [{n:0xffffffff},0,0],[{direct:true},0,0],[{start:1},0,0],[{returned:721},1,0],
      [{end:721},1,0],[{final:723},1,0],[{error:-1},1,0],
    ]){
      for(const k of Object.keys(io)) delete io[k];
      Object.assign(io,{n:722,reads:0,closes:0},changes);
      setProbes([...watch,open,read,close],pc=>{
        if(pc===open || pc===read || pc===close) reply(pc);
        else probe(pc);
      });
      enter(0x718);
      R[1]=ram+8192; R[2]=23; R[3]=24; R[6]=25; R[7]=26;
      stop();
      assert.deepEqual([R[0],io.reads,io.closes,R[2],R[3],R[6],R[7]],
        [want,count,io.missing?0:1,23,24,25,26],JSON.stringify(io));
    }
  } finally { setProbes([],null); }
}
function lookup(){
  // A later selection and the recording context deliberately disagree.
  st8(0x605ea1e3,105);
  for(const ptr of [ctx,0x605e8c18,0xa087ac8c]){
    for(const [tag,state] of [[0xb5,5],[0xb6,5],[0,5],[0xb6,3]]){
      if(ptr!==ctx && state!==5) continue;
      st32(pool,state<<26);
      for(const selector of [2,3,4,5,6,7,69,70]){
        for(const id of [99,...slots.map(mode),110,118,121]){
          enter(0x2ad);
          R[4]=ptr;
          st32(ptr,shot);
          st8(ptr+87,selector);
          if(ptr===ctx) tagShot(tag*256+id);
          else st16(ptr+110,tag*256+id);
          stop();
          const slot=slots.find(i=>mode(i)===id);
          const ok=slot && [3,4,5,6,69].includes(selector) && tag && state===5;
          assert.equal(R[4]>>>0,ok?(tag===0xb6?ram:0x7e121000)+576*(slot-1):0);
        }
      }
    }
  }
  for(const [address,flags] of [[0,0],[0xbffff000,0],[shot,0x10000],[shot,0x20000]]){
    enter(0x2ad); R[4]=ctx;
    st32(ctx,address); st32(ctx+20,flags); st8(ctx+87,3); tagShot(0xb564);
    stop(); assert.equal(R[4],0);
  }
  st32(ctx+20,0);
}
function selection(){
  for(const id of [2,99,100,101,109,110,118,119,120,121]){
    for(const [state,enabled] of [[5,1],[5,0],[3,1]]){
      const custom=state===5 && enabled, film=slots.some(i=>mode(i)===id);
      const tag=film?(custom?0xb600:0xb500)+id:0;
      const translated=film && (id!==101 || custom)?2:id;
      st32(pool,state<<26);
      st8(ram+0x1e00+id,enabled);
      st8(0x605ea1e3,id);
      enter(0x24d); st32(stack+8,ctx); stop(0x7e3a2434);
      assert.equal(ld16(ctx+110),tag);
      for(const old of [0xb565,0xb665,0]){
        enter(0x100); R[2]=shot;
        tagShot(old); st8(shot+17471,id); stop(0x7e2713fa);
        assert.deepEqual([ld8(shot+18145)+256*ld8(shot+18146),ld8(shot+17471)],[tag,translated]);
      }
      enter(0x1ac); R[2]=id; R[7]=ctx; stop(0x7e3a890f);
      assert.equal(ld8(ctx),translated);
      enter(0x1ef); R[7]=ctx; st8(ctx+3,id); stop(0x7e3a2482);
      assert.equal(R[0],translated);
      enter(0x374); R[4]=ctx; R[MDR]=0x7e3a1e4c; st16(ctx+10,2);
      const target=stop(0x7e23f6ed,0x7e23f767);
      assert.equal(target,film?0x7e23f767:0x7e23f6ed);
      if(film) assert.equal(R[4]>>>0,(custom?ram:0x7e121000)+576*slots.map(mode).indexOf(id)+540);
    }
  }
  for(const caller of [0x7e3ef813,0x7e3f8b4e,0x7e3fb668,0x7e3a1e4c,0]){
    for(const tag of [0,0xb664]){
      st32(pool,0x14000000);
      tagShot(tag);
      enter(0x374); R[4]=ctx; R[6]=shot; R[MDR]=caller; st16(ctx+10,1);
      const target=stop(0x7e23f6ed,0x7e23f767);
      const selected=tag && caller && caller!==0x7e3a1e4c;
      assert.equal(target,selected?0x7e23f767:0x7e23f6ed);
      if(selected) assert.equal(R[4]>>>0,ram+540);
    }
  }
}
function menu(){
  for(const [dir,id,state,named,offset] of [
    [directory,67,5,1,12],[directory,597,5,1,0],[directory,67,5,0,null],
    [directory,67,3,1,null],[directory,1,5,1,null],[directory+4096,67,5,1,null],
  ]){
    enter(0x786,8);
    st32(pool,state<<26); st16(ram+0x1b0c,named);
    R[4]=dir; R[2]=id*4; R[5]=123;
    st32(dir+id*4,456);
    stop();
    assert.deepEqual([R[4]>>>0,R[5]],[offset===null?456:ram+0x1b00+offset,123]);
  }
}
function curves(){
  st32(pool,0x14000000);
  st32(ctx,shot);
  st8(ctx+87,6);
  for(const curve of [0x7e4488c0,0x7e448ac0,0x7e44b6c0,0x7e44ccc0]){
    for(const tag of [0,0xb564,0xb664]){
      tagShot(tag);
      st32(stack+44,ctx);
      enter(0x442);
      R[4]=curve;
      stop(0x7e232c1c);
      const expected=!tag || curve===0x7e44ccc0 ? curve : tag===0xb664 ? ram : 0x7e121000;
      assert.equal(R[4]>>>0,expected);
    }
  }
}
// Conservative instruction coverage from these isolated calls alone.
// Count each conditional jump in the assembled function, including macros.
function risk(){
  const sections=[0x100,0x1ac,0x1ef,0x226,0x24d,0x2ad,0x374,0x442,0x489,
    0x4cc,0x515,0x556,0x587,0x5c4,0x601,0x640,0x674,0x6e4,0x718,0x784,0x786,0x7ec];
  const asm=execFileSync('build/toolchain/bin/mn10300-elf-objdump',['-D','-b','binary','-m','mn10300',
    '--adjust-vma=0x7e101020','--start-address=0x7e120100','--stop-address=0x7e1207ec',
    '--no-show-raw-insn','build/E1089999/b0.bin'],{encoding:'utf8'});
  const ops=[...asm.matchAll(/^([a-f0-9]+):\s+(\w+)/gm)].map(([,pc,op])=>[parseInt(pc,16),op]);
  const hits=new Set(), watch=ops.map(([pc])=>pc);
  assert.ok(watch.length>300);
  const probe=pc=>hits.add(pc);
  setProbes(watch,probe);
  try {
    for(const check of [reserve,selection,lookup,menu,curves]) check();
    service(watch,probe);
  } finally {setProbes([],null);}
  let max=0;
  for(const [i,lo] of sections.slice(0,-1).entries()){
    if(lo===0x784) continue;
    const block=ops.filter(([pc])=>pc>=code+lo && pc<code+sections[i+1]);
    const cc=1+block.filter(([,op])=>/^b(eq|ne|gt|lt|ge|le|hi|ls|cs|cc)$/.test(op)).length;
    const missed=block.filter(([pc])=>!hits.has(pc)).length/block.length;
    const score=cc+cc*cc*missed**3;
    assert.ok(score<=30,`${lo.toString(16)} CRAP ${score}`);
    max=Math.max(score,max);
  }
  console.log('assembly maximum CRAP',max);
}
test('ownership, controlled I/O errors, menu and job isolation',()=>{
  setup();
  risk();
  let killed=0;
  for(const [check,positions] of [
    [reserve,[0x67f,0x687,0x691,0x6c3,0x6d8,0x6f6,0x70e]],
    [service,[0x73a,0x744,0x74a,0x753,0x762,0x769,0x770,0x77d]],
    [selection,[0x10c,0x112,0x14b,0x15d,0x163,0x184,0x1c6,0x207,0x284,0x296,0x29c,0x3e0,0x3f2,0x3f8]],
    [lookup,[0x2bf,0x2c6,0x2ca,0x2fb,0x301,0x316,0x32a,0x330,0x34b,0x34f,0x353,0x357,0x35f,0x361]],
    [menu,[0x788,0x7a1,0x7cb,0x7f0]],
  ]){
    for(const offset of positions){
      const at=code+offset,byte=ld8(at);
      // Live WB tests bit 1 of the temporary source byte and discards
      // all others. Flipping bit 0 at these two sites is equivalent.
      if(offset===0x3f2 || offset===0x3f8){
        st8(at,byte^1);
        check();
        st8(at,byte^2);
      } else st8(at,byte^1);
      try {assert.throws(check,assert.AssertionError,offset.toString(16));}
      finally {st8(at,byte);}
      killed++;
    }
  }
  console.log('guest mutants killed',killed,'equivalent',2);
});
