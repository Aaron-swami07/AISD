import {canAccess} from './auth-api.mjs';
import Admin from './Admin.jsx';
import {allowed,demoAdmin} from './admin.mjs';
import {setupReview,unread as isNew} from './review.mjs';
import {Inbox,Coordinator} from './operations.jsx';
import React,{useState,useEffect,useLayoutEffect,useRef} from 'react';
import {CreatePage,LobbyPage} from './lobbyPages.jsx';
import {Link,Navigate,useSearchParams,useNavigate,useParams,useLocation} from 'react-router-dom';
import {hour,sports,levels,day,dates,clock,short,when,key,count,owner,joined,waiting,mine,live,prepare,reason} from './lobbies.mjs';
import './campus.css';

const paths={
 bell:'M5 10a7 7 0 1 1 14 0c0 6 2 6 2 8H3c0-2 2-2 2-8M10 21q2 2 4 0',
 plus:'M12 4v16M4 12h16',close:'M5 5l14 14M5 19 19 5',next:'M5 12h14m-6-6 6 6-6 6',
 prev:'M19 12H5m6 6-6-6 6-6',diag:'M5 19 19 5M6 5h13v13',
 search:'M18 10.5A7.5 7.5 0 1 1 3 10.5a7.5 7.5 0 1 1 15 0ZM16 16l5 5',
 pin:'M12 22S4 14 4 9a8 8 0 1 1 16 0c0 5-8 13-8 13ZM15 9a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
 calendar:'M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2ZM8 3v4M16 3v4M3 10h18M8 14h2M14 14h2M8 17h2',
 people:'M15 21v-2a6 5 0 0 0-12 0v2M13 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0M16 4q6 3 0 7M17 15q5 1 4 6',
 clock:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v5l4 2',
 check:'M4 12l5 5L20 6',down:'M6 9l6 6 6-6',
 grid:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
 list:'M3 5h2m4 0h12M3 12h2m4 0h12M3 19h2m4 0h12',
 layers:'m2 8 10-5 10 5-10 5zM2 12l10 5 10-5M2 16l10 5 10-5'
};
const I=({n,s=18})=><svg aria-hidden="true" width={s} height={s} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round"><path d={paths[n]}/></svg>;
let memory;
function load(){
 let db;try{db=JSON.parse(localStorage.getItem(key))}catch{}
 return setupReview(prepare(db||memory,Date.now()),Date.now())
}
function persist(db){memory=db;try{localStorage.setItem(key,JSON.stringify(db))}catch{}}
export function openCounts(){const db=load();return sports.map((_,i)=>db.games.filter(g=>g.sport===i&&!g.cancelled&&g.start>Date.now()&&count(g)<g.size).length)}
const guest={name:'Guest player',id:'guest'};
const pages={dashboard:'Dashboard',lobbies:'Lobbies',games:'My games'};
function Picture({sport}){
 return sport===9?<div className="board" role="img" aria-label="Carrom board"><i/></div>:<img className={'sportPhoto photo'+sport} src={window.unisport.photos[sport].url} alt="" draggable="false"/>
}
function Modal({close,children}){
 const ref=useRef(null);
 useLayoutEffect(()=>{const dialog=ref.current;dialog.showModal();document.body.style.overflow='hidden';return()=>{dialog.close();document.body.style.overflow=''}},[]);
 return <dialog className="campusModal" ref={ref} onCancel={close} onClick={e=>{if(e.target===ref.current)close()}}><div className="modalBody"><button className="orb dismiss" aria-label="Close" onClick={close}><I n="close"/></button>{children}</div></dialog>
}
function Choice({label,value,options,onChange}){
 return <label className="choice"><select aria-label={label} value={value} onChange={e=>onChange(e.target.value)}>{options.map(([v,t])=><option key={v} value={v}>{t}</option>)}</select><I n="down" s={15}/></label>
}
function status(g,uid,now){
 if(g.cancelled)return 'Cancelled';
 if(g.start+hour<=now)return 'Finished';
 if(g.start<=now)return 'In play';
 if(owner(g,uid))return 'Hosting';
 if(g.offer?.to===uid)return 'Host offer';
 if(g.recovery?.eligible.includes(uid)&&joined(g,uid))return 'Host needed';
 if(joined(g,uid))return 'Joined';
 if(waiting(g,uid))return g.until?'Claim seat':'Waitlisted';
 const spots=g.size-count(g);return g.until?'Claim window':spots?spots+' spot'+(spots===1?'':'s')+' left':'Full';
}
function Card({g,uid,now,open}){
 return <button className="gameCard" onClick={()=>open(g)}>
 <div className="gameArt"><Picture sport={g.sport}/><span className="frost"><i className={mine(g,uid)?'orange':g.size===count(g)?'full':''}/>{status(g,uid,now)}</span></div>
 <div className="gameInfo"><div className="cardTop"><strong>{sports[g.sport]}</strong><span>{g.format}</span></div>
 <div className="facts"><span><I n="calendar" s={16}/>{when(g.start,now)} · {clock(g.start)}</span></div>
 <div className="cardBottom"><span><I n="people" s={16}/>{count(g)}/{g.size}</span><span>{g.level}</span><b><I n="diag" s={16}/></b></div></div>
 </button>
}
export default function Campus({page,user,Brand}){
 const who=user||guest,uid=who.id,home=page==='dashboard',browse=page==='lobbies';
 const [params,setParams]=useSearchParams(),[db,showDB]=useState(load),[now,time]=useState(Date.now),[selected,select]=useState(null),[message,tell]=useState(''),[error,fail]=useState(''),[index,slide]=useState(0),[list,layout]=useState(false);
 
 const nav=useNavigate(),location=useLocation(),{id}=useParams(),inner=page==='lobby'||page==='create';
 const game=db.games.find(g=>g.id===id);
 const back=location.state?.back||'/lobbies';
 const go=to=>nav(to,{state:{back:inner?back:location.pathname+location.search}});
 const [tab,changeTab]=useState('Upcoming');
 const [query,Q]=useState(''),[level,L]=useState(''),[availability,A]=useState(''),[sort,order]=useState('soon');
 const sport=params.get('sport')??'',date=params.get('day')??'';
 const setFilter=(k,v)=>{const p=new URLSearchParams(params);if(v==='')p.delete(k);else p.set(k,v);setParams(p,{replace:true})};
 const detail=g=>{go('/lobby/'+g.id)};
 useLayoutEffect(()=>{
 window.unisport.setPage(false);document.title=(({admin:'Administrator',coordinator:'Coordinator',notifications:'Notifications'})[page]||pages[page]||(page==='create'?'Create lobby':game?sports[game.sport]+' lobby':'Lobby'))+' · UniSport AI';window.scrollTo(0,0);
 persist(db);
 const refresh=()=>{time(Date.now());const next=load();showDB(next);try{if(JSON.stringify(next)!==localStorage.getItem(key))persist(next)}catch{memory=next}};
 const timer=setInterval(refresh,inner?1000:15000);window.addEventListener('storage',refresh);window.addEventListener('focus',refresh);
 return()=>{clearInterval(timer);window.removeEventListener('storage',refresh);window.removeEventListener('focus',refresh)}
 },[page,id]);
 useEffect(()=>{if(message){const t=setTimeout(()=>tell(''),3200);return()=>clearTimeout(t)}},[message]);
 async function commit(fn,msg){
 const perform=()=>{
 const next=load(),t=Date.now();
 try{
 if(user&&!(user.authSource==='api'?canAccess(user,page):allowed(next,uid,page)))throw Error('Your access has changed.');
 const created=fn(next,t);persist(next);showDB(next);time(t);fail('');tell(msg);
 if(created?.id)nav('/lobby/'+created.id,{replace:true,state:{back}});
 return true;
 }catch(e){fail(e.message);showDB(next);return false}
 };
 return navigator.locks? navigator.locks.request(key,perform):perform();
 }
 const sorted=[...db.games].sort((a,b)=>a.start-b.start);
 const upcoming=sorted.filter(g=>!g.cancelled&&g.start>now);
 const ownGames=sorted.filter(g=>mine(g,uid)),activeGames=ownGames.filter(g=>live(g,now)),confirmed=activeGames.filter(g=>joined(g,uid)),waited=activeGames.filter(g=>waiting(g,uid));
 const featured=upcoming.filter(g=>!mine(g,uid)&&!reason(g,db,uid,now)&&count(g)<g.size);
 const score=g=>Number(who.sports?.includes(sports[g.sport]))*10+Number(g.sport===1);
 const recommended=[...featured].sort((a,b)=>score(b)-score(a));
 const picks=recommended.filter((g,i)=>recommended.findIndex(j=>j.sport===g.sport)===i);
 const slides=(confirmed.length||picks.length?[...confirmed,...picks]:upcoming).slice(0,5);
 const hero=slides[index%slides.length];
 const days=dates(now),focusDay=days.includes(selected)?selected:Math.max(day(now),day(activeGames[0]?.start||now));
 const dayGames=activeGames.filter(g=>day(g.start)===focusDay);
 const notes=db.notes.filter(n=>n.ids.includes(uid)),unread=notes.some(n=>isNew(n,uid,db));
 const matches=upcoming.filter(g=>(sport===''||g.sport===+sport)&&(!date||day(g.start)===+date)&&(!level||level===g.level)&&
 (!availability||(availability==='open'?count(g)<g.size&&!reason(g,db,uid,now):availability==='full'?count(g)===g.size:who.sports?.includes(sports[g.sport])))&&
 [sports[g.sport],g.format,g.recovery?"":g.players[0]?.name].join(' ').toLowerCase().includes(query.trim().toLowerCase()));
 if(sort==='spots')matches.sort((a,b)=>(b.size-count(b))-(a.size-count(a)));
 const cards=rows=><div className={'gameGrid '+(list?'asList':'')}>{rows.map(g=><Card key={g.id} {...{g,uid,now}} open={detail}/>)}</div>;
 const reset=()=>{setParams({},{replace:true});Q('');L('');A('');order('soon')};
 const history=ownGames.filter(g=>!live(g,now)).reverse();
 const groups={'Upcoming':confirmed,'Waitlists':waited,'Hosting':confirmed.filter(g=>owner(g,uid)),'History':history};
 const toggle=<div className="viewSwitch">{['grid','list'].map((n,i)=><button key={n} aria-label={i?'List view':'Grid view'} aria-pressed={list===!!i} onClick={()=>layout(!!i)}><I n={n}/></button>)}</div>;
 if(user&&!(user.authSource==='api'?canAccess(user,page):allowed(db,uid,page)))return <Navigate to="/dashboard" replace/>;
 return <div className="campus">
 <div className="campusBar"><Brand/>
 <div className="tabs">{Object.entries(pages).map(([id,text])=><Link key={id} aria-current={(page===id||inner&&id==='lobbies')?'page':undefined} to={'/'+id}>{text}</Link>)}</div>
 <div className="accountTools"><button aria-label="Notifications" className="orb" onClick={()=>nav('/notifications')}><I n="bell" s={20}/>{unread&&<i/>}</button>
 {user?<Link to="/profile" className="initials" aria-label="Your profile">{user.name.split(/\s+/).slice(0,2).map(s=>s[0]).join('').toUpperCase()}</Link>:<Link className="loginAction" to="/login">Log in</Link>}</div></div>
 <div className="campusContent"><div className="authStatus" role="note">Demo sports data · Game actions here are saved only in this browser.</div>
 {db.settings?.notice&&<div className="campusNotice"><strong>{db.settings.campus}</strong> {db.settings.notice}</div>}
 {page==='admin'?<Admin {...{db,now,commit,error,fail,Modal,I,Picture,detail}} actor={user?uid:demoAdmin}/>:page==='notifications'?<Inbox {...{db,uid,now,commit,error,fail,I,Modal,detail}}/>:page==='coordinator'?<Coordinator {...{db,now,commit,error,fail,I,Modal,Picture,detail}}/>:page==='create'?<CreatePage {...{db,who,now,commit,error,fail,back,Picture,I}} initial={sports[+sport]?+sport:0} dateParam={+date}/>:page==='lobby'?<LobbyPage key={id} {...{db,who,now,commit,error,fail,back,Picture,I,Modal}} g={game}/>:<>
 <div className="pageHead"><div><h1>{home?user?'Hi, '+user.name.split(' ')[0]:'Find your game':browse?'Discover lobbies':'My games'}<em>.</em></h1>
 <div className="subhead">{home?new Date(now).toLocaleDateString('en-GB',{weekday:'long',day:'numeric',month:'long'})+' · '+(db.settings?.campus||'Campus demo'):browse?'Explore the next five days of campus sports.':'Your games, hosting commitments and waitlists.'}</div></div>
 <button className="solid" onClick={()=>go('/create'+location.search)}><I n="plus"/>Create lobby</button></div>
 {home&&<>
 <div className="overview">
 {hero&&<div className="feature" key={hero.id}><Picture sport={hero.sport}/><div className="film"/>
 <div className="featureTop"><span className="frost"><i className="orange"/>{confirmed.includes(hero)?(hero===confirmed[0]?'Next game':'Upcoming game'):who.sports?.includes(sports[hero.sport])?'Your sports':'Featured lobby'}</span>
 {slides.length>1&&<div className="arrows">{[-1,1].map(n=><button key={n} className="orb" aria-label={n<0?'Previous game':'Next game'} onClick={()=>slide((index+n+slides.length)%slides.length)}><I n={n<0?'prev':'next'}/></button>)}</div>}</div>
 <div className="featureCopy"><div className="featureTitle">{sports[hero.sport]}</div>
 <div className="featureMeta"><span><I n="clock"/>{when(hero.start,now)} · {clock(hero.start)}</span><span><I n="people"/>{hero.format}</span></div>
 <button className="viewGame" onClick={()=>detail(hero)}>View lobby <I n="diag"/></button></div>
 </div>}
 <section className="schedule"><div className="line"><h2>My schedule</h2><Link to="/games" aria-label="Open my games"><I n="diag" s={21}/></Link></div>
 <div className="week">{days.map(d=><button key={d} aria-pressed={d===focusDay} onClick={()=>select(d)}><small>{new Date(d).toLocaleDateString('en-US',{weekday:'short'})}</small>{new Date(d).getDate()}<i className={activeGames.some(g=>day(g.start)===d)?'hasGame':''}/></button>)}</div>
 <div className="dayList">{dayGames.length?dayGames.map(g=><button key={g.id} className="scheduleRow" onClick={()=>detail(g)}><div><Picture sport={g.sport}/></div><span>{sports[g.sport]}<small>{clock(g.start)} · {status(g,uid,now)}</small></span><I n="next"/></button>):<div className="emptyDay"><I n="calendar" s={24}/><div>No games scheduled<Link to={'/lobbies?day='+focusDay}>Browse this day <I n="next" s={14}/></Link></div></div>}</div>
 <div className="totals"><Link to="/games">{confirmed.length} playing</Link><span>{waited.length} waitlisted</span><span>{groups.Hosting.length}/2 hosting</span></div>
 </section></div>
 <div className="sectionHead"><h2>{user?.sports?.length?'Games for you':'Open lobbies'}</h2><Link to="/lobbies">View all <I n="next"/></Link></div>
 {cards([...picks.filter(g=>g!==hero),...picks.filter(g=>g===hero)].slice(0,3))}
 </>}
 {browse&&<>
 <div className="filterBar"><label className="searchBox"><I n="search" s={21}/><input type="search" aria-label="Search lobbies" placeholder="Search sports, formats or hosts" value={query} onChange={e=>Q(e.target.value)}/></label>
 <Choice label="Sport" value={sport} onChange={v=>setFilter('sport',v)} options={[[ '', 'All sports'],...sports.map((s,i)=>[i,s])]}/>
 <Choice label="Date" value={date} onChange={v=>setFilter('day',v)} options={[['','All dates'],...days.map(d=>[d,when(d,now)])]}/>
 <Choice label="Availability" value={availability} onChange={A} options={[['','Availability'],['open','Open spots'],['full','Full lobbies'],...(user?[['fav','My sports']]:[])]}/>
 <Choice label="Skill level" value={level} onChange={L} options={[['','Any level'],...levels.map(s=>[s,s])]}/></div>
 <div className="resultHead"><strong aria-live="polite">{matches.length} {matches.length===1?'lobby':'lobbies'}</strong>{(query||date||sport||availability||level)&&<button className="clear" onClick={reset}>Clear filters</button>}
 <Choice label="Sort lobbies" value={sort} onChange={order} options={[[ 'soon','Soonest first'],['spots','Most spots']]}/>{toggle}</div>
 {matches.length?cards(matches):<div className="blank"><h2>No matching lobbies</h2><button className="outline" onClick={reset}>Show all lobbies</button></div>}
 </>}
 {!home&&!browse&&<>
 <div className="groupTabs">{Object.keys(groups).map(k=><button key={k} aria-pressed={tab===k} onClick={()=>changeTab(k)}>{k} <small>{groups[k].length}</small></button>)}{toggle}</div>
 {groups[tab].length?cards(groups[tab]):<div className="blank"><I n="calendar" s={34}/><h2>{({Upcoming:'No upcoming games',Waitlists:'No active waitlists',Hosting:'You’re not hosting any games',History:'No past games yet'})[tab]}</h2><Link className="outline" to="/lobbies">Discover lobbies</Link></div>}
 </>}
 </>}
 <div className="campusFoot"><Link to="/discover"><I n="layers"/> Browse sports</Link>{(!user||(user.authSource==='api'?canAccess(user,'coordinator'):allowed(db,uid,'coordinator')))&&<Link to="/coordinator">Coordinator{!user?' demo':''} <I n="diag" s={15}/></Link>}{(!user||(user.authSource==='api'?canAccess(user,'admin'):allowed(db,uid,'admin')))&&<Link to="/admin">Administrator{!user?' demo':''} <I n="diag" s={15}/></Link>}</div>
 </div>

 {message&&<div className="toast" role="status"><I n="check"/>{message}</div>}
 </div>
}
