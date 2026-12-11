import {hour,joined,owner,live,closeGame,sports,seed,day} from './lobbies.mjs';
export const staff='coordinator-demo';
const ensure=(ok,message)=>{if(!ok)throw Error(message)};
const text=v=>String(v||'').trim().slice(0,1200);
export const stage=(c,now)=>c.result||(c.reply||now>=c.deadline?'Review':'Awaiting response');
export const unread=(note,id,db)=>!note.seen?.includes(id)&&note.at>(db.read[id]??0);
export function read(db,id,key){
 if(!key){db.read[id]=Date.now();return}
 const n=db.notes.find(n=>n.key===key&&n.ids.includes(id));
 if(n&&!n.seen?.includes(id))(n.seen??=[]).push(id);
}
function send(db,g,ids,message,at,c){
 db.notes.unshift({key:crypto.randomUUID(),at,ids,text:sports[g.sport]+' · '+message,game:g.id,caseId:c?.id,category:'Attendance'});
}
function log(db,at,person,event,ref){
 (db.audit??=[]).unshift({at,person,event,ref});
}
export function attendance(db,game,uid,action,data,now){
 const g=db.games.find(v=>v.id===game);
 ensure(g&&!g.cancelled&&now>=g.start,'Attendance opens at the scheduled start.');
 ensure(joined(g,uid),'Only confirmed players can record attendance.');
 const player=g.players.find(p=>p.id===uid);
 const checked=g.checkins??={};
 if(action==='check'){
 ensure(!checked[uid],'You already checked in.');
 ensure(now<g.start+hour,'Check-in closed at the end of the game.');
 checked[uid]=now;log(db,now,uid,'Checked in',game);return;
 }
 const target=g.players.find(p=>p.id===data.target);
 ensure(target&&target.id!==uid,'Choose another confirmed player.');
 ensure(checked[uid]||(owner(g,uid)&&action==='report'),'Check in before reporting or adding evidence.');
 const existing=db.cases.find(c=>c.game===game&&c.target===target.id);
 const statement=text(data.statement);
 ensure(statement,'Describe what you observed.');
 if(action==='report'){
 ensure(!existing,'There is already a report for this player.');
 ensure(!checked[target.id],'This player has checked in.');
 const c={id:crypto.randomUUID(),game,target:target.id,reporter:uid,statement,evidence:text(data.evidence),at:now,deadline:now+24*hour,witnesses:[]};
 db.cases.unshift(c);log(db,now,uid,'No-show reported',c.id);
 send(db,g,[c.target],'You were reported absent. You have 24 hours to respond.',now,c);
 send(db,g,[uid],'Report submitted for '+target.name+'. No penalty applied.',now,c);
 }else{
 ensure(action==='witness'&&existing&&!existing.result,'This report is unavailable.');
 ensure(uid!==existing.reporter&&!existing.witnesses.some(w=>w.id===uid),'You already contributed to this case.');
 existing.witnesses.push({id:uid,name:player.name,statement,at:now});log(db,now,uid,'Statement added',existing.id);
 send(db,g,[staff],'A player added a statement.',now,existing);
 }
}
export function reply(db,id,uid,statement,evidence,now){
 const c=db.cases.find(c=>c.id===id);
 ensure(c&&uid===c.target,'Only the reported student can respond.');
 ensure(!c.result&&!c.reply&&now<c.deadline,'The response window is closed.');
 ensure(text(statement),'Enter your explanation.');
 c.reply={statement:text(statement),evidence:text(evidence),at:now};
 const g=db.games.find(g=>g.id===c.game);
 log(db,now,uid,'Dispute submitted',id);
 send(db,g,[staff],'A disputed absence is ready for review.',now,c);
 send(db,g,[uid],'Your response was sent to the sports coordinator.',now,c);
}
export function decide(db,id,role,result,reason,now){
 ensure(role===staff,'Coordinator review required.');
 const c=db.cases.find(c=>c.id===id);
 ensure(c&&stage(c,now)==='Review','This case is not ready for review.');
 ensure(['Dismissed','Confirmed'].includes(result)&&text(reason),'Choose an outcome and explain the decision.');
 const g=db.games.find(g=>g.id===c.game);
 Object.assign(c,{result,reason:text(reason),resolved:now,reviewer:role});
 if(result==='Confirmed')(db.reliability??=[]).push({id:c.target,caseId:id,at:now,type:'Confirmed absence'});
 log(db,now,role,result,id);
 send(db,g,[c.target,c.reporter],'No-show review completed. Outcome: '+result+'.',now,c);
}
export function cancelBooking(db,id,role,reason,now){
 ensure(role===staff,'Only a coordinator can cancel for operational reasons.');
 const g=db.games.find(g=>g.id===id);
 ensure(g&&live(g,now),'This booking has already closed.');
 ensure(text(reason),'Give a cancellation reason.');
 g.operational=true;g.penalty=null;
 closeGame(db,g,'Coordinator cancellation: '+text(reason)+'. No host penalty.',now);
 log(db,now,role,g.cancelled,id);
}
export function setupReview(db,now){
 db.cases??=[];db.audit??=[];db.offline??=[];db.events??=[];db.stock??=[{name:'Training bibs',total:24,out:6},{name:'Basketballs',total:12,out:3},{name:'Badminton rackets',total:16,out:4}];
 if(!db.reviewSample){
 db.reviewSample=true;
 const t=now-2*hour;
 for(const i of [0,1]){
 const g={...seed(day(t),i?6:0),id:'practice-'+i,training:true,start:t-i*hour,started:true,checked:true,closed:true,venue:'Practice court '+(i+1),min:4,size:6};
 g.players=[{id:'demo-0',name:'Asha Shah'},{id:'demo-1',name:'Sam Roy'},{id:'demo-2',name:'Ira Rao'},{id:'demo-3',name:'Kabir Das'},{id:'demo-4',name:'Tara Sen'},i?{id:'demo-5',name:'Dev Jain'}:{id:'guest',name:'Guest player'}];
 g.creator=g.players[0].id;g.checkins={'demo-0':g.start,'demo-1':g.start+60000,'demo-2':g.start+300000};
 db.games.push(g);
 const target=g.players.at(-1).id;
 attendance(db,g.id,'demo-1','report',{target,statement:'I did not see this player when we checked the roster at the start.',evidence:'The check-in list had three names.'},g.start+600000);
 if(i){
 attendance(db,g.id,'demo-2','witness',{target,statement:'I saw Dev join after warm-up.'},g.start+1800000);
 reply(db,db.cases[0].id,target,'I arrived late and played the second set.','Ira was on my team.',g.start+2700000);
 }
 }
 }
 for(const n of db.notes)n.key??=crypto.randomUUID();
 return db;
}
