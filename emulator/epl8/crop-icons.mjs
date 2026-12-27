// E126 Live Control experiment. Modify only the lab's decoded image, before
// the guest requests its flash transfers. Never paint the LCD from the host.
import assert from 'node:assert/strict';
import { decode_bitmap, encode_bitmap } from '../../third_party/om-emu/emu/refs/osdfmt.mjs';

// Source bitmap, first column and width. The ordinary and highlighted
// images have different metrics. Reuse the camera's digits where possible.
const normal = {
  top:11, height:17, sources:[0x99654,0x992b4,0x999c0],
  '1':[1,6,7], '2':[2,30,9], '4':[0,10,11], '5':[2,10,10],
  '9':[1,32,10], ':':[0,23,4], X:[0,0,11], P:[0,0,10], N:[0,0,11],
};
const active = {
  top:14, height:21, sources:[0xb1e7d0,0xb1e1c8,0xb1edd4],
  '1':[1,8,9], '2':[2,38,12], '4':[0,13,14], '5':[2,13,13],
  '9':[1,41,13], ':':[0,30,4], X:[0,0,14], P:[0,0,13], N:[0,0,14],
};

function ink(c,x,y,width,height,original,background) {
  const stroke = Math.round(height/5.5);
  const diagonal = (width-stroke)*y/(height-1);
  const right = width-1-x;
  const slant = Math.abs(x-diagonal-(stroke-1)/2)<stroke/2;
  switch (c) {
    case 'X': return slant || Math.abs(right-diagonal-(stroke-1)/2)<stroke/2 ? 16 : background;
    case 'N': return x<stroke || right<stroke || slant ? 16 : background;
    case 'P': {
      const r = Math.hypot(x-width/2,y-height/4);
      return x<stroke || (x>=width/2 ? Math.abs(r-height/4+1)<stroke/2 :
        y<stroke || Math.abs(y-height/2+1)<stroke/2) ? 16 : background;
    }
    case '5':
      if (y<height*.45) return x<stroke || (right && (y<stroke || y>=height*.36)) ? 16 : background;
      break;
  }
  return original;
}

// Keep the stock 4:3 border, shadow and per-row background in both states.
function badge(resources, label, metrics) {
  const {top,height,sources} = metrics;
  const images = sources.map(off=>decode_bitmap(resources.subarray(off)));
  const [w,h,fmt,frame] = images[0];
  const pixels = frame.slice();
  const gap = label==='XPN' || label==='21:9' ? 2 : 4;
  const length = [...label].reduce((n,c)=>n+metrics[c][2]+gap,-gap);
  for (let y=0; y<height; y++) {
    const row = (top+y)*w, background = frame[row+6];
    pixels.fill(background,row+6,row+w-6);
    let pos = row + Math.floor((w-length)/2);
    for (const c of label) {
      const [source,start,width] = metrics[c];
      for (let x=0; x<width; x++) {
        pixels[pos++] = ink(c,x,y,width,height,images[source][3][row+start+x],background);
      }
      pos += gap;
    }
  }
  return {w, h, data:encode_bitmap(w,h,fmt,pixels)};
}

// Closing Live Control switches to a different display element. Its first
// lookup returns a display code (zero hides the icon), not an aspect ID.
function shootingIcons(main) {
  const base = 0x7d971020;
  const slots = [5,6,8,7];
  for (const [pointer,source,dest,values] of [
    [0x9c8195,0xcc92d8,0xee100,[7,8,9,10]],
    [0x9c81a0,0xcc9300,0xee148,[1,4,4,4]],
  ]) {
    main.writeUInt32LE(base+dest,pointer);
    main.copyWithin(dest,source,source+40);
    slots.forEach((slot,i)=>{
      main.writeUInt32LE(slot,dest+40+8*i);
      main.writeUInt32LE(values[i],dest+44+8*i);
    });
  }
  main[0x9c819c]=9;
  // Replace the five-way compare chain with a bounded byte lookup.
  // cmp 10,d0; bhi done; mov table,a2; add d0,a2; movbu (a2),d2; bra done.
  main.set([0xa0,10,0xc5,0x22,0xfc,0xde,0,0,0,0,0xf1,0x62,0xf0,0x4a,0xca,0x16],0x961a7d);
  main.writeUInt32LE(base+0x961a91,0x961a83);
  main.set([0,0,0,4,1,3,2,5,6,7,8],0x961a91);
  const icons = 0xee190;
  main[0xc1a145]=9;
  main.writeUInt32LE(base+icons,0xc1a148);
  main.copyWithin(icons,0xc17c6c,0xc17cbc);
  for (let i=0; i<4; i++) {
    const record = icons+80+i*16;
    main.copyWithin(record,0xc17c6c,0xc17c7c);
    main.writeUInt32LE(0xf02+i,record+12);
  }
  main.writeUInt32LE(base+icons+144,0xc1a14c);
  main.fill(0,icons+144,icons+144+18);
}

export function trialIcons(fw) {
  assert.equal(fw.candidateDigest,'92f00c3caff19313db431164a5386dc791ea72f3c04ae27148b4330692373af3',
    'Icon experiment requires the original combined crops trial');
  const resources = Buffer.from(fw.blocks[1].data.buffer, fw.blocks[1].data.byteOffset, fw.blocks[1].data.length);
  const main = Buffer.from(fw.rom.buffer, fw.rom.byteOffset, fw.rom.length);
  // Extend the complete pointer table rather than repurposing stock icons.
  const table = 0xe8000, end = 0xeefe0, base = 0xbd971020;
  assert.ok(main.subarray(table,end).every(b=>b===255), 'Icon scratch space occupied');
  resources.copy(main,table,0x453514,0x45711c);
  resources.writeUInt32LE(base+table,0x7f0);
  let id = 0xf02, cursor = table + 4*(id+8);
  for (const [state,records] of [0xd20070,0xd20728].entries()) {
    for (const [i,label] of ['5:4','2:1','21:9','XPN'].entries()) {
      const {w,h,data} = badge(resources,label,state ? active : normal);
      const desc = (cursor+data.length+3)&~3;
      assert.ok(desc+24<=0xee100, 'Icon data exceeds scratch space');
      main.set(data,cursor);
      main.writeUInt32LE(base+desc,table+4*id);
      [14+w*65536,h+8*65536,0,data.length,base+cursor,0].forEach((v,j)=>main.writeUInt32LE(v,desc+4*j));
      main.writeUInt32LE(3+65536*id,records+12*(5+i)+4);
      cursor = desc+24;
      id++;
    }
  }
  shootingIcons(main);
}
