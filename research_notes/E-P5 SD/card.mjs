// Add files to the fixture's in-memory card before reset. The guest
// mounts it, looks up each path and reads the sectors itself.
import assert from 'node:assert/strict';
import {registerHooks} from 'node:module';
import {fileURLToPath} from 'node:url';

export const ram=0xa01a35c0, pool=0x605238ec;
export const image = (name='sd') => fileURLToPath(
  new URL(`../../build/e-p5-v27-${name}/card/DCOLYMP/E1089999.BIN`,import.meta.url));
export const slots=Array.from({length:12},(_,i)=>i+1);
export const mode=i=>i<=10?99+i:108+i;
export const title=i=>i===12?'Long SD name 12':`SD ${i}`;
export const expected=i=>{
  const r=Buffer.alloc(576);
  for(let j=0;j<256;j++) r.writeUInt16LE(i+j*3,2*j);
  for(let j=0;j<12;j++) r.writeInt16LE(i===3 && j<6 ? -128 : i-j,512+2*j);
  if(i!==3) r.writeUInt32LE(0x01000100,536);
  r.writeUInt16LE(256+i,540);
  r.writeUInt16LE(256-i,542);
  [256+i,-i,0,0,256,0,0,0,256].forEach((v,j)=>r.writeInt16LE(v,544+2*j));
  return r;
};
export function lut(i){
  const r=expected(i), b=Buffer.alloc(i===12?1024:722);
  b.write('LUT1');
  b[6]=39;
  r.copy(b,16,0,536);
  r.copy(b,552,544,562);
  r.copy(b,570,540,544);
  b.write(title(i),706);
  return b;
}
export function card(files=slots.map(lut)){
  globalThis.looks=files.flatMap((data,i)=>data?[{name:`ART${i+1}.LUT`,data}]:[]);
}
card();
registerHooks({load(url,context,next){
  const result=next(url,context);
  if(!url.endsWith('/emulator/e108/boot.mjs')) return result;
  const src=result.source.toString(), point='const card = buildFat16';
  assert.ok(src.includes(point));
  return {...result,source:src.replace(point,`
    if (globalThis.looks.length) entries.push({name:'LOOKS',dir:{entries:globalThis.looks}});
    ${point}`)};
}});
