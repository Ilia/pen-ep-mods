// Sparse SDXC fixture. Back only the first 64 MiB, including every
// allocated cluster. Out-of-range transfers fail instead of wrapping.
import assert from 'node:assert/strict';
import {registerHooks} from 'node:module';
import {bootChecksum,checksum32,ExfatVolume,nameHash,setChecksum} from '../../third_party/om-emu/emu/refs/exfat.mjs';

const start=65536, total=249737216, length=total-start, heap=16384, size=131072;
const clusters=Math.floor((length-heap)/256);
function entry(name,first,n,dir=false){
  const b=Buffer.alloc(96);
  b[0]=0x85; b[1]=2; b[4]=dir?16:32;
  b[32]=0xc0; b[33]=3; b[35]=name.length;
  b.writeUInt16LE(nameHash(name),36);
  b.writeUInt32LE(n,40); b.writeUInt32LE(first,52); b.writeUInt32LE(n,56);
  b[64]=0xc1; b.write(name,66,'utf16le');
  b.writeUInt16LE(setChecksum(b),2);
  return b;
}
function volume(files){
  const img=Buffer.alloc(64<<20), b=img.subarray(start*512);
  img[450]=7; img.writeUInt32LE(start,454); img.writeUInt32LE(length,458);
  img.writeUInt16LE(0xaa55,510);
  b.set([0xeb,0x76,0x90]); b.write('EXFAT   ',3);
  for(const [k,v] of [[64,start],[72,length],[80,8192],[84,8192],[88,heap],[92,clusters],[96,4],[100,125]]) b.writeUInt32LE(v,k);
  b[105]=1; b.set([9,8,1,128,0],108);
  for(let i=0;i<=8;i++) b.writeUInt16LE(0xaa55,510+i*512);
  const sum=bootChecksum(b.subarray(0,11*512));
  for(let i=11*512;i<12*512;i+=4) b.writeUInt32LE(sum,i);
  b.copy(b,12*512,0,12*512);
  const cluster=c=>b.subarray(heap*512+(c-2)*size,heap*512+(c-1)*size);
  const bitmap=cluster(2), up=cluster(3), root=cluster(4);
  for(let i=0;i<=6+files.length;i++){
    b.writeUInt32LE(i===0?0xfffffff8:0xffffffff,8192*512+4*i);
    if(i>=2) bitmap[(i-2)>>3]|=1<<((i-2)&7);
  }
  for(let i=0;i<128;i++) up.writeUInt16LE(i>=97&&i<=122?i-32:i,2*i);
  up.writeUInt16LE(65535,256); up.writeUInt16LE(65536-128,258);
  root[0]=0x81; root[20]=2; root.writeUInt32LE(Math.ceil(clusters/8),24);
  root[32]=0x82; root[52]=3; root.writeUInt32LE(260,56);
  root.writeUInt32LE(checksum32(up.subarray(0,260)),36);
  root.set(entry('DCIM',5,size,true),64);
  root.set(entry('LOOKS',6,size,true),160);
  for(const [i,{name,data}] of files.entries()){
    cluster(6).set(entry(name,i+7,data.length),96*i);
    cluster(i+7).set(data);
  }
  const v=new ExfatVolume((l,n)=>img.subarray(l*512,(l+n)*512),start);
  for(const {name,data} of files) assert.deepEqual(Buffer.from(v.data(v.find('LOOKS/'+name))),data);
  return img;
}

globalThis.sdxc=volume;
registerHooks({load(url,ctx,next){
  const result=next(url,ctx);
  if(!url.endsWith('/boot/e101card.mjs')) return result;
  const source=result.source.toString()
    .replace('const sectors = img.length / SEC',`img=globalThis.sdxc(globalThis.looks); const sectors = ${total}`)
    .replace('setBits(csd, 73, 62, sectors / 512 - 1); setBits(csd, 49, 47, 7);',
      'setBits(csd, 127, 126, 1); setBits(csd, 69, 48, sectors / 1024 - 1);')
    .replace('0x02, 0x25, 0x00','0x02, 0x25, 0x80')
    .replace('0x80FF8000','0xC0FF8000')
    .replaceAll('off = arg;', 'off = arg * 512;');
  return {...result,source};
}});
