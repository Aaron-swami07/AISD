import test from 'node:test';
import assert from 'node:assert/strict';
import {allowed,access,change,statistics,defaults,demoAdmin as admin} from '../src/admin.mjs';
import {seed,day,validateCreation,key} from '../src/lobbies.mjs';
const t=day(Date.now()),fresh=()=>({games:[],audit:[]});
test('student and coordinator cannot grant roles, administrator cannot self-edit',()=>{
 const db=fresh();const role={role:'Sports Coordinator',active:true};
 assert.throws(()=>change(db,'student',t,'user','u',role,'test'));
 assert.throws(()=>change(db,admin,t,'user',admin,role,'test'));
 change(db,admin,t,'user','u',role,'Staff assignment');
 assert.ok(allowed(db,'u','coordinator')&&!allowed(db,'u','admin'));
 assert.throws(()=>change(db,'u',t,'user','b',role,'test'));
 assert.equal(db.audit.length,1);assert.equal(db.audit[0].before.role,'Student');
 assert.equal(db.audit[0].after.role,role.role);
});
test('demo role and registration settings remain local to the sports preview',()=>{
 const db=fresh();
 change(db,admin,t,'user','preview-user',{role:'Sports Coordinator',active:false},'pause');
 assert.equal(access(db,'preview-user').active,false);
 change(db,admin,t,'config','',{...defaults,registration:false});
 assert.equal(db.settings.registration,false);
});

test('configuration stop new bookings but preserve active games',()=>{
 const db=fresh(),game=seed(day(t,1),0);db.games.push(game);
 change(db,admin,t,'config','',{...defaults,creation:false});
 assert.throws(()=>validateCreation(db,game,{id:'u'},t),/paused/);
 assert.equal(db.games.length,1);assert.equal(db.audit.length,1);
});
test('university totals exclude cancelled games, training and outside dates',()=>{
 const db=fresh(),g=seed(t,0);db.games=[g,{...g,training:true},{...g,cancelled:'Rain'},seed(day(t,5),2)];
 const s=statistics(db,t,'next');assert.equal(s.games.length,1);assert.equal(s.players,g.players.length);assert.equal(s.cancelled,1);assert.equal(s.total,g.size);
});
