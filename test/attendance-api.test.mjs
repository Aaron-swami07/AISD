import test from 'node:test';
import assert from 'node:assert/strict';
import {createAuthClient} from '../src/auth-api.mjs';
import {createAttendanceClient,attendanceCommand,remainingDisputeSeconds,visibleCaseActions,caseStage,witnessCanSubmit} from '../src/attendance-api.mjs';
function setup(responses=[]){
 const calls=[];let expired=false;
 const auth=createAuthClient({storage:{getItem:()=> 'mock-token',removeItem:()=>{}},onExpired:()=>{expired=true;},fetcher:async(url,options)=>{calls.push({url,...options});const next=responses.shift()||{status:200,data:{items:[],next_cursor:null}};return new Response(JSON.stringify(next.data),{status:next.status});}});
 return {client:createAttendanceClient(auth),calls,expired:()=>expired};
}
test('attendance and case reads never submit check-ins, reports or decisions',async()=>{
 const {client,calls}=setup();await client.mine('g');await client.roster('g');await client.case('r');await client.cases();await client.queue({stage:'AWAITING_RESPONSE'});
 assert.deepEqual(calls.map(c=>c.url),['/api/v1/games/g/attendance/me','/api/v1/games/g/attendance','/api/v1/no-show-reports/r','/api/v1/no-show-reports/me?limit=50','/api/v1/coordinator/no-show-reports?limit=50&stage=AWAITING_RESPONSE']);
 for(const c of calls){assert.equal(c.method,'GET');assert.equal(c.body,undefined);assert.equal(c.headers.Authorization,'Bearer mock-token');}
});
test('paired case cursors preserve the server time zone and UUID',async()=>{
 const {client,calls}=setup();const cursor={before_at:'2026-12-14T10:00:00+05:30',before_id:'case-reference'};await client.cases({cursor});await client.queue({cursor,stage:'RESOLVED'});
 for(const c of calls){const q=new URL(c.url,'https://local.test').searchParams;assert.equal(q.get('before_at'),cursor.before_at);assert.equal(q.get('before_id'),cursor.before_id);}
 assert.throws(()=>client.queue({cursor:{before_id:'incomplete'}}),/Both case cursor/);assert.equal(calls.length,2);
});
test('check-in and report send only authenticated command contract fields',async()=>{
 const {client,calls}=setup();await client.checkIn('g',{request_id:'req',actor_user_id:'forbidden',occurred_at:'fake'});await client.report('g',{request_id:'report-req',participant_id:'target-participant',statement:' Observed ',evidence:' Evidence ',role:'coordinator',penalty:5});
 assert.deepEqual(JSON.parse(calls[0].body),{request_id:'req'});assert.deepEqual(JSON.parse(calls[1].body),{request_id:'report-req',participant_id:'target-participant',statement:'Observed',evidence:'Evidence'});
 assert.equal(calls[0].url,'/api/v1/games/g/attendance/check-in');assert.equal(calls[1].url,'/api/v1/games/g/no-show-reports');
});
test('response and corroboration endpoints preserve evidence as plain text',async()=>{
 const {client,calls}=setup();const body={request_id:'req',statement:' Explanation ',evidence:'<script>not executable</script>'};await client.respond('r',body);await client.statement('r',body);assert.deepEqual(calls.map(c=>c.url),['/api/v1/no-show-reports/r/response','/api/v1/no-show-reports/r/statements']);for(const c of calls)assert.deepEqual(JSON.parse(c.body),{request_id:'req',statement:'Explanation',evidence:body.evidence});
});
test('final review never sends points, reviewer identity or client time',async()=>{
 const {client,calls}=setup();await client.decide('r',{request_id:'req',outcome:'OVERTURNED',reason:' Reviewed evidence ',points:3,actor_user_id:'forbidden',occurred_at:'fake'});assert.equal(calls[0].url,'/api/v1/coordinator/no-show-reports/r/decision');assert.deepEqual(JSON.parse(calls[0].body),{request_id:'req',outcome:'OVERTURNED',reason:'Reviewed evidence'});
});
test('explicit retry uses an immutable command and the same request ID',async()=>{
 const values={statement:' Original statement ',evidence:'Supporting text',participant_id:'target'};const command=attendanceCommand('report',values,'stable-request');values.statement='Edited later';assert.equal(command.statement,'Original statement');assert.ok(Object.isFrozen(command));
 const {client,calls}=setup([{status:503,data:{detail:'Attendance is not activated'}},{status:503,data:{detail:'Attendance is not activated'}}]);for(let i=0;i<2;i++)await assert.rejects(client.report('g',command),e=>e.status===503);assert.equal(calls.length,2);assert.equal(calls[0].body,calls[1].body);
});
test('gate, deadline and conflict errors stay visible without automatic retries',async()=>{
 for(const status of [503,409,404]){const {client,calls}=setup([{status,data:{detail:'Action unavailable'}}]);await assert.rejects(client.respond('r',{request_id:'req',statement:'Text'}),e=>e.status===status);assert.equal(calls.length,1);}
});
test('case 403 does not erase a valid authenticated session',async()=>{
 const {client,expired}=setup([{status:403,data:{detail:'Case access denied'}}]);await assert.rejects(client.case('r'),e=>e.status===403);assert.equal(expired(),false);
});
test('validation exposes field messages without rejected evidence values',async()=>{
 const {client}=setup([{status:422,data:{detail:[{loc:['body','statement'],msg:'Statement required',input:'private evidence'}]}}]);await assert.rejects(client.respond('r',{request_id:'req',statement:''}),e=>e.fields.statement==='Statement required'&&!e.message.includes('private evidence'));
});
test('deadline countdown uses server time and elapsed time, not the browser clock',()=>{
 const row={server_time:'2026-12-14T10:00:00Z',dispute_deadline:'2026-12-15T10:00:00Z'};assert.equal(remainingDisputeSeconds(row),86400);assert.equal(remainingDisputeSeconds(row,3600000),82800);assert.equal(remainingDisputeSeconds(row,86400000),0);assert.equal(remainingDisputeSeconds({}),0);
});
test('reply closes at displayed deadline; review never auto-enables at expiry',()=>{
 const row={server_time:'2026-12-14T10:00:00Z',dispute_deadline:'2026-12-14T10:01:00Z',can_respond:true,can_review:false};assert.equal(visibleCaseActions(row,false).respond,true);assert.equal(visibleCaseActions(row,true,60000).respond,false);assert.equal(visibleCaseActions(row,true,60000).review,false);
});
test('review requires backend capability and coordinator role; final cases stay closed',()=>{
 const row={can_review:true,can_respond:false};assert.equal(visibleCaseActions(row,false).review,false);assert.equal(visibleCaseActions(row,true).review,true);assert.equal(visibleCaseActions({...row,can_review:false},true).review,false);assert.deepEqual(visibleCaseActions({...row,decision:{outcome:'CONFIRMED'}},true),{respond:false,review:false});
});
test('labels distinguish open responses from manual review and final outcomes',()=>{
 assert.equal(caseStage('AWAITING_RESPONSE'),'Response window open');assert.equal(caseStage('READY_FOR_REVIEW'),'Ready for coordinator review');assert.equal(caseStage('CONFIRMED'),'No-show confirmed');assert.equal(caseStage('OVERTURNED'),'No-show overturned');
});

