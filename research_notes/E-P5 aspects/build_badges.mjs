// Recompose E108's own ratio artwork. Only the 5 is absent from the
// stock ratios: give the bottom of the 3 a straight top and left stem.
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync } from 'node:fs';
import { decode_bitmap, encode_bitmap } from '../../third_party/om-emu/emu/refs/osdfmt.mjs';

const digest = data => createHash('sha256').update(data).digest('hex');
const labels = ['5:4', '2:1', '21:9', '65:24'];
const normal = {
  top: 11, height: 17, sources: [0x99cc8, 0x99928, 0x9a034],
  '1':[1,6,7], '2':[2,30,9], '4':[0,10,11], '5':[2,10,10],
  '6':[1,15,10], '9':[1,32,10], ':':[0,24,2],
  gaps: [4, 4, 2, 1], narrow: [8,8,2,8,9],
};
const selected = {
  top: 14, height: 21, sources: [0x8e2764, 0x8e215c, 0x8e2d68],
  '1':[1,8,9], '2':[2,38,12], '4':[0,13,14], '5':[2,13,13],
  '6':[1,19,13], '9':[1,41,13], ':':[0,30,4],
  gaps: [5, 5, 3, 1], narrow: [10,10,3,10,11],
};

function digit(c, y, metrics, images) {
  const [source, x, width] = metrics[c];
  const [w,,,pixels] = images[source];
  const at = (metrics.top + y)*w + x;
  const ink = pixels.slice(at, at + width).map(p => Number(p === 16));
  if (c === '5' && y < Math.floor(metrics.height * 0.43)) {
    const stroke = Math.round(metrics.height / 5.5);
    ink.fill(0);
    ink.fill(1, 0, y < stroke ? width - 1 : stroke);
    if (y === Math.floor(metrics.height * 0.43) - 1) ink.fill(1, 0, width - stroke);
  }
  return ink;
}

function badge(resources, index, metrics) {
  const images = metrics.sources.map(at => decode_bitmap(resources.subarray(at)));
  const [w,h,,frame] = images[0];
  const pixels = frame.slice();
  const chars = [...labels[index]], gap = metrics.gaps[index];
  // 65:24 needs narrower digits, but retains the same cap height.
  const widths = chars.length === 5 ? metrics.narrow : chars.map(c => metrics[c][2]);
  const length = widths.reduce((n,v) => n + v + gap, -gap);
  for (let y = 0; y < metrics.height; y++) {
    const row = (metrics.top+y)*w;
    pixels.fill(frame[row+7], row+6, row+w-6);
    let pos = row + Math.floor((w-length)/2);
    for (const [i,c] of chars.entries()) {
      const mask = digit(c,y,metrics,images);
      for (let x = 0; x < widths[i]; x++) {
        if (mask[Math.floor((x+0.5)*mask.length/widths[i])]) pixels[pos+x] = 16;
      }
      pos += widths[i] + gap;
    }
  }
  return {w,h,pixels};
}

function tile({w,h,pixels}) {
  const mask = new Uint8Array(w*h);
  for (let y = 6; y < 32; y++) {
    for (let x = 4; x < 46; x++) {
      const p = y*w+x;
      mask[p] = pixels[p] === 16 ? 0 : pixels[p] + 18;
    }
  }
  return {w,h,pixels:mask};
}

export function pack(offset, entries, pointers, limit) {
  const chunks = [];
  let address = 0xbe101020 + offset;
  for (const [index, {w,h,pixels}] of entries) {
    const data = encode_bitmap(w,h,3,pixels);
    const record = Buffer.alloc(24 + Math.ceil(data.length/4)*4);
    [14,w,h,8].forEach((n,i) => record.writeUInt16LE(n,i*2));
    record.writeUInt32LE(data.length,12);
    record.writeUInt32LE(address+24,16);
    record.set(data,24);
    pointers.writeUInt32LE(address,index*4);
    address += record.length;
    chunks.push(record);
  }
  const bytes = Buffer.concat(chunks);
  assert.ok(offset + bytes.length <= limit, `badge allocation too small: ${bytes.length}`);
  return {expect_sha256:digest(Buffer.alloc(bytes.length,255)), new:bytes.toString('hex')};
}

export function build(parent, resources) {
  assert.equal(digest(parent), '252ad39bf6ab0d0e64609509a263b5a3a1521b9cb742c8900926c5bba2edce48');
  assert.equal(digest(resources), '3841b463195455554ebf0ec80ee7e15c53394e43a54fdc646457b2b7d5b718d8');
  const spec = JSON.parse(parent);
  const op = offset => spec.ops.find(o => o.block === 0 && Number(o.offset) === offset);
  const pointers = Buffer.alloc(48);
  const plain = [], other = [];
  for (const i of labels.keys()) {
    const icon = badge(resources,i,normal);
    plain.push([2*i,icon]);
    other.push([2*i+1,badge(resources,i,selected)],[8+i,tile(icon)]);
  }
  Object.assign(op(0x2b410), pack(0x2b410,plain,pointers,0x2c7e0), {note:'Normal aspect badges'});
  Object.assign(op(0x2cc20), pack(0x2cc20,other,pointers,0x2efe0), {note:'Highlighted badges and SCP masks'});
  op(0x27fe0).parts[1].hex = pointers.toString('hex');
  Object.assign(op(0x26ff0), {new:Buffer.from('1.T\0','utf16le').toString('hex'), note:'BODY 1.T'});
  spec.name = 'e-p5-v27-aspects-type';
  spec.description = '#156: E-P5 BODY 1.T, nine aspect choices with E108 badge lettering.';
  spec.sha256 = 'ad95ba7c8449eb7dd59d7bb25ff1abe4d322093076543785f36c2b67f795267b';
  return spec;
}

if (import.meta.main) {
  const spec = build(readFileSync('builds/e-p5-v27-aspects-scp.json'),
    readFileSync('build/OLY_E_108_1800_0000_0000/b1.bin'));
  writeFileSync(process.argv[2], JSON.stringify(spec,null,2) + '\n');
}
