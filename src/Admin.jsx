import React,{useState} from 'react';
import {Link,useSearchParams} from 'react-router-dom';
import {roles,permissions,defaults,demoAdmin,change,directory,statistics} from './admin.mjs';
import {venues,live,short,clock,sports} from './lobbies.mjs';
import './admin.css';

const sections=['Overview','Users & roles','Analytics','Facilities','Configuration','Audit log'];
const stamp=t=>short(t)+' · '+clock(t);
const percent=(a,b)=>b?Math.round(100*a/b)+'%':'—';
function Switch({name,label,help,on}){
 return <label className="adSwitch"><span>{label}<small>{help}</small></span><input type="checkbox" name={name} defaultChecked={on}/></label>
}
function Snapshot({label,value}){
 return <div className="snapshot"><b>{label}</b>{typeof value==='string'?<p>{value}</p>:Object.entries(value).map(([k,v])=><div key={k}>{({campus:'Campus',registration:'Registration',creation:'Lobby creation',notice:'Announcement',role:'Role',active:'Active'})[k]} · {typeof v==='boolean'?v?'Yes':'No':v||'None'}</div>)}</div>
}
export default function Admin({db,now,commit,error,fail,Modal,I,Picture,actor,detail}){
 const [params,setParams]=useSearchParams(),view=sections.includes(params.get('view'))?params.get('view'):'Overview';
 const [dialog,setDialog]=useState(null),[query,Q]=useState(''),[filter,F]=useState('All'),[period,P]=useState('next'),[limit,more]=useState(20);
 const users=directory(db),settings=db.settings||defaults,stats=statistics(db,now,view==='Overview'?'next':period),overview=view==='Overview';
 const active=db.games.filter(g=>live(g,now)&&!g.training);
 const facilities=venues.flatMap(v=>[1,2,3].map(i=>v+' '+i));
 const label=id=>id===demoAdmin?'Demo administrator':id==='coordinator-demo'?'Sports coordinator':id==='guest'?'Guest player':users.find(u=>u.id===id)?.name||db.games.flatMap(g=>g.players).find(p=>p.id===id)?.name||id;
 const reference=ref=>{
 if(!ref)return 'Campus operations';
 const c=db.cases.find(x=>x.id===ref),g=db.games.find(x=>x.id===(c?.game||ref));
 return g?[sports[g.sport],g.venue,stamp(g.start),c&&label(c.target)].filter(Boolean).join(' · '):label(ref);
 };
 const audit=[...db.audit].sort((a,b)=>b.at-a.at);
 function open(value){fail('');setDialog(value)}
 function go(name){P('next');setParams({view:name});Q('');F('All');more(20);open(null)}
 function search(value){return value.toLowerCase().includes(query.trim().toLowerCase())}
 const userRows=users.filter(u=>search(u.name+' '+u.email)&&(filter==='All'||(filter==='Suspended'?!u.active:u.role===filter)));
 const logs=audit.filter(a=>search([label(a.person),a.event,reference(a.ref),a.reason].join(' '))&&(filter==='All'||(filter==='Administration'?a.source===filter:filter==='Today'?new Date(a.at).toDateString()===new Date(now).toDateString():!a.source)));
 const toolbar=(placeholder,options)=><div className="adTools"><label className="searchBox"><I n="search"/><input aria-label={placeholder} type="search" value={query} placeholder={placeholder} onChange={e=>Q(e.target.value)}/></label><select aria-label={'Filter '+view} value={filter} onChange={e=>F(e.target.value)}>{['All',...options].map(t=><option key={t}>{t}</option>)}</select></div>;
 const save=async e=>{
 e.preventDefault();const data=Object.fromEntries(new FormData(e.currentTarget)),kind=dialog?.type||'config';
 const next=kind==='user'?{active:!!data.active,role:data.role}:kind==='venue'?!dialog.off:{campus:data.campus,notice:data.notice,registration:!!data.registration,creation:!!data.creation};
 if(await commit((d,t)=>change(d,actor,t,kind,dialog?.ref,next,data.reason),kind==='config'?'Settings saved':kind==='user'?'Access updated':'Venue updated'))open(null);
 };
 const arrow=<I n="diag" s={17}/>;
 const heading=(t,target)=><div className="opHeading"><h2>{t}</h2>{target&&<button onClick={()=>go(target)}>View all <I n="next" s={16}/></button>}</div>;
 const records=rows=><>{rows.map((a,i)=><button className="opRow adLog" key={i} onClick={()=>open({type:'log',a})}><span className="opIcon"><I n={a.source?'layers':'clock'}/></span><span>{a.event}<small>{label(a.person)} · {stamp(a.at)}</small></span>{arrow}</button>)}{!rows.length&&<p>No matching activity.</p>}</>;
 const chart=<div className="opBox opPad">{heading('Bookings by sport',overview?'Analytics':null)}<small>{overview?'Today and the next four days':'Excludes cancelled games and training examples'}</small><div className="adBars">{stats.bySport.slice(0,overview?5:10).map(s=><div key={s.i}><span>{s.name}</span><div><i style={{width:100*s.n/(stats.bySport[0].n||1)+'%'}}/></div><b>{s.n}</b></div>)}</div></div>;
 const equipment=<div className="opBox opPad">{heading('Equipment use')}<small>Current loans across campus</small>{db.stock.map(item=><div key={item.name} className="stockLine"><div className="line"><span>{item.name}</span><span>{item.out} / {item.total} · {percent(item.out,item.total)}</span></div><div className="meter"><i style={{width:percent(item.out,item.total)}}/></div></div>)}</div>;
 const counts=overview?[[users.length,'Registered users','Users & roles'],[active.length,'Active bookings','Analytics'],[facilities.length-db.offline.length,'Open venues','Facilities'],[percent(stats.players,stats.total),'Seats filled','Analytics']]:[[stats.games.length,'Games'],[stats.cancelled,'Cancelled'],[stats.waiting,'Waitlisted'],[percent(stats.checked,stats.expected),'Check-in rate']];
 const tiles=<div className="opStats">{counts.map(([n,t,v])=>v?<button className="opBox" key={t} onClick={()=>go(v)}>{arrow}<b>{n}</b>{t}</button>:<div key={t} className="opBox statCell"><b>{n}</b>{t}</div>)}</div>;
 const empty=<p>No matching records.</p>;
 return <div className="ops admin">
 <div className="pageHead"><div><h1>Administrator<em>.</em></h1><div className="subhead">{settings.campus} · Local demo data</div></div>
 <Link className="outline" to="/dashboard">Student view</Link></div>
 <div className="opTabs">{sections.map(s=><button key={s} aria-pressed={s===view} onClick={()=>go(s)}>{s}</button>)}</div>
 {overview&&<>
 <div className="opLayout"><div className="opHero"><Picture sport={1}/><div className="film"/><span className="frost"><i className="orange"/>{short(now)} – {short(new Date(now).setDate(new Date(now).getDate()+4))}</span>
 <div><h2>Campus activity</h2><p>{stats.players} seats filled across {stats.games.length} games</p><button className="viewGame" onClick={()=>go('Analytics')}>Explore analytics {arrow}</button></div></div>{tiles}</div>
 <div className="opLayout">{chart}<div className="opBox opPad">{heading('Recent activity','Audit log')}{records(audit.slice(0,3))}</div></div></>}
 {view==='Users & roles'&&<div className="opLayout"><section className="opBox opPad">{heading('User directory')}{toolbar('Search name or email',[...roles,'Suspended'])}
 {userRows.map(u=><button className="opRow adUser" key={u.id} onClick={()=>open({type:'user',ref:u.id,u})}><span className="opIcon">{u.name[0].toUpperCase()}</span><span>{u.name}<small>{u.email}</small></span><span className="opBadge">{u.active?u.role:'Suspended'}</span>{arrow}</button>)}
 {!userRows.length&&(users.length?empty:<p>Register a student in this browser to manage their access here.</p>)}</section>
 <aside className="opBox opPad">{heading('Role permissions')}{roles.map(r=><div key={r}><h3>{r}</h3><p>{permissions[r]}</p></div>)}<small>Role changes apply to local accounts only.</small></aside></div>}
 {view==='Analytics'&&<><div className="opHeading"><h2>University activity</h2><select className="adRange" aria-label="Analytics period" value={period} onChange={e=>P(e.target.value)}><option value="next">Next 5 days</option><option value="today">Today</option><option value="past">Last 7 days</option></select></div>
 <div className="adMetrics">{tiles}</div><div className="opLayout">{chart}<div className="adStack">{equipment}<div className="opBox opPad"><h2>Participation</h2><p>{stats.players} of {stats.total} seats filled · {percent(stats.players,stats.total)}</p><p>{stats.checked} of {stats.expected} players checked in for started games.</p><small>AI reports will appear when a reporting service is connected.</small></div></div></div>
 <section className="opBox opPad">{heading('Game activity')}{stats.games.sort((a,b)=>a.start-b.start).map(g=><button key={g.id} className="opRow" onClick={()=>detail(g)}><span>{sports[g.sport]} · {g.venue}<small>{stamp(g.start)}</small></span>{g.players.length}/{g.size} players {arrow}</button>)}{!stats.games.length&&empty}</section></>}
 {view==='Facilities'&&<div className="opLayout"><section className="opBox opPad">{heading('Campus venues')}{toolbar('Search venues',['Open','Closed','Booked'])}
 {facilities.filter(search).map(v=>{const off=db.offline.includes(v),n=active.filter(g=>g.venue===v).length;if(filter!=='All'&&!(filter==='Booked'?n:filter===(off?'Closed':'Open')))return null;return <div className="opRow" key={v}><span>{v}<small>{off?'Closed':n?n+' active booking'+(n===1?'':'s'):'Open'}</small></span><button className="mini" onClick={()=>open({type:'venue',ref:v,off,n})}>{n?'Bookings':off?'Reopen':'Close venue'}</button></div>})}</section>{equipment}</div>}
 {view==='Configuration'&&<div className="opLayout"><section className="opBox opPad">{heading('System configuration')}<form key={JSON.stringify(settings)} onSubmit={save}><label>Campus name<input name="campus" defaultValue={settings.campus} required maxLength={80}/></label><label>Campus announcement<textarea name="notice" defaultValue={settings.notice} placeholder="Leave blank to hide the announcement" maxLength={240}/></label>
 <Switch name="registration" label="Student registration" help="Allow new student accounts." on={settings.registration}/><Switch name="creation" label="Lobby creation" help="Allow new games. Existing bookings stay available." on={settings.creation}/>
 <label>Reason for change<input name="reason" maxLength={300} placeholder="Optional audit note"/></label><button className="solid">Save settings</button>{error&&<p role="alert">{error}</p>}</form></section>
 <aside className="opBox opPad">{heading('Fixed game rules')}{['Five-day scheduling window','One-hour games','Two active hosted games','Four-hour readiness check','Ten-minute claim windows','24-hour dispute deadline'].map(x=><div className="opRow" key={x}>{x}<I n="check"/></div>)}<p>Sport formats and player limits are maintained in the application code.</p></aside></div>}
 {view==='Audit log'&&<div className="opBox opPad">{heading('Audit log')}{toolbar('Search activity, actor or reason',['Administration','Operations','Today'])}{records(logs.slice(0,limit))}{logs.length>limit&&<button className="outline wide" onClick={()=>more(limit+20)}>Show more</button>}</div>}
 {dialog&&<Modal close={()=>open(null)}><div className="ops admin">
 {dialog.type==='log'?<><h2>Activity details</h2><h3>{dialog.a.event}</h3><p>{label(dialog.a.person)} · {new Date(dialog.a.at).toLocaleString()}</p><p>Record · {reference(dialog.a.ref)}</p>{dialog.a.before!=null&&<><Snapshot label="Before" value={dialog.a.before}/><Snapshot label="After" value={dialog.a.after}/></>}{dialog.a.reason&&<p>Reason · {dialog.a.reason}</p>}</>:dialog.n?<><h2>{dialog.ref}</h2><p>Resolve active bookings before closing this venue.</p>{active.filter(g=>g.venue===dialog.ref).map(g=><button className="opRow" key={g.id} onClick={()=>detail(g)}>{stamp(g.start)} {arrow}</button>)}</>:<>
 <h2>{dialog.u?'Manage access':dialog.ref}</h2><p>{dialog.u?dialog.u.name+' · '+dialog.u.email:dialog.off?'Reopen for new bookings?':'Close this venue to new bookings?'}</p>
 {dialog.ref===actor?<p>You cannot change your own access.</p>:<form onSubmit={save}>{dialog.u&&<><label>Role<select name="role" defaultValue={dialog.u.role}>{roles.map(r=><option key={r}>{r}</option>)}</select></label><Switch name="active" label="Account active" help="Suspended accounts cannot log in." on={dialog.u.active}/></>}
 <label>Reason for change<textarea name="reason" maxLength={300} required/></label><button className="solid">{dialog.u?'Save access':dialog.off?'Reopen venue':'Confirm closure'}</button>{error&&<p role="alert">{error}</p>}</form>}</>}
 </div></Modal>}</div>
}

