import {Attendance} from './operations.jsx';
import React,{useState} from 'react';
import {Link} from 'react-router-dom';
import {hour,cutoff,sports,venues,formats,levels,day,dates,clock,short,when,count,owner,joined,waiting,live,reason,act,create,validateCreation,hosted,manage,overlap} from './lobbies.mjs';
import './lobbyPages.css';

const initials=name=>name.trim().split(/\s+/).slice(0,2).map(x=>x[0]).join('').toUpperCase();
const duration=(end,now)=>{const s=Math.max(0,Math.ceil((end-now)/1000));return Math.floor(s/60)+':'+String(s%60).padStart(2,'0')};
function Back({back,I}){
 return <Link className="backLink" to={back}><I n="prev" s={17}/>{back.startsWith('/admin')?'Administrator':back.startsWith('/coordinator')?'Coordinator':back.startsWith('/notifications')?'Notifications':back.startsWith('/games')?'My games':back.startsWith('/dashboard')?'Dashboard':'Lobbies'}</Link>
}
function Visual({g,Picture,I,tag,now}){
 return <div className="lobbyPhoto" key={g.sport}><Picture sport={g.sport}/><div className="film"/>
 <span className="frost"><i className="orange"/>{tag}</span>
 <div><div className="sportTitle">{sports[g.sport]}</div><div className="photoMeta">{g.format} <span>·</span> {g.level}</div></div></div>
}
function Summary({g,I,now}){
 return <div className="eventLines">
 <span><I n="calendar"/>{when(g.start,now)}{day(g.start)<=day(now,1)?', '+short(g.start):''}</span>
 <span><I n="clock"/>{clock(g.start)} – {clock(g.start+hour)}</span>
 <span><I n="pin"/>{g.venue}</span></div>
}
function Meter({g}){
 return <div className="capacity"><div className="line"><strong>{count(g)} / {g.size} players</strong><span>Minimum {g.min}</span></div>
 <div className="segments" aria-hidden="true">{Array.from({length:g.size},(_,i)=><i key={i} className={i<count(g)?'filled':''}/>)}</div></div>
}
function Select({text,items,value,set}){
 return <label className="pick">{text}<select value={value} onChange={e=>set(e.target.value)}>{items.map(([v,t])=><option key={v} value={v}>{t}</option>)}</select></label>
}
export function CreatePage({db,who,now,commit,error,fail,back,Picture,I,initial,dateParam}){
 const [sport,S]=useState(initial),[index,F]=useState(0),[court,C]=useState(2),[target,T]=useState(null),[date,D]=useState(dates(now).includes(dateParam)?dateParam:day(now,1)),[time,H]=useState('17:00'),[level,L]=useState(levels[0]);
 const [review,R]=useState(false),[busy,B]=useState(false);
 const f=formats[sport][index],size=target??f.at(-1),[h,m]=time.split(':').map(Number),start=time?date+(60*h+m)*60000:date;
 const input={sport,format:f[0],venue:venues[sport]+' '+court,start,size,level};
 const draft={...input,players:[who],min:f[1]};
 let issue='';
 try{validateCreation(db,input,who,now)}catch(e){issue=e.message}
 const advance=async e=>{
 e.preventDefault();if(issue||busy||!time)return;
 if(!review){R(true);window.scrollTo(0,0);return}
 B(true);await commit((next,t)=>create(next,input,who,t),'Lobby created');B(false);
 };
 const rows=[['Sport',sports[sport]],['Format',f[0]],['Skill level',level],['Venue',input.venue],['Starts',short(start)+' · '+clock(start)],['Target',size+' players including you']];
 return <div className="lobbyPage">
 <Back {...{back,I}}/>
 <div className="pageHead"><div><h1>{review?'Review lobby':'Create lobby'}<em>.</em></h1><div className="subhead">{review?'Check the details before inviting players.':'Choose your sport, venue and time.'}</div></div>
 <div className="stage"><span className="on"/><span className={review?'on':''}/>{review?'02':'01'} / 02</div></div>
 <form className="buildGrid" onSubmit={advance} onChange={()=>fail('')}>
 <section className="glassPanel formBlock">
 {review?<><h2>Game details</h2><dl className="reviewList">{rows.map(([k,v])=><div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
 <p>After creation, the sport, format, venue, time and target are fixed. Changing them requires cancelling this lobby and creating a new one.</p>
 <button className="outline" type="button" onClick={()=>{R(false);fail('')}}>Edit details</button></>:<>
 <h2>Game setup</h2>
 <div className="fieldSet"><Select text="Sport" items={sports.map((s,i)=>[i,s])} value={sport} set={v=>{S(+v);F(0);T(null)}}/>
 <Select text="Format" items={formats[sport].map(([s],i)=>[i,s])} value={index} set={v=>{F(+v);T(null)}}/>
 <Select text="Skill level" items={levels.map(s=>[s,s])} value={level} set={L}/>
 <Select text="Target players" items={f.slice(2).map(n=>[n,n+' players'])} value={size} set={v=>T(+v)}/></div>
 <div className="ruleLine"/><h2>When and where</h2>
 <div className="week datePick">{dates(now).map(d=><button key={d} type="button" aria-pressed={date===d} onClick={()=>{D(d);fail('')}}><small>{d===day(now)?'Today':new Date(d).toLocaleDateString('en-GB',{weekday:'short'})}</small>{short(d)}</button>)}</div>
 <div className="fieldSet"><label className="pick">Start time<input required type="time" value={time} onChange={e=>H(e.target.value)}/></label>
 <Select text="Venue" value={court} set={v=>C(+v)} items={[1,2,3].map(n=>{const v=venues[sport]+' '+n;return [n,v+(db.games.some(o=>live(o,now)&&o.venue===v&&overlap(start,o.start))?' · Booked':'')]})}/></div>
 <p>Each game lasts one hour. You’ll join automatically as host.</p>
 </>}
 </section>
 <aside className="glassPanel sidePanel">
 <Visual {...{Picture,I,now}} g={draft} tag={review?'Ready to review':'Live preview'}/>
 <div className="panelPad"><Summary {...{I,now}} g={draft}/><Meter g={draft}/>
 <p>Reach {f[1]} players by {short(start-cutoff)} at {clock(start-cutoff)} or the lobby closes without penalty.</p>
 {(issue||error||!time)&&<div className="warning" role="alert">{!time?'Choose a start time.':issue||error}</div>}
 <button className="solid wide" disabled={!!issue||!time||busy}>{review?'Create lobby':'Review lobby'} <I n={review?'check':'next'}/></button>
 <small className="limit">{hosted(db,who.id,now)} of 2 hosting slots in use</small></div>
 </aside></form></div>
}

const demoPlayers=['Asha Shah','Sam Roy','Ira Rao','Kabir Das','Tara Sen','Dev Jain','Mia Ali','Ria Paul'].map((name,i)=>({name,id:'demo-'+i}));
const success={offer:'Ownership offered',withdraw:'Offer withdrawn',accept:'Ownership accepted',decline:'Offer declined',absent:'Host marked unavailable',cancel:'Lobby cancelled',join:'You joined the game',wait:'You joined the waitlist',unwait:'You left the waitlist',claim:'Seat claimed',leave:'You left the game'};
const copies={
 leave:['Leave game?','Your seat will be released immediately. You cannot rejoin this game.','Leave game'],
 absent:['Unavailable to host?','You’ll leave the game. The remaining players will have 10 minutes to take over. If nobody can take over, the lobby closes.','Mark unavailable'],
 cancel:['Cancel lobby?','All players and waitlisted students will be notified. The venue will be released and you cannot reclaim this slot.','Cancel lobby']
};
export function LobbyPage({g,db,who,now,commit,error,fail,back,Picture,I,Modal}){
 const [tab,show]=useState('Players'),[intent,ask]=useState(''),[to,pick]=useState(''),[actor,change]=useState(''),[busy,B]=useState(false);
 if(!g)return <div className="blank"><h2>Lobby unavailable</h2><Back {...{back,I}}/></div>;
 const demo=who.id==='guest'&&(g.creator==='guest'||g.training),person=demo&&demoPlayers.find(p=>p.id===actor)||who;
 const uid=person.id,host=owner(g,uid),playing=joined(g,uid),wait=waiting(g,uid),full=count(g)>=g.size,locked=g.start-now<=cutoff;
 const active=live(g,now),started=g.start<=now,closed=!active||started;
 const direct=g.offer?.to===uid,eligible=g.recovery?.eligible.includes(uid)&&playing,limit=hosted(db,uid,now)>=2;
 const blocked=reason(g,db,uid,now),recipient=g.players.find(p=>p.id===g.offer?.to);
 const status=g.cancelled?'Cancelled':!active?'Finished':started?'In play':g.recovery?'Host needed':full?'Full':locked?'Confirmed':count(g)>=g.min?'Minimum reached':'Open lobby';
 const run=async action=>{
 if(busy)return;B(true);fail('');
 const handler=['join','wait','unwait','claim','leave'].includes(action)?act:manage;
 const ok=await commit((next,t)=>handler(next,g.id,person,action,t,to),success[action]);
 if(ok){ask('');pick('');show(action==='wait'?'Waitlist':'Players')}
 B(false);
 };
 const action=(a,label,style='solid')=><button type="button" disabled={busy} className={style+' wide'} onClick={()=>copies[a]?ask(a):run(a)}>{label}</button>;
 const visible=tab==='Players'?g.players:g.wait;
 const dateTime=t=>short(t)+' · '+clock(t);
 return <div className="lobbyPage">
 <div className="crumbs"><Back {...{back,I}}/>{demo&&<label className="simulate">Demo player<select value={actor} onChange={e=>{change(e.target.value);ask('');fail('');pick('');show('Players')}}><option value="">Guest player</option>{demoPlayers.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>}</div>
 <div className="detailGrid">
 <div className="detailMain">
 <Visual {...{g,Picture,I,now}} tag={status}/>
 <Summary {...{g,I,now}}/>
 <section className="glassPanel rosterBox">
 <div className="rosterTabs">{['Players','Waitlist','Activity'].map(label=><button key={label} aria-pressed={tab===label} onClick={()=>show(label)}>{label}{label!=='Activity'&&<small>{label==='Players'?count(g):g.wait.length}</small>}</button>)}</div>
 {tab==='Activity'?<div className="eventLog">{g.history?.length?g.history.map((entry,i)=><div key={i}><span>{entry.text}</span><small>{dateTime(entry.at)}</small></div>):<p>No recent activity.</p>}</div>:<>
 {tab==='Waitlist'&&<p>{active&&!started?'A waitlist entry holds time on your schedule. When a seat opens, everyone waiting gets the same 10-minute claim window.':'This waitlist has closed.'}</p>}
 {!visible.length&&<p>{tab==='Players'?'No remaining players.':'Nobody is waiting.'}</p>}
 {visible.map((p,i)=><div className="player" key={p.id}><span className={'portrait color'+i%4}>{initials(p.name)}</span><strong>{p.name}{uid===p.id?' (you)':''}</strong>
 <small>{tab==='Waitlist'?g.until?'Claim open':'Waiting':owner(g,p.id)?'Host':g.offer?.to===p.id?'Offer sent':'Player'}</small></div>)}</>}
 </section>
 </div>
 <aside className="detailsSide">
 {started&&!g.cancelled&&playing&&<Attendance {...{db,g,uid,now,commit,error,fail,Modal}}/>}
 <section className="glassPanel panelPad">
 <h2>{!active?'Game summary':wait?'Your waitlist':host?'Your lobby':playing?'You’re playing':'Game details'}</h2>
 <Meter g={g}/>
 <p>{g.cancelled||(!active?'This game has finished.':started?'The game is underway. Joining has closed.':locked?'The readiness check is complete. Ordinary departures are locked.':(count(g)<g.min?'Needs '+(g.min-count(g))+' more to play. ':'Minimum reached. ')+'Readiness check on '+short(g.start-cutoff)+' at '+clock(g.start-cutoff)+'.')}</p>
 {!closed&&(playing?host?null:locked?<div className="statusBox">Your seat is confirmed.</div>:action('leave','Leave game','outline'):wait?<>{g.until?<><div className="statusBox">Seat available · {duration(g.until,now)} left</div><p>The first eligible player to claim gets the seat.</p>{blocked?<p>{blocked}</p>:action('claim','Claim seat')}</>:<p>You have no reserved seat. You can leave the waitlist at any time.</p>}{action('unwait','Leave waitlist','outline')}</>:blocked?<p className="warning">{blocked}</p>:<>{full&&<p>Joining the waitlist blocks overlapping games. A seat is not guaranteed.</p>}{action(full?'wait':'join',full?'Join waitlist':'Join lobby')}</>)}
 {g.until>now&&!wait&&<p>Shared seat claim · {duration(g.until,now)} remaining</p>}
 {g.rebookUntil>now&&<p>Rebooking window ends at {clock(g.rebookUntil)}.</p>}
 </section>
 {active&&(host||direct||g.recovery)&&<section className="glassPanel panelPad management">
 <h2>{host?'Host controls':direct?'Ownership offer':'Host needed'}</h2>
 {host?<>{recipient?<><p>Waiting for {recipient.name} to accept. You stay in charge until then.</p><div className="statusBox">{duration(g.offer.until,now)} remaining</div>{action('withdraw','Withdraw offer','outline')}</>:g.players.length>1?<><label className="pick">Transfer ownership<select value={to} onChange={e=>{pick(e.target.value);fail('')}}><option value="">Choose a player</option>{g.players.slice(1).map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
 <button className="solid wide" disabled={!to||busy} onClick={()=>run('offer')}>Offer ownership</button><p>You remain host until the player accepts.</p></>:<p>Once another player joins, you can offer them ownership.</p>}
 {action('absent','I’m unavailable','outline')}
 {!started&&action('cancel','Cancel lobby','danger')}
 </>:<><div className="statusBox">{duration(g.offer?.until||g.recovery.until,now)} remaining</div>
 <p>{direct?'The host invited you to take over. If you decline, they remain host.':'The first eligible remaining player to accept becomes host. If nobody accepts, the game closes.'}</p>
 {(direct||eligible)&&(limit?<p className="warning">You already host two active games.</p>:action('accept',direct?'Accept ownership':'Take ownership'))}
 {direct&&action('decline','Decline offer','outline')}</>}
 </section>}
 {error&&!intent&&<div className="warning" role="alert">{error}</div>}
 </aside></div>
 {intent&&<Modal close={()=>{ask('');fail('')}}><h2>{copies[intent][0]}</h2>
 <p>{intent==='absent'&&count(g)===1?'You are the only player. The lobby will close immediately without a voluntary cancellation penalty.':copies[intent][1]}</p>
 {intent==='cancel'&&<p>{locked?'Double':'Normal'} cancellation penalty applies, even if nobody else joined.</p>}
 {error&&<div className="warning" role="alert">{error}</div>}
 <div className="confirmRow"><button className="outline" onClick={()=>{ask('');fail('')}}>Go back</button><button className="solid" disabled={busy} onClick={()=>run(intent)}>{copies[intent][2]}</button></div></Modal>}
 </div>
}
