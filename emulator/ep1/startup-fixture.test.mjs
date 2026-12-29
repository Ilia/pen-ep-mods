import assert from 'node:assert/strict';
import test from 'node:test';
import {execFileSync} from 'node:child_process';
import {resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import {patchStartScenario,patchBootMarks,routeStartup} from './startup-fixture.mjs';
import {withStartupDivPolicy,checkStrictStart,checkRowStart} from './startup-run.mjs';

test('only start opts into deterministic overflow; other scenarios stay unchanged',()=>{
 const src=`const camera = {...detached,divResult:0,limit:38_000_000};\nstart:    {...detached},\nconfirm:  {...fn174},`;
 const out=patchStartScenario(src);
 assert.ok(out.includes('start:    {...detached,divResult:0,limit:38_000_000},'));
 assert.ok(out.includes('const camera = {...detached,divResult:0,limit:38_000_000};'));
 assert.ok(out.includes('confirm:  {...fn174},'));
 assert.throws(()=>patchStartScenario(src.replace('start:    {...detached},','start:    {...other},')),/start scenario/);
 assert.throws(()=>patchStartScenario(src.replace('divResult:0','divResult:1')),/DIV experiment/);
 const result={source:src,format:'module'};
 assert.ok(routeStartup('wanted','wanted',result).source.includes('start:    {...detached,divResult:0,limit:38_000_000},'));
 assert.equal(routeStartup('wanted','other',result),result);
 assert.throws(()=>routeStartup('wanted','wanted',{source:'drift'}));
});

test('#42: the boot probe records every store of the battery mark, and refuses an unexpected boot.mjs',()=>{
 const probes='  const probes = [...points.keys()];';
 const call='    checkpoint(pc);\n    locale?.(pc);\n';
 const glyph='      out.glyphs++;\n', copy='        const dst = surfaces.get(target);\n';
 const end='    return {...report, status, reason, instructions: S.insns};\n';
 const src=`function f() {\n${end}${probes}\n  it.setProbes(probes, pc => {\n${call}  });\n  function g(pc) {\n        checkpoint(pc);\n  }\n${glyph}${copy}}`;
 const out=patchBootMarks(src);
 assert.ok(out.includes('const probes = [...points.keys(), 1866314667, 1866329441, 1866329804, 1865636894];'));
 assert.ok(out.includes('report.batteryMarks = [];'));
 assert.equal(out.split('report.batteryMarks.push').length,2,'one recorder, in the probe callback only');
 assert.ok(out.includes('[1866314667,1866329441,1866329804].includes(pc)'));
 assert.ok(out.includes('liveView: mem.ld8(0x601f79ad)'));
 assert.throws(()=>patchBootMarks(src.replace(probes,'  const probes = [];')),/boot probes/);
 assert.throws(()=>patchBootMarks(src.replace(call,'    checkpoint(pc);\n')),/probe callback/);
 assert.throws(()=>patchBootMarks(src+call),/probe callback/);
 assert.throws(()=>patchBootMarks(src.replace(glyph,'')),/glyph job/);
 assert.throws(()=>patchBootMarks(src.replace(copy,'')),/copy job/);
 assert.throws(()=>patchBootMarks(src.replace(end,'')),/end of the boot report/);
 assert.ok(out.includes('report.versionDigit = String.fromCharCode(mem.ld8(2939607667));\n    return {...report'),'#179: the FIRMWARE digit, read at the end');
 assert.equal(out.split('out.topRight ??= []').length,3,'the corner recorder after the glyph and before the copy');
 assert.ok(out.includes("process.env.PEN_BATTERY_ROW === '1' && (R[3] & 0xffff) === 7040) R[0] = 1;"));
 const result={source:src,format:'module'};
 assert.ok(routeStartup('scenarios','boot',result,'boot').source.includes('report.batteryMarks'));
 assert.equal(routeStartup('scenarios','other',result,'boot'),result);
});

test('the real scenario table gets the policy without an early calibration fixture',()=>{
 const lab=resolve('build/ep1-lab/lab'),fixture=pathToFileURL(resolve('emulator/ep1/startup-fixture.mjs')).href;
 const scenarios=pathToFileURL(resolve(lab,'tools/emulator/dual/scenarios.mjs')).href;
 execFileSync(process.execPath,['--input-type=module','-e',`
  import assert from 'node:assert/strict';
  await import(${JSON.stringify(fixture)});
  const {scenarios}=await import(${JSON.stringify(scenarios)});
  assert.equal(scenarios.start.divResult,0);
  assert.equal(scenarios.start.limit,38_000_000);
  assert.equal(scenarios.start.calibration,undefined);
  assert.equal(scenarios.start.usb,'detached');
  assert.equal(scenarios.start.batteryAdc,900);
  assert.equal(scenarios.camera.divResult,0);
  assert.equal(scenarios.confirm.divResult,0);
 `],{env:{...process.env,OM3_REPO:lab}});
});

test('strict-start assertions require live polling and every milestone, not an exact list',()=>{
 const names=['parameter-division','gui-queue-return','calibration-return','camera-startup-wait',
  'osd-job','camera-ramp-callback','camera-command-wait','camera-startup-resumed',
  'osd-submit','camera-sequence-irq','camera-frame-callback','exp-completion-callback','image-completion-irq'];
 const marks=[{pc:'0x6f3db3ab',instruction:5,mark:255,liveView:0,livePolling:false}];
 const step={checkpoints:[...names,'bc-scpu-cs-error-8221'].map(name=>({name})),
  guiQueue:{liveAt:27_000_000,polls:8000},display:{glyphs:100,bitmaps:[{}]},pc:'0x6f1a3b9f',batteryMarks:marks,versionDigit:'7'};
 assert.deepEqual(checkStrictStart(step),{liveAt:27_000_000,polls:8000,glyphs:100,pc:'0x6f1a3b9f',batteryMarks:marks,versionDigit:'7',topRight:[],commands:[]});
 for(const missing of names) assert.throws(()=>checkStrictStart(
  {...step,checkpoints:step.checkpoints.filter(point=>point.name!==missing)}),missing);
 for(const bad of [
  {...step,guiQueue:{...step.guiQueue,liveAt:0}},
  {...step,guiQueue:{...step.guiQueue,polls:1000}},
  {...step,display:{...step.display,glyphs:0}},
  {...step,display:{...step.display,bitmaps:[]}},
 ]) assert.throws(()=>checkStrictStart(bad));
});

test('the child-only fixture restores NODE_OPTIONS on return and error',async()=>{
 const previous=process.env.NODE_OPTIONS;
 try {
  process.env.NODE_OPTIONS='--no-warnings';
  assert.equal(await withStartupDivPolicy(true,async()=>{
   assert.ok(process.env.NODE_OPTIONS.includes('--no-warnings --import=file:'));
   assert.ok(process.env.NODE_OPTIONS.endsWith('/emulator/ep1/startup-fixture.mjs'));return 42;
  }),42);
  assert.equal(process.env.NODE_OPTIONS,'--no-warnings');
  await assert.rejects(withStartupDivPolicy(true,async()=>{throw Error('stop')}),/stop/);
  assert.equal(process.env.NODE_OPTIONS,'--no-warnings');
  await withStartupDivPolicy(false,async()=>assert.equal(process.env.NODE_OPTIONS,'--no-warnings'));
  delete process.env.NODE_OPTIONS;
  await withStartupDivPolicy(true,async()=>assert.ok(process.env.NODE_OPTIONS));
  assert.equal(process.env.NODE_OPTIONS,undefined);
 } finally {
  if(previous===undefined)delete process.env.NODE_OPTIONS;else process.env.NODE_OPTIONS=previous;
 }
});

test('the row ON start may lose the battery icon and nothing else',()=>{
 const job=pointer=>({kind:1,x:294,y:3,pointer}),cmd=(command,x,y,resource)=>({command,x,y,width:22,height:13,resource});
 const other=cmd(23,1,86,1436),icon=[cmd(23,290,0,1390),cmd(3,294,3,1390)];
 const off={topRight:[job('0xafcc6780'),job('0xafcc66c0'),{...job('0xa01596e0'),kind:2}],commands:[other,...icon,other]};
 const on={topRight:[],commands:[other]};
 checkRowStart(off,on);
 assert.throws(()=>checkRowStart(off,{...on,topRight:[job('0xafcc66c0')]}),/icon at power-on/);
 assert.throws(()=>checkRowStart(off,{...on,commands:[]}),/recorded/);
 assert.throws(()=>checkRowStart(off,{...on,commands:[other,icon[0]]}),/not the battery icon/);
 assert.throws(()=>checkRowStart(off,{...on,commands:[cmd(1,1,1,1)]}),/not the battery icon/);
 assert.throws(()=>checkRowStart({...off,topRight:[job('0xafcc66c0')]},on),/both planes/);
});
