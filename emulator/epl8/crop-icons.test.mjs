import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {existsSync, readFileSync} from 'node:fs';
import test from 'node:test';
import {readBin} from '../../third_party/om-emu/emu/host/boot.mjs';
import {MODELS} from '../../third_party/om-emu/emu/src/fw/models.mjs';
import {decode_bitmap} from '../../third_party/om-emu/emu/refs/osdfmt.mjs';
import {R,S,PC,D0,A0} from '../../third_party/om-emu/emu/src/core/cpu.mjs';
import {run,setBreakpoints,RUN_BP} from '../../third_party/om-emu/emu/src/core/interp.mjs';
import {initMemory,addRegion,DRAM_OFF,K_RAM,dbgWrite} from '../../third_party/om-emu/emu/src/core/mem.mjs';
import {trialIcons} from './crop-icons.mjs';

const file = new URL('../../build/e-pl8-v27-crops/card/DCOLYMP/E1269999.BIN', import.meta.url);
const hash = bytes => createHash('sha256').update(bytes).digest('hex');

test('Icon experiment refuses stock and other candidates',()=>{
  assert.throws(()=>trialIcons({}),/original combined crops/);
});

test('Normal and selected icons resolve from the guest tables; stock icons survive', {skip:!existsSync(file)},()=>{
  MODELS.E126={rom_len:0x11fffc0};
  const fw = readBin(file,'E126');
  fw.candidateDigest = hash(readFileSync(file));
  const resources = Buffer.from(fw.blocks[1].data);
  const original = resources.subarray(0x453514,0x45711c);
  trialIcons(fw);
  assert.throws(()=>trialIcons(fw),/occupied/);
  const main = Buffer.from(fw.rom);
  const offset = address => (address&0x3fffffff)-0x3d971020;
  const table = offset(Buffer.from(fw.blocks[1].data).readUInt32LE(0x7f0));
  assert.deepEqual(main.subarray(table,table+original.length),original);
  const shooting = offset(main.readUInt32LE(0xc1a148));
  const displayCodes = offset(main.readUInt32LE(0x9c8195));
  assert.equal(main[0xc1a145],9);
  assert.equal(main[0x9c819c],9);
  const expected = [
    ['42e4da7614cc6a22','f55979f855be1c58','cb51a6e47f331fc8','22065fd41d296e97'],
    ['dec16e447ab8d4d2','75954ad509ade8a9','0c15f693b5510d91','4f039e2cfb03a059'],
  ];
  for (const [state,ptr] of [0xcc4834,0xcc4838].entries()) {
    const entries = offset(main.readUInt32LE(ptr));
    for (const [i,slot] of [5,6,8,7].entries()) {
      const record = entries+12*(i+5);
      assert.equal(main.readUInt32LE(record),slot);
      assert.equal(main.readUInt16LE(record+4),3);
      const id = main.readUInt16LE(record+6);
      if (!state) {
        assert.equal(main.readUInt32LE(displayCodes+40+8*i),slot);
        assert.equal(main.readUInt32LE(displayCodes+44+8*i),7+i);
        assert.equal(main.readUInt16LE(shooting+16*(5+i)+12),id,
          `Shooting and Live Control disagree for aspect ${slot}`);
      }
      const desc = offset(main.readUInt32LE(table+4*id));
      const address = offset(main.readUInt32LE(desc+16));
      const [w,h,,pixels,size] = decode_bitmap(main.subarray(address));
      assert.deepEqual([w,h],state ? [64,48] : [50,38]);
      assert.deepEqual([...Array(4)].map((_,k)=>main.readUInt16LE(desc+2*k)),[14,w,h,8]);
      assert.equal(main.readUInt32LE(desc+12),size);
      assert.equal(hash(pixels).slice(0,16),expected[state][i]);
    }
  }

  // Run the MN10300 shooting-display switch through its two exits. Include
  // hidden, unsupported and out-of-range codes as well as the nine ratios.
  const base = 0x7d971020;
  initMemory(32<<20);
  addRegion({base:base+0x961000-0x20,size:4096,kind:K_RAM,off:DRAM_OFF,name:'switch'});
  dbgWrite(base+0x961a78,main.subarray(0x961a78,0x961ab7));
  setBreakpoints([base+0x961aa1,base+0x961aad]);
  for (const [code,index] of [[0,null],[1,0],[2,0],[3,4],[4,1],[5,3],[6,2],[7,5],[8,6],[9,7],[10,8],[11,0],[255,0]]) {
    R.fill(0); R[PC]=base+0x961a78; R[D0]=code; R[A0]=123;
    S.insns=0; S.limit=100; S.fault=null;
    assert.equal(run(S.limit),RUN_BP,JSON.stringify(S.fault));
    assert.equal(R[PC],base+(index===null ? 0x961aad : 0x961aa1));
    assert.equal(R[D0+2],index??0);
    assert.equal(R[A0],123);
  }
});
