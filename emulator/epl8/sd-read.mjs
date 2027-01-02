import assert from 'node:assert/strict';

// The flash view and the reset image share this decoded block. Change the
// open mode only in this lab session, before the guest loads the wrapper.
export function trialBufferedLut(fw) {
  assert.equal(fw.candidateDigest,'f302eb94ba621fb56d5240fd05e51639f666481e4f60a08c0103b8a925c5d12f',
    'Buffered LUT experiment requires the withdrawn stock-Fn SD/EXIF trial');
  const mode=0x3a456;
  assert.deepEqual([...fw.rom.subarray(mode,mode+3)],[0x72,0x64,0]);
  fw.rom[mode+1]=0; // "rd" -> "r": use the filesystem's sector buffer.
}

// attachCard already maps the command address to its CPU alias. Observe
// the model's actual transfers here: CPU store watchpoints miss these.
export function traceCardWrites(lab,base,length) {
  const transfers=[];
  function write(address,bytes) {
    const offset=address-base;
    if (offset<length && offset+bytes.length>0) {
      transfers.push({offset,bytes:bytes.length});
    }
    lab.wr(address,bytes);
  }
  return {write,transfers};
}
