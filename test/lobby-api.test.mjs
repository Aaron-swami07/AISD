import test from 'node:test';
import assert from 'node:assert/strict';
import {createAuthClient} from '../src/auth-api.mjs';
import {createLobbyClient,lobbyGate,lobbyPermissions,offerRemaining,remainingLabel,validateDraft} from '../src/lobby-api.mjs';
const now=Date.parse('2026-12-14T10:00:00Z'),student={role:'STUDENT'},game={is_owner:false,status:'CONFIRMED',scheduled_start_at:'2026-12-15T10:00:00Z'};
function setup(responses=[]){
 const calls=[],client=createLobbyClient(createAuthClient({storage:{getItem:()=> 'mock-jwt'},fetcher:async(url,options)=>{calls.push({url,...options});const next=responses.shift()||{status:200,data:{status:'OK'}};return new Response(next.status===204?null:JSON.stringify(next.data),{status:next.status});}}));
 return {client,calls};
}
test('initializing lobby integration never generates slots or submits mutations',()=>{
 const {calls}=setup();assert.equal(calls.length,0);assert.equal(Object.isFrozen(lobbyGate),true);assert.ok(Object.values(lobbyGate).every(v=>v===false));
});
test('creation payload contains only contract fields; slot generation requires explicit call',async()=>{
 const {client,calls}=setup();await client.create({game_format_id:'format',starting_slot_id:'slot',extension_minutes:'15',target_player_count:'4',creator_id:'forbidden',is_owner:true});
 assert.deepEqual(JSON.parse(calls[0].body),{game_format_id:'format',starting_slot_id:'slot',extension_minutes:15,target_player_count:4});assert.equal(calls[0].method,'POST');assert.equal(calls[0].url,'/api/v1/games');
 await client.slots();assert.equal(calls[1].url,'/api/v1/games/slots');assert.equal(calls[1].method,'GET');
});
test('leave/removal use DELETE without request bodies and preserve JWT',async()=>{
 const {client,calls}=setup([{status:204},{status:200,data:{status:'REMOVED'}}]);await client.leave('game');await client.removeWaitlist('game');
 assert.equal(calls[0].url,'/api/v1/games/game/participants/me');assert.equal(calls[1].url,'/api/v1/games/game/waitlist/me');
 for(const c of calls){assert.equal(c.method,'DELETE');assert.equal(c.body,undefined);assert.equal(c.headers.Authorization,'Bearer mock-jwt');}
});
test('waitlist and ownership state use separate protected reads',async()=>{
 const {client,calls}=setup();await client.waitlist('game');await client.ownership('game');assert.deepEqual(calls.map(c=>c.url),['/api/v1/games/game/waitlist/me','/api/v1/games/game/ownership']);assert.ok(calls.every(c=>c.method==='GET'));
});
test('claims use the server offer UUID without specifying a winner or owner',async()=>{
 const {client,calls}=setup();await client.claimSeat('game','seat-offer');await client.claimOwnership('game','owner-offer');
 assert.equal(calls[0].url,'/api/v1/games/game/waitlist/claim');assert.equal(calls[1].url,'/api/v1/games/game/ownership/claim');assert.deepEqual(calls.map(c=>JSON.parse(c.body)),[{offer_id:'seat-offer'},{offer_id:'owner-offer'}]);
});
test('ownership reasons/cancellation and undo idempotency follow backend contracts',async()=>{
 const {client,calls}=setup();await client.relinquish('game','  Cannot attend  ');await client.cancel('game','');await client.undoLeave('game','event','stable-request');await client.undoLeave('game','event','stable-request');
 assert.equal(calls[0].url,'/api/v1/games/game/ownership/relinquish');assert.deepEqual(JSON.parse(calls[0].body),{reason:'Cannot attend'});assert.deepEqual(JSON.parse(calls[1].body),{});assert.deepEqual(JSON.parse(calls[2].body),{leave_event_id:'event',request_id:'stable-request'});assert.equal(calls[2].body,calls[3].body);
});
test('gate/conflict failures surface without automatically retrying writes',async()=>{
 const {client,calls}=setup([{status:503,data:{detail:'Claims unavailable'}},{status:409,data:{detail:'Seat already claimed'}}]);
 await assert.rejects(client.claimSeat('game','offer'),e=>e.status===503&&e.message==='Claims unavailable');await assert.rejects(client.claimSeat('game','offer'),e=>e.status===409&&e.message==='Seat already claimed');assert.equal(calls.length,2);
});
test('structured Undo Leave outcomes remain useful without dumping identifiers',async()=>{
 const {client}=setup([{status:409,data:{detail:{outcome:'WAITLIST_CONFLICT',actor_user_id:'private'}}}]);await assert.rejects(client.undoLeave('game','event','request'),e=>e.message==='Recovery outcome: WAITLIST_CONFLICT'&&!e.message.includes('private'));
});
test('owner never gets ordinary leave; personal actions need confirmed membership',()=>{
 assert.equal(lobbyPermissions({...game,is_owner:true},{is_owner:true},student,now).leave,false);assert.equal(lobbyPermissions({...game,is_owner:true},{is_owner:true},student,now).cancel,true);
 assert.equal(lobbyPermissions(game,{denied:true},student,now).leave,false);assert.equal(lobbyPermissions(game,null,student,now).leave,false);assert.equal(lobbyPermissions(game,{is_owner:false},student,now).leave,true);
 assert.equal(lobbyPermissions(game,{is_owner:false},{role:'SPORTS_COORDINATOR'},now).leave,false);
 assert.equal(lobbyPermissions({...game,scheduled_start_at:new Date(now+4*3600000).toISOString()},{is_owner:false},student,now).leave,false);
});
test('shared-offer countdowns expire without extending a claim window',()=>{
 const offer={id:'offer',status:'OPEN',expires_at:new Date(now+600000).toISOString()};assert.equal(offerRemaining(offer,now),600);assert.equal(remainingLabel(600),'10:00');assert.equal(offerRemaining(offer,now+600000),0);assert.equal(offerRemaining({...offer,expired:true},now),0);assert.equal(offerRemaining({...offer,status:'CLAIMED'},now),0);
 assert.equal(lobbyPermissions(game,{is_owner:false,offer},student,now).claim,true);assert.equal(lobbyPermissions({...game,is_owner:true},{is_owner:true,offer},student,now).claim,false);
 assert.equal(lobbyPermissions({...game,is_owner:true},{is_owner:true,offer},student,now+600000).relinquish,false);
});
test('draft validation enforces format limits, real available slots and extension increments',()=>{
 const f={id:'f',min_players:2,max_players:4},slots=[{id:'s',status:'AVAILABLE'}],values={game_format_id:'f',starting_slot_id:'s',extension_minutes:15,target_player_count:3};
 assert.deepEqual(validateDraft(values,f,slots),{});const e=validateDraft({...values,target_player_count:5,extension_minutes:10,starting_slot_id:'invented'},f,slots);assert.ok(e.target_player_count&&e.extension_minutes&&e.starting_slot_id);assert.ok(validateDraft(values,f,[{id:'s',status:'CANCELLED'}]).starting_slot_id);
});
