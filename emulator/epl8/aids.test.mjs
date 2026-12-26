// Cross-compile the lab kernel and run its actual MN10300 instructions.
import test from 'node:test';
import assert from 'node:assert/strict';
import {execFileSync} from 'node:child_process';
import {mkdtempSync,readFileSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {R,S,PC,SP,MDR,D0} from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import {run,setBreakpoints,RUN_BP} from '../../third_party/om-emu/emu/src/core/interp.mjs';
import {initMemory,addRegion,DRAM_OFF,K_RAM,dbgWrite,dbgRead,st32} from '../../third_party/om-emu/emu/src/core/mem.mjs';

test('E126 lab: compare every mark and relative level on synthetic luma',t=>{
  const dir=mkdtempSync(tmpdir()+'/e126-aids-');
  t.after(()=>rmSync(dir,{recursive:true,force:true}));
  const prefix='build/toolchain/bin/mn10300-elf-', elf=dir+'/lab';
  const base=0x60200000, input=base+0x10000, stack=base+0x5f000, done=stack+256;
  execFileSync(prefix+'gcc',['-Os','-ffreestanding','-nostdlib','-Wl,-Ttext=0x60200000,-e,_analyse',
    'tools/epl8_aids.c','-lgcc','-o',elf]);
  execFileSync(prefix+'objcopy',['-O','binary',elf,elf+'.bin']);
  const entry=parseInt(execFileSync(prefix+'nm',[elf],{encoding:'utf8'}).match(/(\w+) T _analyse/)[1],16);
  initMemory(32<<20);
  addRegion({base,size:0x60000,kind:K_RAM,off:DRAM_OFF,name:'lab'});
  dbgWrite(base,readFileSync(elf+'.bin'));
  setBreakpoints([done]);
  const start=12+320*240, data=Buffer.alloc(start+19200+16,0xcc);
  let best=0;
  function check(colour,sensitivity,zebra,mf,pattern) {
    data.writeUInt32LE(best);
    data.set([colour,sensitivity,zebra,mf],8);
    let sum=0;
    const expected=Buffer.alloc(19200);
    for(let i=0;i<19200;i++){
      const x=i%160,y=Math.floor(i/160),pos=12+y*640+2*x;
      const [a,b,c]=pattern(i);
      data[pos]=a; data[pos+1]=b; data[pos+320]=c;
      const edge=Math.abs(a-b)+Math.abs(a-c);
      if(x>=48 && x<=111 && y>=36 && y<=83) sum+=edge;
      if(mf===1 && colour<=4 && edge>=[40,64,24][sensitivity]) expected[i]=colour;
      if(a>=[256,250,235,220][zebra] && (x+y)%4>=2) expected[i]=5;
    }
    dbgWrite(input,data);
    R.fill(0); R[PC]=entry; R[SP]=stack; R[MDR]=done; R[D0]=input;
    st32(stack,done); S.insns=0; S.fault=null; S.limit=8e6;
    assert.equal(run(S.limit),RUN_BP,JSON.stringify(S.fault));
    assert.equal(R[SP],stack);
    const raw=Math.floor(sum/1024);
    best=mf===1 ? Math.max(24,raw,best-Math.floor(best/32)) : 0;
    data.writeUInt32LE(best);
    data.writeUInt32LE(best ? Math.floor(raw*96/best) : 0,4);
    data.set(expected,start);
    assert.equal(Buffer.compare(data,Buffer.from(dbgRead(input,data.length))),0,
      `colour=${colour} sensitivity=${sensitivity} zebra=${zebra} mf=${mf}`);
  }
  const ramp=i=>[i%256,0,i%256];
  for(let i=0;i<6;i++) check(i,i%3,0,1,ramp);
  for(let i=1;i<=4;i++) check(2,0,i,1,ramp);
  check(1,3,0,1,ramp);
  check(1,0,2,0,ramp);
  check(0,0,0,1,()=>[0,1,0]);
  check(0,0,0,1,()=>[255,0,0]);
  check(0,0,0,1,i=>[0,0,i%211]);
  check(3,0,3,1,i=>[i%251,i%73,i%113]);
  check(4,0,1,2,ramp);
  // Exactly 23: two thirds of the centre cells score 8, the rest 7.
  check(0,0,0,1,i=>[0,Math.floor(i/160)%3 ? 8 : 7,0]);
});
