import test from 'node:test';
import assert from 'node:assert/strict';
import {hour,day,create,act,prepare,seed,tick,waiting,joined,reason,formats} from '../src/lobbies.mjs';
const now=+new Date(2026,11,11,12),tomorrow=day(now,1);
const user={id:'u',name:'Test'},other={id:'v',name:'Other'},third={id:'w',name:'Third'};
const fixture=()=>({games:[],notes:[],read:{}});
const input={sport:1,start:tomorrow+hour*10,format:'Singles',size:2,venue:'Clay Court 2',level:'All levels'};
test('five-day horizon, capacity configuration and creator included once',()=>{
 const db=fixture();assert.throws(()=>create(db,{...input,start:day(now,5)},user,now));
 assert.throws(()=>create(db,{...input,size:5},user,now));
 assert.throws(()=>create(db,{...input,start:now-1},user,now));
 const g=create(db,input,user,now);assert.equal(g.players.length,1);assert.equal(g.players[0].id,user.id);
 assert.throws(()=>act(db,g.id,user,'join',now));assert.equal(formats[9][0].slice(2).join(), '2,3,4');
});
test('venue overlap, independent courts, two hosts limit, back-to-back play',()=>{
 const db=fixture();create(db,input,user,now);
 assert.throws(()=>create(db,{...input,start:input.start+hour/2},other,now),/venue/);
 create(db,{...input,venue:'Clay Court 3'},other,now);
 create(db,{...input,start:input.start+hour},user,now);
 assert.throws(()=>create(db,{...input,start:input.start+2*hour},user,now),/two active/);
});
test('instant join, no overfill, overlapping waitlist blocked, leave and no rejoin',()=>{
 const db=fixture(),a=create(db,input,user,now),b=create(db,{...input,venue:'Court B'},third,now);
 act(db,a.id,other,'join',now);assert.throws(()=>act(db,a.id,{id:'free',name:'Free'},'join',now),/full/);
 assert.match(reason(b,db,other.id,now),/Overlaps/);
 act(db,a.id,other,'leave',now);assert.throws(()=>act(db,a.id,other,'join',now),/cannot rejoin/);
 assert.throws(()=>act(db,a.id,third,'wait',now+1),/Overlaps/)
});
test('exact readiness cutoff and automatic closure',()=>{
 const db=fixture(),g=create(db,input,user,now);
 tick(db,g.start-4*hour-1);assert.ok(!g.cancelled);
 tick(db,g.start-4*hour);assert.ok(g.cancelled);
 const b=create(fixture(),input,user,now),db2={...fixture(),games:[b]};
 act(db2,b.id,other,'join',now);assert.throws(()=>act(db2,b.id,other,'leave',b.start-4*hour),/locked/);
 assert.throws(()=>act(db2,b.id,third,'wait',b.start),/closed/);
 tick(db2,b.start+hour);assert.ok(b.closed);
});
function offer(){
 const db=fixture(),g=create(db,input,user,now);
 act(db,g.id,other,'join',now);act(db,g.id,third,'wait',now);
 const last={name:'Last',id:'l'};act(db,g.id,last,'wait',now);
 assert.throws(()=>create(db,{...input,venue:'Court C'},last,now),/overlaps/);
 act(db,g.id,other,'leave',now);return {db,g,last}
}
test('shared seat, first eligible claim wins',()=>{
 const {db,g,last}=offer();assert.equal(g.until,now+600000);
 act(db,g.id,last,'claim',now+1);assert.ok(joined(g,last.id));assert.ok(waiting(g,third.id));
 assert.throws(()=>act(db,g.id,third,'claim',now+2));assert.equal(g.players.length,2)
});
test('expiry removes remaining waitlist and reopens seats',()=>{
 const {db,g,last}=offer();tick(db,now+599999);assert.equal(g.wait.length,2);
 tick(db,now+600000);assert.equal(g.wait.length,0);act(db,g.id,last,'join',now+600001);
});
test('waitlist removal and rolling demo schedule',()=>{
 const {db,g,last}=offer();act(db,g.id,last,'unwait',now);assert.ok(!waiting(g,last.id));
 const store=prepare(null,now);const n=store.games.length;prepare(store,now);assert.equal(n,store.games.length);
 assert.ok(store.games.every(g=>g.start>now&&g.start<day(now,5)));
});

