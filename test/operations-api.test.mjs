import test from 'node:test';
import assert from 'node:assert/strict';
import {createAuthClient,canAccess} from '../src/auth-api.mjs';
import {createOperationsClient,isCoordinator,mergeRows,notificationRows,attendanceOperations} from '../src/operations-api.mjs';
function setup(responses=[]){
 const calls=[];let expired=false;
 const auth=createAuthClient({storage:{getItem:()=> 'mock-token',removeItem:()=>{}},onExpired:()=>{expired=true;},fetcher:async(url,options)=>{calls.push({url,...options});const r=responses.shift()||{status:200,data:{items:[],next_cursor:null}};return new Response(JSON.stringify(r.data),{status:r.status});}});
 return {client:createOperationsClient(auth),calls,expired:()=>expired};
}
test('opening inbox fetches only personal notifications and never marks them read',async()=>{
 const {client,calls}=setup();await client.inbox();assert.equal(calls.length,1);assert.equal(calls[0].url,'/api/v1/notifications?limit=50');assert.equal(calls[0].method,'GET');assert.equal(calls[0].body,undefined);assert.equal(calls[0].headers.Authorization,'Bearer mock-token');
});
test('notification cursors preserve timezone and UUID as a pair',async()=>{
 const {client,calls}=setup();const cursor={before_at:'2026-12-14T10:00:00+05:30',before_id:'notification-id'};await client.inbox({cursor});const url=new URL(calls[0].url,'https://local.test');assert.equal(url.searchParams.get('before_at'),cursor.before_at);assert.equal(url.searchParams.get('before_id'),cursor.before_id);assert.throws(()=>client.inbox({cursor:{before_id:'partial'}}),/Both notification cursor/);assert.equal(calls.length,1);
});
test('read and unread are explicit PATCH actions without extra user identifiers',async()=>{
 const {client,calls}=setup([{status:200,data:{id:'n',read_at:'2026-12-14T10:00:00Z'}},{status:200,data:{id:'n',read_at:null}}]);const read=await client.markRead('n',true),unread=await client.markRead('n',false);assert.ok(read.read_at);assert.equal(unread.read_at,null);assert.deepEqual(calls.map(c=>c.method),['PATCH','PATCH']);assert.deepEqual(calls.map(c=>JSON.parse(c.body)),[{read:true},{read:false}]);assert.ok(calls.every(c=>c.url==='/api/v1/notifications/n/read'));
});
test('notification search/read filters operate only on loaded messages',()=>{
 const items=[{id:'a',title:'Seat offer',body:'Review your game',kind:'WAITLIST_AVAILABLE',read_at:null},{id:'b',title:'Game cancelled',body:'Campus event',kind:'CANCELLATION',read_at:'2026-12-14'}];assert.deepEqual(notificationRows(items,{filter:'unread',query:'SEAT'}).map(n=>n.id),['a']);assert.deepEqual(notificationRows(items,{filter:'read'}).map(n=>n.id),['b']);assert.equal(notificationRows(items,{query:'missing'}).length,0);
});
test('pagination deduplicates IDs while keeping server order and updated read status',()=>{
 const rows=mergeRows([{id:'a',read_at:null},{id:'b',read_at:null}],[{id:'b',read_at:'server-time'},{id:'c',read_at:null}]);assert.deepEqual(rows.map(r=>r.id),['a','b','c']);assert.equal(rows[1].read_at,'server-time');
});
test('pending penalty waivers use bounded offset pagination without restriction-state GET',async()=>{
 const {client,calls}=setup();await client.pendingWaivers();await client.pendingWaivers({offset:50});assert.deepEqual(calls.map(c=>c.url),['/api/v1/penalty-waivers?limit=50&offset=0','/api/v1/penalty-waivers?limit=50&offset=50']);assert.ok(calls.every(c=>c.method==='GET'&&!c.url.includes('restrictions/me')));
});
test('coordinator decisions send exact reason and decision payloads',async()=>{
 const {client,calls}=setup();await client.cancelGame('g','  Unsafe conditions  ');await client.reviewWaiver('w','REJECT','  Evidence insufficient  ');assert.equal(calls[0].url,'/api/v1/games/g/coordinator-cancel');assert.deepEqual(JSON.parse(calls[0].body),{reason:'Unsafe conditions'});assert.equal(calls[1].url,'/api/v1/penalty-waivers/w/review');assert.deepEqual(JSON.parse(calls[1].body),{decision:'REJECT',reason:'Evidence insufficient'});
});
test('backend role checks do not grant administrator automatic coordinator access',()=>{
 for(const role of ['STUDENT','ADMINISTRATOR']){assert.equal(isCoordinator({role}),false);assert.equal(canAccess({role},'coordinator'),false);}assert.equal(isCoordinator({role:'SPORTS_COORDINATOR'}),true);assert.equal(isCoordinator(null),false);
});
test('attendance workflows use a separate authenticated client instead of operations demo methods',()=>{
 const {client,calls}=setup();assert.deepEqual(attendanceOperations,['Attendance','No-show reports','Disputes']);for(const name of ['checkIn','reportNoShow','dispute','decideDispute'])assert.equal(client[name],undefined);assert.equal(calls.length,0);
});
test('permission errors and decision conflicts are visible without retrying writes',async()=>{
 const {client,calls,expired}=setup([{status:403,data:{detail:'Insufficient permissions'}},{status:409,data:{detail:'Waiver already decided'}},{status:503,data:{detail:'Restriction history requires review'}}]);await assert.rejects(client.pendingWaivers(),e=>e.status===403);assert.equal(expired(),false);await assert.rejects(client.reviewWaiver('w','APPROVE','Reason'),e=>e.status===409);await assert.rejects(client.reviewWaiver('w','APPROVE','Reason'),e=>e.status===503);assert.equal(calls.length,3);
});
