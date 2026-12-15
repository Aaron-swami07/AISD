import test from 'node:test';
import assert from 'node:assert/strict';
import {createAuthClient} from '../src/auth-api.mjs';
import {appendPersonal,createStudentClient,offerClock,personalOfferSeconds} from '../src/student-api.mjs';

test('personal pages use only authenticated GETs with bounded pagination and no actor identifiers',async()=>{
 const calls=[];
 const auth=createAuthClient({storage:{getItem:()=> 'test-jwt'},fetcher:async(url,options)=>{calls.push({url,...options});return new Response(JSON.stringify({items:[],total:0,next_cursor:null}));}});
 const api=createStudentClient(auth);
 await api.schedule();await api.waitlist({cursor:'private+/='});
 assert.equal(calls[0].url,'/api/v1/students/me/schedule?limit=10');
 assert.equal(new URL(calls[1].url,'https://local.test').searchParams.get('cursor'),'private+/=');
 for(const call of calls){assert.equal(call.method,'GET');assert.equal(call.body,undefined);assert.equal(call.headers.Authorization,'Bearer test-jwt');assert.ok(!call.url.includes('user_id'));assert.ok(!call.url.includes('/slots'));}
});

test('personal pagination replaces duplicate records with current offers',()=>{
 const rows=appendPersonal([{id:'one',offer_state:'OPEN'}],[{id:'one',offer_state:'EXPIRED'},{id:'two'}]);
 assert.equal(rows.length,2);assert.equal(rows[0].offer_state,'EXPIRED');
});

test('shared offers use server time and elapsed monotonic time, expire exactly, and never exceed ten minutes',()=>{
 const server='2026-12-14T10:00:00Z';
 const entry={offer_state:'OPEN',offer:{expires_at:'2026-12-14T10:05:00Z'},game:{scheduled_start_at:'2026-12-14T11:00:00Z'}};
 assert.equal(personalOfferSeconds(entry,server,0),300);
 assert.equal(personalOfferSeconds(entry,server,300000),0);
 assert.equal(personalOfferSeconds(entry,server,400000),0);
 assert.equal(personalOfferSeconds({...entry,offer:{expires_at:'2026-12-14T12:00:00Z'}},server,0),600);
 assert.equal(personalOfferSeconds({...entry,game:{scheduled_start_at:'2026-12-14T10:02:00Z'}},server,0),120);
 assert.equal(personalOfferSeconds({...entry,offer_state:'EXPIRED'},server),0);
 assert.equal(personalOfferSeconds(entry,'invalid'),0);
 assert.equal(offerClock(600),'10:00');assert.equal(offerClock(1),'0:01');
});

test('personal HTTP failures surface without retrying or granting access',async()=>{
 let calls=0,removed=false;
 const auth=createAuthClient({storage:{getItem:()=> 'test-jwt',removeItem:()=>{removed=true;}},fetcher:async()=>{calls++;return new Response(JSON.stringify({detail:'Unavailable'}),{status:503});}});
 await assert.rejects(createStudentClient(auth).schedule(),error=>error.status===503);
 assert.equal(calls,1);assert.equal(removed,false);
});
