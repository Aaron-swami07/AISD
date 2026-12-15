import test from 'node:test';
import assert from 'node:assert/strict';
import {createAuthClient} from '../src/auth-api.mjs';
import {createGamesClient,selectGames,appendGames,campusDay,openSeats,isUpcoming} from '../src/games-api.mjs';
const now=Date.parse('2026-12-14T10:00:00Z');
const game=(id,extra={})=>({id,sport:{id:'sport-id',name:'Football'},game_format:{name:'Five-a-side'},status:'CONFIRMED',scheduled_start_at:'2026-12-15T10:00:00Z',target_player_count:10,confirmed_player_count:4,is_owner:false,...extra});
test('catalog, paginated list and detail only use authenticated GET requests',async()=>{
 const calls=[];
 const auth=createAuthClient({storage:{getItem:()=> 'mock-jwt'},fetcher:async(url,options)=>{calls.push({url,...options});return new Response(JSON.stringify(url.endsWith('sports')?[]:{items:[],next_cursor:null}));}});
 const api=createGamesClient(auth);await api.sports();await api.list({sport:'sport-id',status:'IN_PROGRESS',cursor:'cursor+/='});await api.detail('game-id');
 assert.equal(calls[0].url,'/api/v1/sports');
 const query=new URL(calls[1].url,'https://local.test').searchParams;
 assert.equal(query.get('sport_id'),'sport-id');assert.equal(query.get('status'),'IN_PROGRESS');assert.equal(query.get('cursor'),'cursor+/=');assert.equal(query.get('limit'),'50');
 assert.equal(calls[2].url,'/api/v1/games/game-id');
 for(const call of calls){assert.equal(call.method,'GET');assert.equal(call.body,undefined);assert.equal(call.headers.Authorization,'Bearer mock-jwt');assert.ok(!call.url.includes('/slots'));}
});
test('all-status hosting reads omit status filter',async()=>{
 let path;await createGamesClient({read:p=>{path=p;}}).list({status:''});assert.ok(!new URL(path,'https://local.test').searchParams.has('status'));
});
test('resource 403 preserves session; 401 clears session',async()=>{
 let removed=false,expired=false,status=403;
 const auth=createAuthClient({storage:{getItem:()=> 'mock-jwt',removeItem:()=>{removed=true;}},onExpired:()=>{expired=true;},fetcher:async()=>new Response(JSON.stringify({detail:'Access unavailable'}),{status})});
 await assert.rejects(auth.read('games'),e=>e.status===403);assert.equal(removed,false);assert.equal(expired,false);
 status=401;await assert.rejects(auth.read('games'),e=>e.status===401);assert.equal(removed,true);assert.equal(expired,true);
});
test('date filters use campus timezone across midnight',()=>{
 assert.equal(campusDay('2026-12-14T20:00:00Z'),'2026-12-15');assert.equal(selectGames([game('a',{scheduled_start_at:'2026-12-14T20:00:00Z'})],{date:'2026-12-15'},now).length,1);
});
test('open-seat filter excludes full, cancelled and past games',()=>{
 const rows=[game('open'),game('full',{confirmed_player_count:10}),game('cancelled',{status:'CANCELLED'}),game('past',{scheduled_start_at:'2026-12-13T10:00:00Z'})];
 assert.deepEqual(selectGames(rows,{availability:'open'},now).map(g=>g.id),['open']);assert.equal(openSeats(game('over',{confirmed_player_count:12})),0);assert.equal(isUpcoming(rows[3],now),false);
});
test('search and sort preserve authoritative ownership without inventing participation',()=>{
 const rows=[game('a'),game('b',{confirmed_player_count:2}),game('c',{sport:{name:'Badminton'},is_owner:true})];
 assert.deepEqual(selectGames(rows,{query:'FOOT',sort:'spots'},now).map(g=>g.id),['b','a']);assert.equal(selectGames(rows,{},now).find(g=>g.id==='a').is_owner,false);assert.equal(rows[0].is_joined,undefined);
});
test('pagination deduplicates UUIDs and updates counts',()=>{
 const result=appendGames([game('a')],[game('a',{confirmed_player_count:7}),game('b')]);assert.equal(result.length,2);assert.equal(result[0].confirmed_player_count,7);
});
