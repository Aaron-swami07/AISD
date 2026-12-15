// Software rendering checks only: no browser, network, database or email calls.
import test from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {build} from 'esbuild';
import {createRequire} from 'node:module';

test('case presentation escapes evidence and renders closed-gate/disabled actions',async()=>{
 const previous=globalThis.window;
 globalThis.window={sessionStorage:{getItem:()=>null}};
 try{
  const compiled=await build({entryPoints:['src/AttendanceLive.jsx'],bundle:true,write:false,platform:'node',format:'cjs',packages:'external',loader:{'.css':'empty'},define:{'import.meta.env.VITE_API_BASE_URL':'"/api/v1"'}});
  const module={exports:{}};
  new Function('require','module','exports',compiled.outputFiles[0].text)(createRequire(import.meta.url),module,module.exports);
  const {CaseEvidence,AttendanceFailure,AttendanceCommandDialog,WitnessOpportunityRows}=module.exports;
  const row={occurred_at:'2026-12-14T10:00:00Z',statement:'<script>private text</script>',evidence:'<img src=x onerror=alert(1)>'};
  const evidence=renderToStaticMarkup(React.createElement(CaseEvidence,{title:'Student evidence',row}));
  assert.ok(evidence.includes('&lt;script&gt;'));assert.ok(!evidence.includes('<script>'));assert.ok(!evidence.includes('<img src=x'));
  const closed=renderToStaticMarkup(React.createElement(AttendanceFailure,{error:{status:503,message:'Activation pending'},retry:()=>{}}));
  assert.ok(closed.includes('currently unavailable'));assert.ok(closed.includes('role="alert"'));assert.ok(!closed.includes('Confirm submission'));
  const disabled=renderToStaticMarkup(React.createElement(AttendanceCommandDialog,{kind:'checkIn',available:false,onClose:()=>{},onSubmit:()=>{throw new Error('No submit allowed during rendering');}}));
  assert.ok(disabled.includes('disabled=""'));assert.ok(disabled.includes('no longer available'));
  const witness=renderToStaticMarkup(React.createElement(AttendanceCommandDialog,{kind:'statement',participant:{name:'<script>target</script>'},available:false,onClose:()=>{},onSubmit:()=>{throw Error('No witness submission during rendering');}}));
  assert.ok(witness.includes('Add supporting statement'));assert.ok(witness.includes('What did you observe?'));assert.ok(witness.includes('maxLength="2000"'));assert.ok(witness.includes('maxLength="4000"'));assert.ok(witness.includes('disabled=""'));assert.ok(witness.includes('&lt;script&gt;target'));assert.ok(witness.includes('reporter, reported student and coordinators'));assert.ok(!witness.includes('Coordinator decision'));
  const opportunities=renderToStaticMarkup(React.createElement(WitnessOpportunityRows,{items:[{report_id:'r',target_name:'<img src=x>',reported_at:'2026-12-14T10:00:00Z',can_submit:true,statement:'never display original evidence'}],busy:true,onSelect:()=>{throw Error('No selection during render');}}));
  assert.ok(opportunities.includes('&lt;img src=x&gt;'));assert.ok(!opportunities.includes('never display'));assert.ok(opportunities.includes('disabled=""'));
 }finally{globalThis.window=previous;}
});