test('witness discovery and eligibility are private GETs without participant or reporter identity payloads',async()=>{
 const {client,calls}=setup();
 await client.witnessOpportunities('g',{cursor:{before_at:'2026-12-14T10:00:00+05:30',before_id:'r'}});
 await client.witnessEligibility('r');
 assert.ok(calls[0].url.startsWith('/api/v1/games/g/witness-opportunities?limit=50'));
 assert.equal(new URL(calls[0].url,'https://local.test').searchParams.get('before_id'),'r');
 assert.equal(calls[1].url,'/api/v1/no-show-reports/r/witness-eligibility');
 for(const call of calls){assert.equal(call.method,'GET');assert.equal(call.body,undefined);assert.equal(call.headers.Authorization,'Bearer mock-token');}
});

test('witness form requires explicit matching server context; roles or roster membership cannot grant permission',()=>{
 assert.equal(witnessCanSubmit({can_submit:true,game_id:'g',report_id:'r'},'g'),true);
 for(const context of [null,{role:'ADMINISTRATOR'},{is_member:true},{can_submit:'true',game_id:'g',report_id:'r'},{can_submit:true,game_id:'other',report_id:'r'},{can_submit:true,game_id:'g'}])assert.equal(witnessCanSubmit(context,'g'),false);
});

test('witness submission freezes observed text and sends only evidence command fields',async()=>{
 const values={statement:' Own observations ',evidence:' Private supporting text ',actor_id:'forbidden',participant_id:'forbidden'};
 const command=attendanceCommand('statement',values,'stable-witness-id');values.statement='Changed later';
 assert.deepEqual(command,{request_id:'stable-witness-id',statement:'Own observations',evidence:'Private supporting text'});
 assert.ok(Object.isFrozen(command));
 const {client,calls}=setup();await client.statement('r',command);
 assert.deepEqual(JSON.parse(calls[0].body),command);assert.equal(calls[0].method,'POST');
});
