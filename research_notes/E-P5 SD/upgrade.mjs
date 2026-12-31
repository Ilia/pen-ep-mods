// Use the exact frozen four-block installer assertions for the 1.X
// starting point as well as its stock controls. No lab file edits.
import assert from 'node:assert/strict';
import {registerHooks} from 'node:module';

registerHooks({load(url,ctx,next){
  const result=next(url,ctx);
  if(!url.endsWith('/emulator/e108/boot.test.mjs')) return result;
  const source=result.source.toString();
  assert.ok(source.includes('function updateFromCard(file, target, damaged)'));
  return {...result,source:source+`
    test('BODY 1.X to 1.Y',()=>updateFromCard(
      'build/e-p5-v27-bank-pasm/card/DCOLYMP/E1089999.BIN',
      'build/e-p5-v27-sd/card/DCOLYMP/E1089999.BIN',false));`};
}});
