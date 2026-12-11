import test from 'node:test';
import assert from 'node:assert/strict';
import {allowed,access,change,statistics,defaults,demoAdmin as admin} from '../src/admin.mjs';
import {seed,day,validateCreation,key} from '../src/lobbies.mjs';
import {authenticate,current,logout} from '../src/accounts.js';
const t=day(Date.now()),fresh=()=>({games:[],offline:[],audit:[]});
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
test('configuration and suspensions affect authentication and sessions',async()=>{
 const db=fresh(),data=new Map();
 globalThis.localStorage=globalThis.sessionStorage={getItem:k=>data.get(k),setItem:(k,v)=>data.set(k,v),removeItem:k=>data.delete(k)};
 const account={email:'test@example.test',name:'Test',password:'demo-value',sports:[]};
 const user=await authenticate(account,true);
 change(db,admin,t,'user',user.id,{role:'Student',active:false},'pause');data.set(key,JSON.stringify(db));
 assert.equal(current(),null);await assert.rejects(authenticate(account,false),/suspended/);
 change(db,admin,t,'user',user.id,{role:'Administrator',active:true},'restore');
 change(db,admin,t,'config','',{...defaults,registration:false});data.set(key,JSON.stringify(db));
 await assert.rejects(authenticate(account,true),/paused/);
 assert.ok(allowed(db,(await authenticate(account,false)).id,'admin'));logout();
});
test('venue closures and configuration stop new bookings but preserve active games',()=>{
 const db=fresh(),game=seed(day(t,1),0);db.games.push(game);
 assert.throws(()=>change(db,admin,t,'venue',game.venue,true,'maintenance'));
 const v='East Court 2';change(db,admin,t,'venue',v,true,'repairs');
 assert.throws(()=>validateCreation(db,{...game,venue:v},{id:'u'},t),/unavailable/);
 change(db,admin,t,'venue',v,false,'complete');
 change(db,admin,t,'config','',{...defaults,creation:false});
 assert.throws(()=>validateCreation(db,game,{id:'u'},t),/paused/);
 assert.equal(db.games.length,1);assert.equal(db.audit.length,3);
});
test('university totals exclude cancelled games, training and outside dates',()=>{
 const db=fresh(),g=seed(t,0);db.games=[g,{...g,training:true},{...g,cancelled:'Rain'},seed(day(t,5),2)];
 const s=statistics(db,t,'next');assert.equal(s.games.length,1);assert.equal(s.players,g.players.length);assert.equal(s.cancelled,1);assert.equal(s.total,g.size);
});
