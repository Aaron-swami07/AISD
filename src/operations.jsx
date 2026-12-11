import React,{useState} from 'react';
import {Link,useSearchParams} from 'react-router-dom';
import {clock,short,when,sports,venues,hour,live,owner,day} from './lobbies.mjs';
import {staff,stage,read,unread,attendance,reply,decide,cancelBooking} from './review.mjs';
import './operations.css';
const stamp=t=>short(t)+' · '+clock(t);
const gameOf=(db,c)=>db.games.find(g=>g.id===c.game);
const player=(g,id)=>g.players.find(p=>p.id===id)?.name||'Former player';
function Tabs({items,current,set}){return <div className="opTabs">{items.map(t=><button key={t} aria-pressed={t===current} onClick={()=>set(t)}>{t}</button>)}</div>}
function Note({label,name,optional=false}){return <label>{label}<textarea required={!optional} name={name} rows={3} maxLength={1200}/></label>}
const values=e=>{e.preventDefault();return Object.fromEntries(new FormData(e.currentTarget))};
function Case({c,db,uid,now,commit,error,close,Modal,detail}){
 const g=gameOf(db,c),review=uid===staff,respond=uid===c.target&&stage(c,now)==='Awaiting response';
 async function submit(e){
 const v=values(e);
 if(await commit((next,t)=>review?decide(next,c.id,uid,v.result,v.statement,t):reply(next,c.id,uid,v.statement,v.evidence,t),review?'Decision recorded':'Dispute submitted'))close();
 }
 return <Modal close={close}><div className="ops"><h2>No-show report</h2><p>{sports[g.sport]} · {stamp(g.start)} · {g.venue}</p>
 <div className="opBadge">{stage(c,now)}</div>
 <h3>{player(g,c.target)}</h3><p>Reported by {player(g,c.reporter)} · {stamp(c.at)}</p>
 <div className="statement">{c.statement}{c.evidence&&<small>Evidence · {c.evidence}</small>}</div>
 {g.checkins?.[c.target]&&<p>Checked in at {clock(g.checkins[c.target])}</p>}
 {c.witnesses.map(w=><div className="statement" key={w.id}><b>{w.name}</b> · {w.statement}</div>)}
 {c.reply?<><h3>Student response</h3><div className="statement">{c.reply.statement}<small>{c.reply.evidence}</small></div></>:<p>Response deadline · {stamp(c.deadline)}</p>}
 {c.result?<><h3>Coordinator decision</h3><p>{c.reason}</p><small>{stamp(c.resolved)} · {c.result==='Confirmed'?'Absence recorded':'No penalty'}</small></>:<p>No penalty has been applied.</p>}
 {(respond||review&&stage(c,now)==='Review')&&<form onSubmit={submit}>
 {review&&<label>Decision<select required name="result" defaultValue=""><option value="" disabled>Choose outcome</option><option value="Dismissed">Dismiss report</option><option value="Confirmed">Confirm no-show</option></select></label>}
 <Note label={review?'Reason for decision':'Your explanation'} name="statement"/>
 {!review&&<Note label="Supporting evidence (optional)" name="evidence" optional/>}
 <button className="solid">{review?'Record final decision':'Submit dispute'}</button></form>}
 {error&&<p role="alert" className="warning">{error}</p>}
 {detail&&<button className="outline wide" onClick={()=>detail(g)}>View game</button>}</div></Modal>
}
export function Attendance(props){
 const {g,uid,now,db,commit,fail,error,Modal}=props;
 const [mode,set]=useState(''),checked=g.checkins?.[uid],canReport=checked||owner(g,uid);
 const cases=db.cases.filter(c=>c.game===g.id);
 const targets=g.players.filter(p=>p.id!==uid&&!g.checkins?.[p.id]&&!cases.some(c=>c.target===p.id));
 const witnesses=cases.filter(c=>checked&&!c.result&&![c.reporter,c.target,...c.witnesses.map(w=>w.id)].includes(uid));
 const close=()=>{set('');fail('')};
 async function submit(e){const data=values(e);if(await commit((d,t)=>attendance(d,g.id,uid,mode,data,t),'Statement submitted'))close()}
 return <section className="ops glassPanel panelPad"><h2>Attendance</h2><p>{Object.keys(g.checkins||{}).length} of {g.players.length} checked in{g.training?' · Demo game':''}</p>
 {checked?<div className="statusBox">Checked in at {clock(checked)}</div>:now<g.start+hour?<button className="solid wide" onClick={()=>commit((d,t)=>attendance(d,g.id,uid,'check',{},t),'Checked in')}>Check in</button>:<p>Check-in closed.</p>}
 {canReport&&targets.length>0&&<button className="outline wide" onClick={()=>set('report')}>Report a no-show</button>}
 {!!witnesses.length&&<button className="outline wide" onClick={()=>set('witness')}>Add a witness statement</button>}
 {cases.filter(c=>[c.target,c.reporter].includes(uid)).map(c=><button key={c.id} className="outline wide" onClick={()=>set(c.id)}>Report · {player(g,c.target)}</button>)}
 {['report','witness'].includes(mode)?<Modal close={close}><div className="ops"><h2>{mode==='report'?'Report a no-show':'Witness statement'}</h2><p>Describe only what you observed at this game.</p><form onSubmit={submit}><label>Player<select required name="target" defaultValue=""><option disabled value="">Choose a player</option>{(mode==='report'?targets.map(p=>p.id):witnesses.map(c=>c.target)).map(id=><option key={id} value={id}>{player(g,id)}{owner(g,id)?' · Host':''}</option>)}</select></label>
 <Note label="What did you observe?" name="statement"/>{mode==='report'&&<Note label="Supporting evidence (optional)" name="evidence" optional/>}
 <button className="solid">Submit {mode==='report'?'report':'statement'}</button></form>{error&&<p role="alert">{error}</p>}</div></Modal>:mode&&<Case {...props} c={cases.find(c=>c.id===mode)} close={close}/>}</section>
}
export function Inbox(props){
 const {db,uid,now,commit,fail,detail,I}=props;
 const [filter,set]=useState('All'),[id,select]=useState('');
 const notes=db.notes.filter(n=>n.ids.includes(uid)).sort((a,b)=>b.at-a.at);
 const fresh=n=>unread(n,uid,db),num=notes.filter(fresh).length;
 const kind=n=>n.category||(/ownership|host needed/i.test(n.text)?'Ownership':/waitlist|claim|seat open/i.test(n.text)?'Waitlist':'Games');
 const rows=notes.filter(n=>filter==='All'||(filter==='Unread'?fresh(n):kind(n)===filter));
 const mark=k=>commit(d=>read(d,uid,k),'');
 async function visit(n){await mark(n.key);if(n.caseId)select(n.caseId);else detail({id:n.game})}
 return <div className="ops"><div className="pageHead"><div><h1>Notifications<em>.</em></h1><div className="subhead">{num?num+' unread':'You’re all caught up'}</div></div><button className="outline" disabled={!num} onClick={()=>mark()}>Mark all read</button></div>
 <Tabs items={['All','Unread','Games','Waitlist','Ownership','Attendance']} current={filter} set={set}/>
 <div className="opLayout"><section className="opBox inboxList">{rows.map(n=><div key={n.key} className={'opRow '+(fresh(n)?'fresh':'')}><button className="opVisit" onClick={()=>visit(n)}><span className="opIcon"><I n={kind(n)==='Games'?'calendar':kind(n)==='Attendance'?'check':kind(n)==='Waitlist'?'clock':'people'}/></span><span><small>{kind(n)} · {stamp(n.at)}</small>{n.text}</span></button>{fresh(n)&&<button className="readDot" aria-label="Mark read" title="Mark read" onClick={()=>mark(n.key)}/>}<button aria-label="Open update" onClick={()=>visit(n)}><I n="next"/></button></div>)}
 {!rows.length&&<div className="blank"><I n="bell" s={30}/><h2>No updates here</h2><Link to="/lobbies">Discover games</Link></div>}</section>
 <aside className="opBox opPad"><h2>Action needed</h2>{db.cases.filter(c=>c.target===uid&&stage(c,now)==='Awaiting response').map(c=><button key={c.id} className="task" onClick={()=>select(c.id)}>{sports[gameOf(db,c).sport]} · Respond to report<small>Due {stamp(c.deadline)}</small></button>)}
 {db.games.filter(g=>g.offer?.to===uid||g.recovery?.eligible.includes(uid)||g.until&&g.wait.some(p=>p.id===uid)).map(g=><button key={g.id} className="task" onClick={()=>detail(g)}>{sports[g.sport]} · {g.wait.some(p=>p.id===uid)?'Claim seat':'Review ownership'}<small>{g.venue}</small></button>)}
 <p className="noTasks">Nothing needs your attention.</p></aside></div>
 {id&&<Case {...props} c={db.cases.find(c=>c.id===id)} close={()=>{select('');fail('')}}/>}</div>
}
function players(){
 try{return JSON.parse(localStorage.getItem('unisport-students-v1')||'[]').map(({id,name,sports})=>({id,name,sports}))}catch{return []}
}
export function Coordinator(props){
 const {db,now,commit,error,fail,Modal,I,Picture,detail}=props;
 const [params,setParams]=useSearchParams(),tab=params.get('view')||'Overview';
 const [id,select]=useState(''),[query,Q]=useState(''),[filter,F]=useState('All');
 const active=db.games.filter(g=>live(g,now)).sort((a,b)=>a.start-b.start),today=active.filter(g=>day(g.start)===day(now));
 const cases=db.cases,queue=cases.filter(c=>stage(c,now)==='Review'),selected=cases.find(c=>c.id===id),booking=db.games.find(g=>g.id===id);
 const tabs=['Overview','Bookings','Attendance','Disputes','Players','Facilities','Equipment','Tournaments'];
 const set=v=>{setParams({view:v});Q('');F('All');fail('')};
 const close=()=>{select('');fail('')};
 const match=s=>s.toLowerCase().includes(query.trim().toLowerCase());
 const [roster,expand]=useState('');
 const overview=tab==='Overview',registered=players();
 const heading=(name,to)=><div className="opHeading"><h2>{name}</h2>{to&&<button onClick={()=>set(to)}>View all <I n="next" s={16}/></button>}</div>;
 const caseList=rows=><>{rows.map(c=>{const g=gameOf(db,c);return <button key={c.id} className="opRow caseItem" onClick={()=>select(c.id)}><span className="opIcon">{player(g,c.target).slice(0,1)}</span><span>{player(g,c.target)}<small>{sports[g.sport]} · {stamp(c.at)}</small></span><span className="opBadge">{stage(c,now)}</span><I n="diag"/></button>})}{!rows.length&&<p>No cases in this view.</p>}</>;
 const games=rows=><>{rows.map(g=><React.Fragment key={g.id}><div className="opRow booking"><button className="opVisit" onClick={()=>detail(g)}><span className="thumb"><Picture sport={g.sport}/></span><span>{sports[g.sport]}<small>{g.venue} · {when(g.start,now)}, {clock(g.start)}</small></span></button>{tab==='Attendance'?<button className="mini" aria-expanded={roster===g.id} onClick={()=>expand(roster===g.id?'':g.id)}>{Object.keys(g.checkins||{}).length}/{g.players.length} present · {roster===g.id?"Hide":"Roster"}</button>:<button className="mini" onClick={()=>select(g.id)}>Manage</button>}</div>{tab==="Attendance"&&roster===g.id&&<div className="checkList">{g.players.map(p=><div key={p.id}><span>{p.name}{owner(g,p.id)?" · Host":""}</span><small>{g.checkins?.[p.id]?clock(g.checkins[p.id]):"No check-in"}</small></div>)}</div>}</React.Fragment>)}{!rows.length&&<p>No games in this view.</p>}</>;
 const cancel=async e=>{const v=values(e);if(await commit((d,t)=>cancelBooking(d,id,staff,v.reason,t),'Booking cancelled'))close()};
 const update=(fn,msg)=>commit((d,t)=>{fn(d);d.audit.unshift({at:t,person:staff,event:msg})},msg);
 return <div className="ops">
 <div className="pageHead"><div><h1>Sports coordinator<em>.</em></h1><div className="subhead">Campus operations · Demo workspace</div></div><Link className="outline" to="/dashboard">Student view</Link></div>
 <Tabs items={tabs} current={tab} set={set}/>
 {overview?<><div className="opLayout"><div className="opHero"><Picture sport={3}/><div className="film"/><span className="frost"><i className="orange"/>{new Date(now).toLocaleDateString('en-GB',{weekday:'long',day:'numeric',month:'short'})}</span><div><h2>{today.length?today.length+(today.length===1?' game remaining':' games remaining'):'Today’s games are done'}</h2><button className="viewGame" onClick={()=>set('Bookings')}>View bookings <I n="diag"/></button></div></div>
 <div className="opStats">{[[active.length,'Active bookings','Bookings'],[queue.length,'Ready for review','Disputes'],[db.games.filter(g=>g.started&&!g.cancelled).reduce((s,g)=>s+Object.keys(g.checkins||{}).length,0),'Check-ins','Attendance'],[registered.length,'Registered players','Players']].map(([n,t,v])=><button key={v} className="opBox" onClick={()=>set(v)}><I n="diag"/><b>{n}</b>{t}</button>)}</div></div>
 <div className="opLayout"><section className="opBox opPad">{heading('Upcoming games','Bookings')}{games(active.slice(0,4))}</section><section className="opBox opPad">{heading('Review queue','Disputes')}{caseList(queue.slice(0,4))}</section></div></>:<section className="opBox opPad">
 {heading(tab)}
 {['Bookings','Attendance','Players','Facilities'].includes(tab)&&<input className="opSearch" type="search" aria-label={'Search '+tab} placeholder={'Search '+tab.toLowerCase()} value={query} onChange={e=>Q(e.target.value)}/>}
 {tab==='Bookings'&&games(active.filter(g=>match(sports[g.sport]+' '+g.venue)))}
 {tab==='Attendance'&&games(db.games.filter(g=>g.started&&!g.cancelled&&match(sports[g.sport]+' '+g.venue)).sort((a,b)=>b.start-a.start))}
 {tab==='Disputes'&&<><Tabs items={['All','Review','Awaiting response','Confirmed','Dismissed']} current={filter} set={F}/>{caseList(cases.filter(c=>filter==='All'||stage(c,now)===filter))}</>}
 {tab==='Players'&&<>{registered.filter(p=>match(p.name)).map(p=><div className="opRow" key={p.id}><span>{p.name}<small>{p.sports.join(' · ')||'No preferred sports'}</small></span><span>{db.reliability?.filter(x=>x.id===p.id).length||0} confirmed absences</span></div>)}{!registered.some(p=>match(p.name))&&<p>No matching registered students.</p>}</>}
 {tab==='Facilities'&&venues.flatMap(v=>[1,2,3].map(i=>v+' '+i)).filter(match).map(v=>{const off=db.offline.includes(v),busy=active.some(g=>g.venue===v);return <div key={v} className="opRow"><span>{v}<small>{busy?'Active bookings · Manage bookings before closing':off?'Unavailable':'Available'}</small></span><button className="mini" disabled={busy} onClick={()=>update(d=>{if(d.games.some(g=>g.venue===v&&live(g,Date.now())))throw Error('This venue has bookings.');d.offline=off?d.offline.filter(x=>x!==v):[...d.offline,v]},v+(off?' reopened':' closed'))}>{off?'Reopen':'Close venue'}</button></div>})}
 {tab==='Equipment'&&db.stock.map((x,i)=><div className="opRow" key={i}><span>{x.name}<small>{x.total-x.out} available · {x.out} on loan</small></span>{['Return','Issue'].map((label,j)=><button className="mini" key={label} disabled={j?x.out>=x.total:!x.out} onClick={()=>update(d=>{const s=d.stock[i];s.out=Math.max(0,Math.min(s.total,s.out+(j?1:-1)))},x.name+' inventory updated')}>{label}</button>)}</div>)}
 {tab==='Tournaments'&&<><form className="tourney" onSubmit={async e=>{const f=e.currentTarget,v=values(e),teams=[...new Set(v.teams.split(',').map(t=>t.trim()).filter(Boolean))];if(await update(d=>{if(teams.length<2||teams.length>16||!v.name.trim())throw Error('Enter a name and 2–16 different teams.');d.events.unshift({name:v.name,teams})},'Fixtures created'))f.reset()}}><label>Tournament name<input name="name" required maxLength={80}/></label><label>Teams, separated by commas<input name="teams" required maxLength={300}/></label><button className="solid">Generate fixtures</button></form>{db.events.map((e,i)=><details key={i}><summary>{e.name} · Round robin</summary>{e.teams.flatMap((a,j)=>e.teams.slice(j+1).map(b=><p key={a+'-'+b}>{a} vs {b}</p>))}</details>)}</>}
 {error&&!id&&<p role="alert">{error}</p>}</section>}
 {selected&&<Case {...props} uid={staff} c={selected} close={close}/>}
 {booking&&<Modal close={close}><div className="ops"><h2>{sports[booking.sport]}</h2><p>{booking.venue} · {stamp(booking.start)}</p><button className="outline wide" onClick={()=>detail(booking)}>View lobby</button><h3>Operational cancellation</h3><p>This releases the venue and notifies all players and waitlisted students. No host penalty applies.</p><form onSubmit={cancel}><Note name="reason" label="Cancellation reason"/><button className="solid">Cancel booking</button></form>{error&&<p role="alert">{error}</p>}</div></Modal>}
 </div>
}
