import test from 'node:test';
import assert from 'node:assert/strict';
import {hour,day,create,act,manage,owner,joined,tick,live,waiting} from '../src/lobbies.mjs';
const now=+new Date(2026,11,11,12),start=day(now,1)+hour*10;
const [a,b,c,d,e]=['Ada','Ben','Cora','Dee','Em'].map(name=>({id:name,name}));
const input={sport:9,start,format:'Casual',size:4,venue:'Games Room 2',level:'All levels'};
function setup(n=3){
 const db={games:[],notes:[],read:{}},g=create(db,input,a,now);
 for(const p of [b,c,d].slice(0,n-1))act(db,g.id,p,'join',now);
 return {db,g,cmd:(user,action,t=now,to)=>manage(db,g.id,user,action,t,to?.id)};
}
test('direct transfer needs an existing player and acceptance, then revokes old privileges',()=>{
 const {g,cmd}=setup();assert.throws(()=>cmd(a,'offer',now,d));
 cmd(a,'offer',now,b);assert.ok(owner(g,a.id));assert.throws(()=>cmd(c,'accept'));
 cmd(b,'accept');assert.ok(owner(g,b.id)&&joined(g,a.id));assert.throws(()=>cmd(a,'cancel'));assert.equal(g.players.length,3);
 assert.match(g.history[0].text,/accepted/);
});
test('direct decline, withdrawal and timeout retain current host',()=>{
 const {g,cmd,db}=setup();cmd(a,'offer',now,b);cmd(b,'decline');cmd(a,'offer',now,c);
 cmd(a,'withdraw');cmd(a,'offer',now,b);tick(db,now+600000);
 assert.ok(!g.offer&&owner(g,a.id)&&!g.cancelled);
});
test('absence notifies all remaining players without assigning ownership, first wins',()=>{
 const {g,cmd,db}=setup();cmd(a,'absent');assert.ok(!owner(g,b.id));
 assert.deepEqual(db.notes[0].ids,[b.id,c.id]);
 cmd(c,'accept',now+599999);assert.throws(()=>cmd(b,'accept',now+599999));assert.ok(owner(g,c.id));
});
test('cap rejects direct and shared transfer while leaving other players eligible',()=>{
 const {g,cmd,db}=setup();
 for(const i of [1,2])create(db,{...input,start:start+hour*i},b,now);
 cmd(a,'offer',now,b);assert.throws(()=>cmd(b,'accept'),/two/);
 cmd(a,'absent');assert.throws(()=>cmd(b,'accept'),/two/);cmd(c,'accept');assert.ok(owner(g,c.id));
});
test('absent owner safety inside four hours, even after a two-player checkpoint',()=>{
 const {g,cmd,db}=setup(2);cmd(a,'absent',start-2*hour);
 tick(db,start-2*hour+1);assert.ok(g.recovery&&!g.cancelled);cmd(b,'accept',start-2*hour+2);assert.ok(owner(g,b.id));
});
test('timed-out recovery releases venue, rejects a late acceptance and records once',()=>{
 const {g,cmd,db}=setup();cmd(a,'absent');tick(db,now+599999);assert.ok(live(g,now));
 assert.throws(()=>cmd(c,'accept',now+600000));assert.ok(g.cancelled&&!g.penalty);
 const n=db.notes.length;tick(db,now+600001);assert.equal(db.notes.length,n);create(db,input,d,now+600001);
});
test('no successor closes immediately without a voluntary penalty',()=>{
 const {g,cmd}=setup(1);cmd(a,'absent');assert.ok(g.cancelled&&!g.penalty);assert.equal(g.players.length,0);
});
test('a seat and ownership become available separately',()=>{
 const {db,g,cmd}=setup(4);act(db,g.id,e,'wait',now);cmd(a,'absent');assert.ok(g.until&&g.recovery);
 act(db,g.id,e,'claim',now+100);assert.throws(()=>cmd(e,'accept',now+200));cmd(b,'accept',now+300);
 assert.ok(owner(g,b.id)&&!waiting(g,e.id)&&joined(g,e.id));
 assert.ok(g.history.every(e=>!e.text.includes('You')));
 assert.ok(g.history.some(e=>e.text.includes('Em joined the waitlist')));
 assert.ok(db.notes.some(n=>n.ids.includes(e.id)&&n.text.includes('You joined the waitlist')));
});
test('voluntary cancellation blocks the creator and allows another player to rebook',()=>{
 const {db,g,cmd}=setup(1);cmd(a,'cancel');assert.equal(g.penalty,'Normal');assert.throws(()=>create(db,input,a,now),/reclaim/);
 create(db,input,b,now+1);assert.throws(()=>cmd(a,'cancel'));
 const late=setup();late.cmd(a,'cancel',start-4*hour);assert.equal(late.g.penalty,'Double');
});
