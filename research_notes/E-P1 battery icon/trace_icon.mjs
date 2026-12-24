// #42 evidence: one emulated strict start-up of stock E-P1 1.4 with probes on the battery element handler (0x6F3634D3), the icon bits
// (0x6F37FEA4), the state routine and the two battery glyph jobs. FORCE=255 makes the icon-bits level 255. Heavy: run through heavy.sh.
//   node "research_notes/E-P1 battery icon/trace_icon.mjs"
import {resolve,join} from 'node:path'; import {pathToFileURL} from 'node:url';
const wt=resolve(import.meta.dirname,'../..'), deps=resolve(wt,'build/ep1-lab');
process.env.OM3_EMU=join(deps,'core/emu'); process.env.OM3_REPO=join(deps,'lab');
await import(pathToFileURL(join(wt,'emulator/ep1/startup-fixture.mjs')));
const load=p=>import(pathToFileURL(join(deps,'lab/tools/emulator/dual',p)));
const fw=await load('firmware.mjs'), {applicationProbe}=await load('boot.mjs'), {scenarios}=await load('scenarios.mjs');
const image=fw.readFirmware(join(wt,'firmware/OLY_E_068_1402_0000_0000.BIN'));
const core=await fw.loadCore(); const {cpu,mem,it}=core, {R,S,SP,A0}=cpu; const h=x=>(x>>>0).toString(16);
const stack=()=>{const o=[];for(let a=R[SP],i=0;i<220&&o.length<14;i++,a+=4){const v=mem.ld32(a)>>>0;if(v>=0x6f340000&&v<0x6f3f0000||v>=0x6f520000&&v<0x6f530000){
  if([0xdd,0xcd].includes(mem.ld8(v-7))||mem.ld8(v-5)===0xcd||mem.ld8(v-2)===0xf0)o.push(h(v));}}return o.join(' ')};
const st=()=>`lvl ${mem.ld16(0x601f349e)} cls ${mem.ld16(0x601f34a0)} f378 ${mem.ld8(0x6023f378)} f379 ${mem.ld8(0x6023f379)} f37a ${mem.ld8(0x6023f37a)} mark ${mem.ld8(0x60244873)}`;
const force=process.env.FORCE; let ctl=[];
const P={0x6f37fea9:()=>{const was=R[0];if(force==='255')R[0]=255;return 'BITS level '+was+' -> '+R[0]},0x6f3634d3:()=>`BATT OP d0=${h(R[0])} rec=${h(R[A0])} ${st()} | ${stack()}`,
 0x6f37fe90:()=>`ICONBITS a0=${h(R[A0])} a1=${h(R[A0+1])} ${st()} | ${stack()}`,
 0x6f35fdda:()=>`STATE ${st()} | ${stack()}`,
 0x6f362669:()=>'clear f379', 0x6f37c1ad:()=>`Q1 ${st()}`,0x6f37c3ad:()=>`Q2 ${st()}`,
 0x6f529c93:()=>{const p=mem.ld32(R[A0]+20)>>>0;return [0xafcc66c0,0xafcc6780].includes(p)?`JOB ${h(p)} dst ${h(mem.ld32(R[A0]+4))} | ${stack()}`:null}};
let n=0;
const obs={...it,setProbes(l,fn){return fn?it.setProbes([...l,...Object.keys(P).map(Number)],pc=>{const s=P[pc]?.();if(s&&n++<90)console.log(S.insns,s);fn(pc)}):it.setProbes(l,fn)}};
const r=await applicationProbe({...image,core:{...core,it:obs},...scenarios.start});
console.log('FORCE',force,r.status,r.reason,r.instructions,'control',r.display.control,'secondary',r.display.secondary,'layers',JSON.stringify(r.display.layers),'corner',(r.display.topRight??[]).map(j=>j.kind+':'+j.pointer).join(' '));
