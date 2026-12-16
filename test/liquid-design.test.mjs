import test from 'node:test';
import assert from 'node:assert/strict';
import React from 'react';
import {renderToStaticMarkup} from 'react-dom/server';
import {MemoryRouter} from 'react-router-dom';
import {build} from 'esbuild';
import {createRequire} from 'node:module';

test('restored application keeps connected clients and excludes the old demo engines',async()=>{
 const compiled=await build({entryPoints:['src/account.jsx'],bundle:true,write:false,metafile:true,loader:{'.css':'empty'},define:{'import.meta.env.VITE_API_BASE_URL':'"/api/v1"'}});
 const inputs=new Set(Object.keys(compiled.metafile.inputs));
 for(const legacy of ['campus.jsx','lobbies.mjs','lobbyPages.jsx','operations.jsx','review.mjs','Admin.jsx','admin.mjs'])assert.equal(inputs.has('src/'+legacy),false,legacy+' must stay out of the application');
 for(const client of ['auth-api.mjs','games-api.mjs','lobby-api.mjs','student-api.mjs','operations-api.mjs','attendance-api.mjs','admin-api.mjs','slot-availability.mjs'])assert.ok(inputs.has('src/'+client),client+' must remain connected');
 assert.ok(![...inputs].some(path=>path.startsWith('test/')));
});

test('restored visual components display real counts and preserve role-specific navigation',async()=>{
 const compiled=await build({entryPoints:['src/LiquidUI.jsx'],bundle:true,write:false,platform:'node',format:'cjs',packages:'external',loader:{'.css':'empty'}});
 const module={exports:{}};new Function('require','module','exports',compiled.outputFiles[0].text)(createRequire(import.meta.url),module,module.exports);
 const {CampusHeader,CapacityMeter}=module.exports;
 const header=role=>renderToStaticMarkup(React.createElement(MemoryRouter,null,React.createElement(CampusHeader,{user:{name:'Campus Player',role},Brand:()=>React.createElement('span',null,'UniSport AI'),active:'dashboard'})));
 const student=header('STUDENT');assert.ok(student.includes('Notifications'));assert.ok(!student.includes('href="/admin"'));assert.ok(!student.includes('href="/coordinator"'));assert.ok(student.includes('aria-current="page"'));
 assert.ok(header('ADMINISTRATOR').includes('href="/admin"'));assert.ok(header('SPORTS_COORDINATOR').includes('href="/coordinator"'));
 const capacity=renderToStaticMarkup(React.createElement(CapacityMeter,{confirmed:3,target:6,minimum:4}));
 assert.ok(capacity.includes('3 / 6 players'));assert.ok(capacity.includes('Minimum 4'));assert.ok(capacity.includes('aria-valuenow="3"'));assert.equal((capacity.match(/class="filled"/g)||[]).length,3);
});
