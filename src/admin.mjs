import {key,day,live,sports,venues} from './lobbies.mjs';
export const roles=['Student','Sports Coordinator','Administrator'];
export const permissions={
 Student:'Play, host games and manage a personal profile.',
 'Sports Coordinator':'Manage bookings, equipment, attendance, disputes and tournaments.',
 Administrator:'Manage accounts, facilities and settings. Review analytics and audit logs.'
};
export const defaults={campus:'University campus',notice:'',registration:true,creation:true};
export const demoAdmin='admin-demo';
export function localDB(){try{return JSON.parse(localStorage.getItem(key))||{}}catch{return {}}}
export function access(db,id){return db.access?.[id]||{role:id===demoAdmin?'Administrator':'Student',active:true}}
export function directory(db){
 let rows=[];try{rows=JSON.parse(localStorage.getItem('unisport-students-v1'))||[]}catch{}
 return rows.map(({id,name,email})=>({id,name,email,...access(db,id)}));
}
export function allowed(db,id,page){
 const a=access(db,id);
 return a.active&&(page==='admin'?a.role==='Administrator':page==='coordinator'?a.role==='Sports Coordinator':true)
}
function record(db,actor,at,event,ref,before,after,reason){
 (db.audit??=[]).unshift({person:actor,at,event,ref,before,after,reason,source:'Administration'});
}
export function change(db,actor,at,kind,ref,next,reason=''){
 if(!allowed(db,actor,'admin'))throw Error('Administrator access required.');
 const why=reason.trim();
 if(kind==='user'){
 if(actor===ref||ref===demoAdmin)throw Error('You cannot change your own access.');
 if(!roles.includes(next.role)||typeof next.active!=='boolean'||!why)throw Error('Choose a role and explain the access change.');
 const before=access(db,ref);
 if(before.role===next.role&&before.active===next.active)throw Error('Choose a different role or status first.');
 const after={role:next.role,active:next.active};
 (db.access??={})[ref]=after;
 record(db,actor,at,'User access changed',ref,before,after,why);
 }else if(kind==='config'){
 const after={campus:next.campus.trim(),notice:next.notice.trim(),registration:next.registration,creation:next.creation};
 if(!after.campus||after.campus.length>80||after.notice.length>240||typeof after.registration!=='boolean'||typeof after.creation!=='boolean')throw Error('Check campus name and settings.');
 const before=db.settings||defaults;
 if(JSON.stringify(before)===JSON.stringify(after))throw Error('No settings have changed.');
 db.settings=after;record(db,actor,at,'Configuration saved','Campus settings',before,after,why);
 }else if(kind==='venue'){
 if(!venues.some(v=>[1,2,3].some(i=>v+' '+i===ref)))throw Error('Unknown venue.');
 if(db.games.some(g=>g.venue===ref&&live(g,at)))throw Error('Resolve active bookings before closing this venue.');
 const off=db.offline.includes(ref);
 if(off===next)throw Error('Venue status already changed.');
 if(next&&!why)throw Error('Enter the reason for closure.');
 db.offline=next?[...db.offline,ref]:db.offline.filter(v=>v!==ref);
 record(db,actor,at,next?'Venue closed':'Venue reopened',ref,off?'Closed':'Open',next?'Closed':'Open',why);
 }else throw Error('Unknown change.');
}
export function statistics(db,now,period){
 const first=day(now,period==='past'?-6:0),end=day(now,period==='next'?5:1);
 const all=db.games.filter(g=>!g.training&&g.start>=first&&g.start<end);
 const games=all.filter(g=>!g.cancelled);
 const total=games.reduce((n,g)=>n+g.size,0),players=games.reduce((n,g)=>n+g.players.length,0);
 const started=games.filter(g=>g.start<=now);
 return {games,players,total,cancelled:all.length-games.length,waiting:games.reduce((n,g)=>n+g.wait.length,0),
 checked:started.reduce((n,g)=>n+Object.keys(g.checkins||{}).length,0),
 expected:started.reduce((n,g)=>n+g.players.length,0),
 bySport:sports.map((name,i)=>({name,i,n:games.filter(g=>g.sport===i).length})).sort((a,b)=>b.n-a.n)};
}
