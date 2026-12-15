import React,{useEffect,useLayoutEffect,useRef,useState} from 'react';
import {Link,Navigate,useSearchParams,useNavigate} from 'react-router-dom';
import {auth} from './accounts.js';
import {appendGames,createGamesClient,selectGames,gameTime,openSeats,isUpcoming} from './games-api.mjs';
import './campus.css';
import StudentCommitments from './StudentCommitments.jsx';
const games=createGamesClient(auth);
const gateMessage='Lobby creation and joining are currently unavailable. You can still browse games.';
function Art({name}){
 const photo=window.unisport.photos.find(p=>p.name.toLowerCase()===name.toLowerCase());
 return photo?<img className="sportPhoto" src={photo.url} alt=""/>:<div className="sportFallback" aria-hidden="true">{name.slice(0,1)}</div>;
}
function Card({game,onOpen}){
 return <button className="gameCard" onClick={()=>onOpen(game.id)}><div className="gameArt"><Art name={game.sport.name}/><span className="frost"><i/>{game.status.replaceAll('_',' ')}{game.is_owner?' · Hosting':''}</span></div><div className="gameInfo"><div className="cardTop"><strong>{game.sport.name}</strong><span>{game.game_format.name}</span></div><div className="facts"><span>{gameTime(game.scheduled_start_at)} IST</span></div><div className="cardBottom"><span>{game.confirmed_player_count}/{game.target_player_count} players</span><span>{openSeats(game)} open seats</span><b aria-hidden="true">↗</b></div></div></button>;
}
export default function StudentPages({page,user,Brand}){
 const home=page==='dashboard',mine=page==='games',nav=useNavigate();
 const select=id=>nav('/lobby/'+id);
 const [params,setParams]=useSearchParams(),sport=params.get('sport')||'',sportName=params.get('sportName')||'',status=params.get('status')||'CONFIRMED';
 const [catalog,setCatalog]=useState([]),[catalogError,setCatalogError]=useState(''),[catalogRetry,retryCatalog]=useState(0);
 const [state,set]=useState({items:[],cursor:null,loading:true,error:null}),[refresh,reload]=useState(0);
 const [query,setQuery]=useState(''),[date,setDate]=useState(''),[availability,setAvailability]=useState(''),[sort,setSort]=useState('soon'),[list,setList]=useState(false);
 const serial=useRef(0);
 useEffect(()=>{if(!sportName||!catalog.length)return;const match=catalog.find(s=>s.name.toLowerCase()===sportName.toLowerCase());const next=new URLSearchParams(params);next.delete('sportName');if(match)next.set('sport',match.id);setParams(next,{replace:true});},[sportName,catalog]);
 useLayoutEffect(()=>{window.unisport.setPage(false);document.title=(home?'Dashboard':mine?'My hosting':'Discover lobbies')+' · UniSport AI';window.scrollTo(0,0);},[page]);
 useEffect(()=>{if(!user)return;let active=true;setCatalogError('');games.sports().then(items=>{if(active)setCatalog(items);}).catch(e=>{if(active)setCatalogError(e.message);});return()=>{active=false;};},[user?.id,catalogRetry]);
 useEffect(()=>{
  if(!user)return;
  const request=++serial.current;set({items:[],cursor:null,loading:true,error:null});
  games.list({sport:home||mine?'':sport,status:home||mine?'':status}).then(data=>{if(request===serial.current)set({items:data.items,cursor:data.next_cursor,loading:false,error:null});}).catch(error=>{if(request===serial.current)set({items:[],cursor:null,loading:false,error});});
  return()=>{serial.current++;};
 },[sport,status,home,mine,refresh,user?.id]);
 async function more(){
  if(state.loading||!state.cursor)return;const request=serial.current;set(s=>({...s,loading:true,error:null}));
  try{const data=await games.list({sport:home||mine?'':sport,status:home||mine?'':status,cursor:state.cursor});if(request===serial.current)set(s=>({...s,items:appendGames(s.items,data.items),cursor:data.next_cursor,loading:false}));}
  catch(error){if(request===serial.current)set(s=>({...s,loading:false,error}));}
 }
 function filter(key,value){const next=new URLSearchParams(params);if(value)next.set(key,value);else next.delete(key);setParams(next);}
 function reset(){setParams({});setQuery('');setDate('');setAvailability('');setSort('soon');}
 const upcoming=state.items.filter(g=>isUpcoming(g)),hosting=state.items.filter(g=>g.is_owner),hero=upcoming.find(g=>g.is_owner)||upcoming[0];
 const matches=home?upcoming.filter(g=>openSeats(g)>0).slice(0,6):mine?hosting:selectGames(state.items,{query,date,availability,sort});
 const cardGrid=rows=><div className={'gameGrid '+(list?'asList':'')}>{rows.map(game=><Card key={game.id} game={game} onOpen={select}/>)}</div>;
 if(!user)return <Navigate to="/login" replace/>;
 return <div className="campus liveCampus"><div className="campusBar"><Brand/><nav className="tabs" aria-label="Student navigation"><Link to="/dashboard" aria-current={home?'page':undefined}>Dashboard</Link><Link to="/lobbies" aria-current={!home&&!mine?'page':undefined}>Lobbies</Link><Link to="/games" aria-current={mine?'page':undefined}>My hosting</Link></nav><div className="accountTools"><Link className="orb" to="/notifications" aria-label="Notifications"><svg aria-hidden="true" width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6"><path d="M5 10a7 7 0 0 1 14 0c0 6 2 6 2 8H3c0-2 2-2 2-8M10 21h4"/></svg></Link><Link className="initials" to="/profile" aria-label="Your profile">{user.name.split(/\s+/).slice(0,2).map(n=>n[0]).join('')}</Link></div></div>
 <div className="campusContent"><div className="pageHead"><div><h1>{home?'Hi, '+user.name.split(' ')[0]:mine?'My hosting':'Discover lobbies'}<em>.</em></h1><p className="subhead">{home?'Your campus. Your next game.':mine?'Games where you are the current owner.':'Find your next game on campus.'} All times are campus time (IST).</p></div><div className="liveControls"><Link className="outline" to="/create">Create lobby</Link><button className="outline" disabled={state.loading} onClick={()=>reload(n=>n+1)}>Refresh</button></div></div>
 <div className="authStatus" role="note">{gateMessage}</div>
 {home&&<div className="overview">{hero?<section className="feature"><Art name={hero.sport.name}/><div className="film"/><div className="featureTop"><span className="frost">{hero.is_owner?'Your next hosted game':'Upcoming campus game'}</span></div><div className="featureCopy"><div className="featureTitle">{hero.sport.name}</div><div className="featureMeta">{gameTime(hero.scheduled_start_at)} IST · {hero.game_format.name}</div><button className="viewGame" onClick={()=>select(hero.id)}>View lobby ↗</button></div></section>:<section className="schedule"><h2>Find your next game</h2><p className="subhead">{state.loading?'Loading campus games…':state.error?'Campus games could not be loaded.':'No upcoming games in the loaded results.'}</p><Link className="outline" to="/lobbies">Discover lobbies</Link></section>}
 <section className="schedule"><div className="line"><h2>Your hosting</h2><Link to="/games">View all ↗</Link></div>{hosting.filter(g=>['CONFIRMED','IN_PROGRESS'].includes(g.status)).slice(0,3).map(game=><button className="scheduleRow" key={game.id} onClick={()=>select(game.id)}><span>{game.sport.name}<small>{gameTime(game.scheduled_start_at)} IST</small></span></button>)}<p className="subhead">{state.loading?'Loading…':state.error?'Hosting information could not be loaded.':`${hosting.length} hosted games in loaded results${state.cursor?' · more results available':''}.`}</p></section></div>}
 {home&&<StudentCommitments user={user} revision={refresh}/>}
 {!home&&!mine&&<><div className="filterBar"><label className="searchBox"><input type="search" aria-label="Search loaded lobbies" placeholder="Search loaded sports or formats" value={query} onChange={e=>setQuery(e.target.value)}/></label><label className="choice"><span className="sr-only">Sport</span><select aria-label="Sport" value={sport} onChange={e=>filter('sport',e.target.value)}><option value="">All sports</option>{catalog.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}</select></label><label className="choice"><select aria-label="Lobby status" value={status} onChange={e=>filter('status',e.target.value)}>{['CONFIRMED','IN_PROGRESS','COMPLETED','CANCELLED','CLOSED','ENDED_EARLY'].map(s=><option key={s} value={s}>{s.replaceAll('_',' ')}</option>)}</select></label><label className="choice">Date <input aria-label="Campus date" type="date" value={date} onChange={e=>setDate(e.target.value)}/></label><label className="choice"><select aria-label="Availability" value={availability} onChange={e=>setAvailability(e.target.value)}><option value="">Any availability</option><option value="open">Upcoming open seats</option><option value="full">Full lobbies</option></select></label></div>{catalogError&&<div role="alert" className="authStatus">Sport filters could not load: {catalogError} <button onClick={()=>retryCatalog(n=>n+1)}>Retry sports</button></div>}</>}
 <div className="sectionHead"><h2>{home?'Upcoming open lobbies':mine?'Hosted games':`${matches.length} matching loaded lobbies`}</h2>{home?<Link to="/lobbies">View all →</Link>:<div className="liveControls">{!mine&&<><button className="clear" onClick={reset}>Clear filters</button><select aria-label="Sort loaded lobbies" value={sort} onChange={e=>setSort(e.target.value)}><option value="soon">Soonest first</option><option value="spots">Most spots</option></select></>}<button className="outline" aria-pressed={list} onClick={()=>setList(v=>!v)}>{list?'Grid view':'List view'}</button></div>}</div>
 {state.error&&<div className="authStatus" role="alert">{state.error.message} <button className="outline" onClick={()=>state.items.length&&state.cursor?more():reload(n=>n+1)}>Retry</button></div>}
 {state.loading&&<div className="authStatus" role="status">Loading lobbies…</div>}
 {cardGrid(matches)}
 {!state.loading&&!state.error&&!matches.length&&<div className="blank"><h2>{mine?'No hosted games in these results':'No matching lobbies in these results'}</h2><p>Try another filter{state.cursor?' or load more games':''}.</p>{!home&&!mine&&<button className="outline" onClick={reset}>Clear filters</button>}</div>}
 <div className="livePagination"><p className="subhead">{state.items.length} games loaded{state.cursor?' · More games available':state.loading?'':' · End of results'}. Search, date and availability apply to loaded games.</p>{state.cursor&&<button className="outline" disabled={state.loading} onClick={more}>Load more games</button>}</div>
 <div className="campusFoot"><Link to="/profile">Your university account ↗</Link><Link to="/cases">My attendance cases ↗</Link>{user.role==='SPORTS_COORDINATOR'&&<Link to="/coordinator">Coordinator dashboard ↗</Link>}</div></div></div>;
}
