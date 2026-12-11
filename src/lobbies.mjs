export const hour=3600000, cutoff=4*hour;
export const sports=['Basketball','Tennis','Football','Swimming','Cricket','Badminton','Volleyball','Table Tennis','Athletics','Carrom'];
export const venues=['East Court','Clay Court','North Field','Aquatic Centre','Cricket Oval','Indoor Hall','West Court','Student Centre','Athletics Track','Games Room'];
// Initial campus choices. A format has a minimum and one or more target sizes.
export const formats=[
 [['Half court',4,6],['Full court',6,8,10]],
 [['Singles',2,2],['Doubles',4,4]],
 [['Small-sided',6,8,10],['Seven-a-side',10,14]],
 [['Lane practice',2,4,6]], [['Short format',8,10,12],['Full teams',14,22]],
 [['Doubles',4,4],['Singles',2,2]], [['Indoor',6,8,10,12]],
 [['Singles',2,2],['Doubles',4,4]], [['Track training',2,4,6,8]], [['Casual',2,2,3,4]]
];
export const levels=['All levels','Beginner','Intermediate','Advanced'];
export const day=(time,n=0)=>{let d=new Date(time);d.setHours(0,0,0,0);d.setDate(d.getDate()+n);return +d};
export const dates=t=>Array.from({length:5},(_,n)=>day(t,n));
export const clock=t=>new Date(t).toLocaleTimeString('en-US',{hour:'numeric',minute:'2-digit'});
export const short=t=>new Date(t).toLocaleDateString('en-GB',{day:'numeric',month:'short'});
export const when=(t,now)=>day(t)===day(now)?'Today':day(t)===day(now,1)?'Tomorrow':short(t);
const hosts=['Maya Rao','Rohan Das','Aarav Singh','Anika Roy','Ishaan Shah','Diya Nair','Kabir Jain','Neha Patel','Dev Kumar','Sara Ali','Arjun Sen','Zoya Khan','Priya Menon','Ryan Paul','Aditi Joshi','Amir Khan','Mira Roy','Sam Thomas','Aisha S','Vikram R','Tara Sen','Aman Raj'];
export const key='unisport-campus-v2';
export const count=g=>g.players.length;
export const owner=(g,id)=>!g.recovery&&g.players[0]?.id===id;
export const joined=(g,id)=>g.players.some(p=>p.id===id);
export const waiting=(g,id)=>g.wait.some(p=>p.id===id);
export const mine=(g,id)=>joined(g,id)||waiting(g,id);
export const live=(g,now)=>!g.cancelled&&g.start+hour>now;
export const overlap=(a,b)=>Math.abs(a-b)<hour;
export const clashes=(games,g,id,now)=>games.find(o=>o.id!==g.id&&live(o,now)&&mine(o,id)&&overlap(o.start,g.start));
export const title=g=>sports[g.sport]+' · '+g.venue;
export function seed(startDay,sport){
 const k=Math.floor(startDay/86400000)+sport, f=formats[sport][0],size=f.at(-1);
 const start=startDay+[18,17,19,7,16,18,20,12,8,15][sport]*hour+(sport===5?hour/2:0);
 const total=k%4===0||sport===7?size:Math.max(f[1]-Number(k%5===0),size-(k%3+1));
 const players=Array.from({length:total},(_,i)=>({id:'sample-'+k+'-'+i,name:hosts[(i+k)%hosts.length]}));
 return {id:startDay+'-'+sport,sport,format:f[0],min:f[1],size,venue:venues[sport]+' 1',start,level:levels[(k%5)%3],players,wait:[],left:[]};
}
function notify(db,g,message,people=[...g.players,...g.wait],at=Date.now(),event=message){
 if(event)(g.history??=[]).unshift({at,text:event});
 const ids=people.filter(p=>!p.id.startsWith('sample-')).map(p=>p.id);
 if(ids.length)db.notes.unshift({at,ids,text:sports[g.sport]+' · '+message,game:g.id});
}
const windowMs=600000;
export const hosted=(db,id,now)=>db.games.filter(g=>live(g,now)&&owner(g,id)).length;
export function closeGame(db,g,why,now){
 g.cancelled=why;g.cancelledAt=now;
 notify(db,g,why,undefined,now);
 g.wait=[];g.until=0;g.offer=null;g.recovery=null;
}
function release(db,g,now){
 if(g.wait.length&&!g.until&&g.start>now){
 g.until=Math.min(now+windowMs,g.start);
 notify(db,g,'Seat open. Claim by '+clock(g.until)+'. First eligible player wins.',g.wait,now);
 }
}
export function manage(db,id,user,action,now,target){
 tick(db,now);
 const g=db.games.find(x=>x.id===id),uid=user.id;
 if(!g||!live(g,now))throw Error('This game has closed.');
 const current=g.players.find(p=>p.id===uid);
 if(!current)throw Error('Only a player in this game can manage ownership.');
 const host=owner(g,uid);
 if(action==='accept'||action==='decline'){
 const direct=g.offer?.to===uid, shared=g.recovery?.eligible.includes(uid);
 if(!direct&&!shared)throw Error('This offer is no longer available.');
 if(action==='decline'){
 if(!direct)throw Error('Only direct offers can be declined.');
 g.offer=null;notify(db,g,current.name+' declined ownership.',g.players,now);return;
 }
 if(hosted(db,uid,now)>=2)throw Error('You already host two active games. This offer remains open.');
 g.players=[current,...g.players.filter(p=>p.id!==uid)];
 g.offer=null;g.recovery=null;
 notify(db,g,current.name+' accepted ownership.',undefined,now);return;
 }
 if(!host)throw Error('Only the current host can do that.');
 if(action==='offer'){
 const candidate=g.players.find(p=>p.id===target&&p.id!==uid);
 if(!candidate||g.offer)throw Error('Choose another current player and resolve any existing offer.');
 g.offer={to:target,until:Math.min(now+windowMs,g.start+hour)};
 notify(db,g,current.name+' offered ownership to '+candidate.name+'.',[candidate,current],now);
 }else if(action==='withdraw'){
 if(!g.offer)throw Error('No pending offer.');
 g.offer=null;notify(db,g,'The host withdrew the ownership offer.',g.players,now);
 }else if(action==='absent'){
 g.creator??=uid;
 g.offer=null;g.players=g.players.filter(p=>p.id!==uid);g.left.push(uid);
 notify(db,g,current.name+' became unavailable.',[current,...g.players],now);
 if(!g.players.length){closeGame(db,g,'Closed because no players remained after the host left.',now);return}
 g.recovery={eligible:g.players.map(p=>p.id),until:Math.min(now+windowMs,g.start+hour)};
 notify(db,g,'Host needed. First eligible player to accept by '+clock(g.recovery.until)+' takes over.',g.players,now);
 release(db,g,now);
 }else if(action==='cancel'){
 if(g.start<=now)throw Error('This game has already started.');
 g.creator??=uid;g.cancelledBy=uid;g.penalty=g.start-now<=cutoff?'Double':'Normal';
 g.rebookUntil=Math.min(g.start,now+2*hour);
 closeGame(db,g,'Cancelled by '+current.name+'. '+g.penalty+' host penalty.',now);
 }else throw Error('Unknown management action.');
}
export function tick(db,now){
 for(const g of db.games){
 if(g.history&&!g.sharedLog){
 g.history=g.history.filter(e=>!e.text.startsWith('Seat claimed. You')).map(e=>({...e,text:e.text.replace(/^You created a lobby/,'Lobby created').replace(/^You (joined|left) the waitlist/,'A player $1 the waitlist').replace('Your waitlist entry was removed.','Remaining entries expired.')}));
 g.sharedLog=true;
 }
 if(g.cancelled||g.closed)continue;
 g.creator??=g.players[0]?.id;
 if(g.recovery&&now>=g.recovery.until){
 closeGame(db,g,'Closed because no eligible player accepted ownership in time.',g.recovery.until);continue;
 }
 if(g.offer&&now>=g.offer.until){
 notify(db,g,'Ownership offer expired. The host is unchanged.',g.players,g.offer.until);g.offer=null;
 }
 if(!g.checked&&g.start-now<=cutoff){
 g.checked=true;
 if(count(g)<g.min){closeGame(db,g,'Minimum not reached. Game cancelled without penalty.',g.start-cutoff);continue}
 }
 if(g.start<=now&&!g.started){
 g.started=true;notify(db,g,'Joining has closed. The game has started.',undefined,now);g.wait=[];g.until=0;
 }
 if(g.start+hour<=now){g.closed=true;notify(db,g,'Game finished.',g.players,now)}
 if(g.until&&now>=g.until){notify(db,g,'Claim window expired. Your waitlist entry was removed.',g.wait,g.until,'Seat claim window closed. Remaining waitlist entries expired.');g.until=0;g.wait=[]}
 }
 return db;
}
export function prepare(db,now){
 db=db||{games:[],notes:[],read:{}};
 const start=day(now);
 if(db.date!==start){
 db.games=db.games.filter(g=>g.start>=day(start,-7)||db.cases?.some(c=>c.game===g.id)||g.training);
 const ids=new Set(db.games.map(g=>g.id));
 for(const date of dates(now))for(let i=0;i<sports.length;i++){
 const g=seed(date,i);if(!ids.has(g.id)&&g.start>now&&!db.offline?.includes(g.venue))db.games.push(g)
 }
 db.date=start;
 }
 return tick(db,now)
}
export function reason(g,db,id,now){
 if(!g||g.cancelled||g.start<=now)return 'Joining is closed.';
 if(joined(g,id))return 'You’re already playing.';
 if(g.left.includes(id))return 'You left this game and cannot rejoin.';
 const other=clashes(db.games,g,id,now);
 if(other)return 'Overlaps with '+sports[other.sport]+' at '+clock(other.start)+'.';
 if(g.until&&!waiting(g,id))return 'Waitlisted players have priority for this seat.';
 return '';
}
export function act(db,id,user,action,now){
 tick(db,now);
 const g=db.games.find(g=>g.id===id),uid=user.id;
 const check=(ok,msg)=>{if(!ok)throw Error(msg)};
 check(g&&!g.cancelled&&g.start>now,'This lobby is closed.');
 if(action==='unwait'){
 check(waiting(g,uid),'You’re no longer on this waitlist.');
 g.wait=g.wait.filter(p=>p.id!==uid);if(!g.wait.length)g.until=0;
 notify(db,g,'You left the waitlist.',[user],now,user.name+' left the waitlist.');return;
 }
 if(action==='leave'){
 check(joined(g,uid)&&!owner(g,uid),'Only a visiting player can leave.');
 check(g.start-now>cutoff,'Leaving is locked four hours before the game.');
 g.players=g.players.filter(p=>p.id!==uid);g.left.push(uid);
 if(g.offer?.to===uid){g.offer=null;notify(db,g,'Ownership offer ended because the selected player left.',g.players,now)}
 notify(db,g,user.name+' left the game.',[user,...g.players],now);
 if(!g.players.length){closeGame(db,g,'Closed because no players remained.',now);return}
 release(db,g,now);
 return;
 }
 const why=reason(g,db,uid,now);check(!why,why);
 const player={id:uid,name:user.name};
 if(action==='wait'){
 check(count(g)===g.size&&!waiting(g,uid),'Availability changed. Check the lobby again.');
 g.wait.push(player);notify(db,g,'You joined the waitlist.',[player],now,user.name+' joined the waitlist.');return;
 }
 check(count(g)<g.size,'This game is full.');
 check(!g.until||action==='claim'&&waiting(g,uid),'A claim window is active.');
 check(action!=='claim'||g.until&&waiting(g,uid),'This offer is no longer available.');
 g.wait=g.wait.filter(p=>p.id!==uid);g.players.push(player);
 notify(db,g,user.name+(action==='claim'?' claimed a seat.':' joined.')+(count(g)===g.size?' Lobby full.':''),g.players,now);
 if(count(g)===g.size){if(g.wait.length)notify(db,g,'Seat claimed. You’re still on the waitlist.',g.wait,now,null);g.until=0}
 if(!g.wait.length)g.until=0;
}
export function validateCreation(db,input,user,now){
 if(db.settings?.creation===false)throw Error('New lobby creation is paused by campus administration.');
 if(db.offline?.includes(input.venue))throw Error('This venue is currently unavailable.');
 const {sport,format,venue,start,size,level}=input,config=formats[sport]?.find(f=>f[0]===format);
 if(!config||!config.slice(2).includes(size)||!venue||!levels.includes(level))throw Error('Check the game format and target.');
 if(!(start>now&&start<day(now,5)))throw Error('Pick a future time within the five-day window.');
 if(db.games.some(g=>g.cancelledBy&&g.venue===venue&&overlap(start,g.start)&&(g.creator===user.id||g.cancelledBy===user.id)))throw Error('You cannot reclaim this cancelled venue slot.');
 if(start-now<=cutoff&&config[1]>1)throw Error('The minimum-player checkpoint has passed. Choose a later game so players can join.');
 const open=db.games.filter(g=>live(g,now));
 if(open.filter(g=>owner(g,user.id)).length>=2)throw Error('You can host up to two active games.');
 if(open.some(g=>g.venue===venue&&overlap(g.start,start)))throw Error('This venue is booked during that time.');
 if(clashes(open,input,user.id,now))throw Error('This overlaps with a game or waitlist on your schedule.');
 return config[1];
}
export function create(db,input,user,now){
 tick(db,now);
 const min=validateCreation(db,input,user,now);
 const {sport,format,venue,start,size,level}=input;
 const g={id:crypto.randomUUID(),sport,format,venue,start,size,level,min,creator:user.id,players:[{name:user.name,id:user.id}],wait:[],left:[]};
 db.games.push(g);notify(db,g,'You created a lobby at '+venue+'.',g.players,now,user.name+' created this lobby.');return g;
}
