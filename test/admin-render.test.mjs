// Static presentation checks; no browser, database, network or email access.
import test from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {build} from 'esbuild';
import {createRequire} from 'node:module';
import {MemoryRouter} from 'react-router-dom';
test('administrator presentation escapes audit text and keeps gated actions disabled',async()=>{
 const previous=globalThis.window;globalThis.window={sessionStorage:{getItem:()=>null}};
 try{
  const compiled=await build({stdin:{contents:"export * from './src/AdminPanels.jsx';export {default as AdminLive} from './src/AdminLive.jsx';",resolveDir:process.cwd(),loader:'jsx'},bundle:true,write:false,platform:'node',format:'cjs',packages:'external',loader:{'.css':'empty'},define:{'import.meta.env.VITE_API_BASE_URL':'"/api/v1"'}});const module={exports:{}};new Function('require','module','exports',compiled.outputFiles[0].text)(createRequire(import.meta.url),module,module.exports);
  const {UserDirectory,AuditRows,AdminUnavailable,AdminCommandDialog,AnalyticsSummary,SettingsReadPanel}=module.exports;
  const render=(Component,props)=>renderToStaticMarkup(React.createElement(Component,props));
  const row={id:'self',full_name:'<script>name</script>',email:'user@kletech.ac.in',role:'ADMINISTRATOR',is_active:true,is_email_verified:true};
  const users=render(UserDirectory,{items:[row],user:{id:'self'},enabled:true,onEdit:()=>{throw Error('No write');}});assert.ok(users.includes('disabled=""'));assert.ok(users.includes('&lt;script&gt;'));assert.ok(users.includes('Your account'));
  const gated=render(UserDirectory,{items:[row],user:{id:'other'},enabled:false});assert.ok(gated.includes('disabled=""'));
  const audit=render(AuditRows,{items:[{id:'event',action:'SETTINGS_CHANGED',actor_user_id:'actor',occurred_at:'2026-12-14T10:00:00Z',reason:'<img src=x onerror=alert(1)>',before_state:{},after_state:{announcement:'<script>text</script>',password_hash:'never-render'}}]});assert.ok(!audit.includes('<img'));assert.ok(audit.includes('&lt;script&gt;'));assert.ok(!audit.includes('never-render'));
  const paused={version:1,campus_name:'Campus',announcement:'',registration_enabled:false,lobby_creation_enabled:false};
  const readOnly=render(SettingsReadPanel,{row:paused,reload:()=>{}});
  assert.ok(readOnly.includes('Campus'));assert.ok(readOnly.includes('Disabled'));assert.ok(readOnly.includes('read-only'));
  assert.ok(!readOnly.includes('Review settings change'));assert.ok(!readOnly.includes('Confirm change'));assert.ok(!readOnly.includes('Initialize settings'));
  const writable=render(SettingsReadPanel,{row:paused,canWrite:true,onEdit:()=>{},reload:()=>{}});assert.ok(writable.includes('Review settings change'));
  const closed=render(AdminUnavailable,{name:'Settings',refresh:()=>{}});assert.ok(closed.includes('not been activated'));assert.ok(!closed.includes('Confirm change'));
  const dialog=render(AdminCommandDialog,{kind:'settings',row:null,available:false,onClose:()=>{},onSaved:()=>{throw Error('No write');}});assert.ok(dialog.includes('Choose explicitly'));assert.ok(dialog.includes('disabled=""'));
  const totals=render(AnalyticsSummary,{data:{start_date:'2026-12-14',end_date:'2026-12-14',timezone:'Asia/Kolkata',total_scheduled_games:3,non_cancelled_games:2,games_by_current_status:{COMPLETED:2,CANCELLED:1},definition:'Scheduled starts; current lifecycle status.'}});assert.ok(totals.includes('Non-cancelled games'));assert.ok(!totals.includes('attendance rate'));
  const shell=renderToStaticMarkup(React.createElement(MemoryRouter,null,React.createElement(module.exports.AdminLive,{user:{id:'admin',name:'Administrator',email:'admin@kletech.ac.in',role:'ADMINISTRATOR'},Brand:()=>React.createElement('span',null,'UniSport AI')})));
  // Carousel setPage selects the first main element globally; admin must retain
  // its landmark without becoming that hidden carousel target. Carousel nav CSS
  // is also global, so the section switcher must avoid its nav selector.
  assert.ok(shell.includes('role="main"'));assert.ok(!shell.includes('<main'));
  assert.ok(shell.includes('role="navigation" class="opTabs"'));assert.ok(!shell.includes('<nav class="opTabs"'));
 }finally{globalThis.window=previous;}
});
