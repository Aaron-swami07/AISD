// Static presentation checks only; no database, network, browser or email calls.
import test from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {MemoryRouter} from 'react-router-dom';
import {build} from 'esbuild';
import {createRequire} from 'node:module';

test('personal panels render authoritative counts, safe records, expired offers and independent errors',async()=>{
 const previous=globalThis.window;globalThis.window={sessionStorage:{getItem:()=>null}};
 try{
  const compiled=await build({entryPoints:['src/StudentCommitments.jsx'],bundle:true,write:false,platform:'node',format:'cjs',packages:'external',loader:{'.css':'empty'},define:{'import.meta.env.VITE_API_BASE_URL':'"/api/v1"'}});
  const module={exports:{}};new Function('require','module','exports',compiled.outputFiles[0].text)(createRequire(import.meta.url),module,module.exports);
  const {JoinedSchedule,PersonalWaitlist}=module.exports;
  const game={id:'game-one',sport:{name:'<script>Sport</script>'},game_format:{name:'Doubles'},scheduled_start_at:'2026-12-14T11:00:00Z',actual_end_at:null,status:'CONFIRMED',is_owner:false};
  const state={items:[game],total:27,next_cursor:'next',loading:false,error:null,server_time:'2026-12-14T10:00:00Z'};
  const render=(component,state,extra={})=>renderToStaticMarkup(React.createElement(MemoryRouter,null,React.createElement(component,{state,onMore:()=>{},onRetry:()=>{},onRefresh:()=>{},...extra})));
  const joined=render(JoinedSchedule,state);
  assert.ok(joined.includes('27 total joined games'));assert.ok(joined.includes('1 loaded'));assert.ok(joined.includes('Load more joined games'));
  assert.ok(joined.includes('End not recorded'));assert.ok(joined.includes('&lt;script&gt;'));assert.ok(!joined.includes('<script>'));assert.ok(!joined.includes('Hosting'));
  const entry={id:'entry-one',game,joined_at:'2026-12-14T09:00:00Z',offer_state:'OPEN',offer:{id:'offer',expires_at:'2026-12-14T10:05:00Z'}};
  const waiting=render(PersonalWaitlist,{...state,items:[entry]},{elapsedMs:300000});
  assert.ok(waiting.includes('Offer expired'));assert.ok(!waiting.includes('role="timer"'));assert.ok(!waiting.includes('Claim seat'));assert.ok(waiting.includes('/lobby/game-one'));
  const error=render(JoinedSchedule,{...state,items:[],total:null,error:{message:'<private error>'}});
  assert.ok(error.includes('role="alert"'));assert.ok(error.includes('&lt;private error&gt;'));assert.ok(!error.includes('No confirmed active games'));
  const empty=render(PersonalWaitlist,{...state,items:[],total:0,next_cursor:null});
  assert.ok(empty.includes('No recorded waitlist entries'));assert.ok(!empty.includes('Load more waitlist entries'));
 }finally{globalThis.window=previous;}
});
