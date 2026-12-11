import test from 'node:test';
import assert from 'node:assert/strict';
import {seed,hour,live} from '../src/lobbies.mjs';
import {staff,attendance,reply,decide,stage,cancelBooking,setupReview,read,unread} from '../src/review.mjs';
const now=Date.now();
function setup(){
 const g=seed(now,0);g.start=now;g.players=['host','player','target','witness'].map(id=>({id,name:id}));
 const db={games:[g],cases:[],notes:[],audit:[],read:{}};
 const act=(id,action,target,t=now)=>attendance(db,g.id,id,action,{target,statement:'Observed at the venue'},t);
 return {db,g,act}
}
test('only confirmed students can check in, only after start and during game',()=>{
 const {g,act}=setup();assert.throws(()=>act('guest','check'));assert.throws(()=>act('player','check',null,now-1));
 act('player','check');assert.equal(g.checkins.player,now);assert.throws(()=>act('player','check'));assert.throws(()=>act('host','check',null,now+hour));
});
test('attending player can report the owner, others can corroborate once',()=>{
 const {db,act}=setup();assert.throws(()=>act('player','report','host'));act('player','check');act('player','report','host');
 assert.throws(()=>act('player','report','host'));assert.throws(()=>act('host','report','player'));assert.throws(()=>act('witness','witness','host'));
 act('witness','check');act('witness','witness','host');assert.throws(()=>act('witness','witness','host'));assert.equal(db.cases[0].witnesses.length,1);
 assert.ok(db.notes.some(n=>n.ids.includes('host')));assert.ok(!db.reliability);
});
test('student response and coordinator-only review, single final decision',()=>{
 const {db,act}=setup();act('host','report','target');const c=db.cases[0];
 assert.throws(()=>reply(db,c.id,'player','test','',now));
 reply(db,c.id,'target','I attended','witness',now+24*hour-1);
 assert.equal(stage(c,now+24*hour),'Review');assert.ok(db.notes.some(n=>n.ids.includes(staff)));
 assert.throws(()=>decide(db,c.id,'host','Confirmed','test',now+24*hour));
 decide(db,c.id,staff,'Dismissed','Attendance verified',now+24*hour);
 assert.throws(()=>decide(db,c.id,staff,'Confirmed','again',now+24*hour));
 assert.ok(!db.reliability);assert.equal(db.audit.at(0).event,'Dismissed')
});
test('24 hours exactly closes disputes without automatically penalizing',()=>{
 const {db,act}=setup();act('host','report','target');const c=db.cases[0];
 assert.throws(()=>decide(db,c.id,staff,'Confirmed','review',now));
 assert.throws(()=>reply(db,c.id,'target','response','',now+24*hour));
 assert.equal(stage(c,c.deadline),'Review');assert.ok(!db.reliability);
 decide(db,c.id,staff,'Confirmed','Records verified',c.deadline);
 assert.equal(db.reliability.length,1);
});
test('operational cancellation releases the venue and notifies players and waitlist',()=>{
 const {db,g}=setup();g.wait=[{id:'waiting'}];assert.throws(()=>cancelBooking(db,g.id,'host','storm',now));
 assert.throws(()=>cancelBooking(db,g.id,staff,' ',now));cancelBooking(db,g.id,staff,'storm',now);
 assert.equal(g.penalty,null);assert.ok(!live(g,now));assert.equal(g.wait.length,0);assert.equal(db.notes[0].ids.length,5);
 assert.throws(()=>cancelBooking(db,g.id,staff,'storm',now));
});
test('demo fixtures and per-student read status persist',()=>{
 const db=setupReview({games:[],notes:[],read:{}},now);setupReview(db,now);assert.equal(db.cases.length,2);
 const n=db.notes.find(n=>n.ids.includes('guest'));assert.ok(unread(n,'guest',db));read(db,'guest',n.key);assert.ok(!unread(n,'guest',db))
});
