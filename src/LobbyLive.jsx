import React,{useEffect,useLayoutEffect,useRef,useState} from 'react';
import {Link,Navigate,useNavigate,useParams} from 'react-router-dom';
import {auth} from './accounts.js';
import {createGamesClient,gameTime,openSeats} from './games-api.mjs';
import {createLobbyClient,lobbyGate,gateNotice,lobbyPermissions,offerRemaining,remainingLabel,validateDraft} from './lobby-api.mjs';
import './campus.css';
import {LobbyAttendance} from './AttendanceLive.jsx';
const games=createGamesClient(auth),lobbies=createLobbyClient(auth);
function Layout({user,Brand,title,children}){
 useLayoutEffect(()=>{window.unisport.setPage(false);document.title=title+' · UniSport AI';window.scrollTo(0,0);},[title]);
 return <div className="campus liveCampus"><div className="campusBar"><Brand/><nav className="tabs"><Link to="/dashboard">Dashboard</Link><Link to="/lobbies">Lobbies</Link><Link to="/games">My hosting</Link></nav><Link className="initials" to="/profile" aria-label="Your profile">{user.name.slice(0,1)}</Link></div><div className="campusContent"><div className="pageHead"><div><Link to="/lobbies">← All lobbies</Link><h1>{title}<em>.</em></h1></div></div>{children}<div className="campusFoot">Campus time · IST</div></div></div>;
}
export function LobbyCreate({user,Brand}){
 const nav=useNavigate(),[catalog,setCatalog]=useState([]),[slots,setSlots]=useState([]),[sport,setSport]=useState(''),[loading,load]=useState(true),[busy,wait]=useState(false),[errors,setErrors]=useState({}),[retry,again]=useState(0);
 const [values,setValues]=useState({game_format_id:'',starting_slot_id:'',extension_minutes:0,target_player_count:''});
 useEffect(()=>{if(!user)return;let active=true;load(true);games.sports().then(data=>{if(active){setCatalog(data);setErrors({});load(false);}}).catch(error=>{if(active){setErrors({form:error.message});load(false);}});return()=>{active=false;};},[user?.id,retry]);
 const formats=catalog.find(s=>s.id===sport)?.game_formats||[],format=formats.find(f=>f.id===values.game_format_id);
 const change=(key,value)=>{setValues(v=>({...v,[key]:value}));setErrors({});};
 async function timetable(){
  if(!lobbyGate.create||busy)return; // A slot refresh is a write-capable server operation.
  wait(true);try{setSlots((await lobbies.slots()).items);}catch(e){setErrors({form:e.message});}finally{wait(false);}
 }
 async function submit(e){
  e.preventDefault();if(!lobbyGate.create||busy)return;
  const errors=validateDraft(values,format,slots);setErrors(errors);if(Object.keys(errors).length)return;
  wait(true);try{const result=await lobbies.create(values);nav('/lobby/'+result.id,{replace:true});}catch(error){setErrors({...error.fields,form:error.message+' Refresh availability before trying again.'});}finally{wait(false);}
 }
 if(!user)return <Navigate to="/login" replace/>;
 return <Layout {...{user,Brand}} title="Create lobby"><div className="lobbyColumns"><section className="schedule"><h2>Set up your game</h2><p className="authStatus">{gateNotice}</p>{user.role!=='STUDENT'&&<p className="subhead">Only students can create lobbies.</p>}
 <form className="liveForm" onSubmit={submit} aria-busy={busy} noValidate>
 <label>Sport<select value={sport} disabled={loading||busy} onChange={e=>{setSport(e.target.value);setValues(v=>({...v,game_format_id:'',target_player_count:''}));}}><option value="">Choose a sport</option>{catalog.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}</select></label>
 <label>Format<select value={values.game_format_id} disabled={!sport||busy} onChange={e=>{const f=formats.find(f=>f.id===e.target.value);setValues(v=>({...v,game_format_id:e.target.value,target_player_count:f?.min_players||''}));setErrors({});}}><option value="">Choose a format</option>{formats.map(f=><option value={f.id} key={f.id}>{f.name} · {f.min_players}–{f.max_players} players</option>)}</select></label>
 {errors.game_format_id&&<p className="error">{errors.game_format_id}</p>}
 <label>Total players, including you<input type="number" min={format?.min_players||1} max={format?.max_players} value={values.target_player_count} onChange={e=>change('target_player_count',e.target.value)} disabled={!format||busy}/></label>{errors.target_player_count&&<p className="error">{errors.target_player_count}</p>}
 <label>Extra playing time<select value={values.extension_minutes} onChange={e=>change('extension_minutes',Number(e.target.value))} disabled={busy}>{[0,15,30,45].map(n=><option key={n} value={n}>{n?`+${n} minutes`:'No extension'}</option>)}</select></label>
 <button type="button" className="outline" onClick={timetable} disabled={!lobbyGate.create||busy||user.role!=='STUDENT'}>Refresh campus timetable</button>
 <label>Campus slot<select value={values.starting_slot_id} onChange={e=>change('starting_slot_id',e.target.value)} disabled={!slots.length||busy}><option value="">Timetable unavailable while booking is paused</option>{slots.filter(s=>s.status==='AVAILABLE').map(s=><option key={s.id} value={s.id}>{s.campus_date} · {s.start_time}–{s.end_time} IST</option>)}</select></label>{errors.starting_slot_id&&<p className="error">{errors.starting_slot_id}</p>}
 {errors.form&&<div className="error" role="alert">{errors.form} {!catalog.length&&<button type="button" className="outline" onClick={()=>again(n=>n+1)}>Retry sports</button>}</div>}
 <button className="solid" disabled={!lobbyGate.create||busy||user.role!=='STUDENT'}>Create lobby</button></form></section><aside className="schedule"><h2>A game worth showing up for</h2><p className="subhead">Your creator identity stays with the game. Current ownership can change through a shared claim window.</p><p className="subhead">You can own at most two active games. The server checks capacity, schedule conflicts and restrictions before confirming a booking.</p><p className="subhead">Timetable refresh is paused along with booking. No slots are generated when this page opens.</p></aside></div></Layout>;
}
function Confirm({action,busy,error,onCancel,onSubmit}){
 const ref=useRef(null),[reason,setReason]=useState('');
 useLayoutEffect(()=>{const dialog=ref.current;dialog.showModal();return()=>dialog.close();},[]);
 const copy={leave:['Leave this game?','You can leave more than four hours before the start. Undo Leave remains unavailable while claims are paused.'],remove:['Leave the waitlist?','You will give up your place and any current seat offer.'],cancel:['Cancel this game?','Cancellation affects everyone in the lobby and adds 1 penalty point more than four hours before start, or 2 points within four hours.'],relinquish:['Open ownership claims?','Eligible confirmed players share a claim window of up to 10 minutes, capped at game start. You stay owner until a claim succeeds. If nobody claims, the game closes. If nobody is eligible, it can close immediately.']};
 const [title,description]=copy[action];
 return <dialog className="campusModal" ref={ref} aria-label={title} onCancel={e=>{if(busy)e.preventDefault();else onCancel();}}><div className="modalBody"><h2>{title}</h2><p>{description}</p><form className="liveForm" onSubmit={e=>{e.preventDefault();onSubmit(reason);}}>{['cancel','relinquish'].includes(action)&&<label>Reason{action==='cancel'?' (optional)':''}<textarea required={action==='relinquish'} maxLength={1000} value={reason} onChange={e=>setReason(e.target.value)} disabled={busy}/></label>}{error&&<p role="alert" className="error">{error}</p>}<div className="liveControls"><button type="button" className="outline" disabled={busy} onClick={onCancel}>Keep current state</button><button className="solid" disabled={busy||action==='relinquish'&&!reason.trim()}>{busy?'Submitting…':'Confirm'}</button></div></form></div></dialog>;
}
export function LobbyDetails(props){
 const {id}=useParams();
 return <LobbyDetailContent key={id} {...props} id={id}/>;
}
function LobbyDetailContent({user,Brand,id}){
 const [state,set]=useState({loading:true}),[now,tick]=useState(Date.now),[action,confirm]=useState(null),[busy,wait]=useState(false),[error,fail]=useState(''),[message,tell]=useState(''),[recovery,setRecovery]=useState(null);
 const request=useRef(0),working=useRef(false);
 async function refresh(quiet=false){
  const seq=++request.current;if(!quiet)set(s=>({...s,loading:true}));
  const [detail,ownership,waitlist]=await Promise.allSettled([games.detail(id),['STUDENT','SPORTS_COORDINATOR'].includes(user.role)?lobbies.ownership(id):Promise.resolve(null),user.role==='STUDENT'?lobbies.waitlist(id):Promise.resolve(null)]);
  if(seq!==request.current)return;
  if(detail.status==='rejected'){set({loading:false,error:detail.reason});return;}
  set({loading:false,game:detail.value,ownership:ownership.status==='fulfilled'?ownership.value:ownership.reason.status===403?{denied:true}:null,
   ownershipError:ownership.status==='rejected'&&ownership.reason.status!==403?ownership.reason.message:null,
   waitlist:waitlist.status==='fulfilled'?waitlist.value:null,waitlistError:waitlist.status==='rejected'?waitlist.reason.message:null});
 }
 useEffect(()=>{if(!user)return;refresh();const timer=setInterval(()=>{tick(Date.now());},1000),poll=setInterval(()=>{if(!working.current)refresh(true);},15000);return()=>{request.current++;clearInterval(timer);clearInterval(poll);};},[id,user?.id]);
 async function mutate(reason){
  if(working.current)return;working.current=true;wait(true);fail('');tell('');
  try{
   const result=await({leave:()=>lobbies.leave(id),remove:()=>lobbies.removeWaitlist(id),cancel:()=>lobbies.cancel(id,reason),relinquish:()=>lobbies.relinquish(id,reason)})[action]();
   if(action==='leave'&&result.leave_event_id)setRecovery({event:result.leave_event_id,deadline:result.undo_leave_deadline,request:crypto.randomUUID()});
   confirm(null);tell('Saved. Refreshing the latest lobby state…');await refresh(true);
  }catch(e){fail(e.message+' Refresh the lobby before attempting another change.');await refresh(true);}
  finally{working.current=false;wait(false);}
 }
 async function gatedAction(kind){
  if(!lobbyGate[kind]||working.current)return;
  working.current=true;wait(true);fail('');tell('');
  try{
   const operations={join:()=>lobbies.join(id),waitlistJoin:()=>lobbies.waitlistJoin(id),seatClaim:()=>lobbies.claimSeat(id,state.waitlist.offer.id),ownershipClaim:()=>lobbies.claimOwnership(id,state.ownership.offer.id),undoLeave:()=>lobbies.undoLeave(id,recovery.event,recovery.request)};
   await operations[kind]();if(kind==='undoLeave')setRecovery(null);
   tell('Saved. Refreshing the latest lobby state…');await refresh(true);
  }catch(e){fail(e.message+' Refresh before trying again.');await refresh(true);}
  finally{working.current=false;wait(false);}
 }
 if(!user)return <Navigate to="/login" replace/>;
 const game=state.game,permissions=game?lobbyPermissions(game,state.ownership,user,now):{},seatSeconds=offerRemaining(state.waitlist?.offer,now),ownerSeconds=offerRemaining(state.ownership?.offer,now);
 return <Layout {...{user,Brand}} title={game?game.sport.name+' lobby':'Lobby details'}><div className="liveControls"><button className="outline" disabled={busy||state.loading} onClick={()=>{fail('');refresh();}}>Refresh lobby</button></div>{state.loading&&<p className="authStatus" role="status">Loading lobby…</p>}{state.error&&<p className="authStatus" role="alert">{state.error.status===404?'This lobby is no longer available.':state.error.message}</p>}{message&&<p className="authStatus" role="status">{message}</p>}
 {game&&<><p className="authStatus">{gateNotice}</p><div className="lobbyColumns"><section className="schedule"><h2>{game.game_format.name}</h2><dl className="profileDetails"><dt>Status</dt><dd>{game.status.replaceAll('_',' ')}</dd><dt>Start · IST</dt><dd>{gameTime(game.scheduled_start_at)}</dd><dt>End · IST</dt><dd>{game.actual_end_at?gameTime(game.actual_end_at):'Not recorded for this legacy game'}</dd><dt>Players</dt><dd>{game.confirmed_player_count}/{game.target_player_count} confirmed · {openSeats(game)} open seats</dd><dt>Your relationship</dt><dd>{game.is_owner?'Current owner':permissions.member?'Confirmed participant':'Participation not confirmed'}{game.is_creator?' · Original creator':''}</dd></dl>
 <div className="liveControls"><button className="solid" disabled={!lobbyGate.join||busy} onClick={()=>gatedAction('join')}>Join game</button>{permissions.leave&&<button className="outline" disabled={busy} onClick={()=>confirm('leave')}>Leave game</button>}{permissions.owner&&<button className="outline" disabled={!permissions.cancel||busy} onClick={()=>confirm('cancel')}>Cancel game</button>}</div>
 {permissions.owner&&<p className="subhead">Owners cannot leave directly. Use cancellation or the ownership workflow.</p>}{permissions.member&&!permissions.owner&&!permissions.leave&&<p className="subhead">Leaving is unavailable within four hours of the start or after the game is no longer confirmed.</p>}
 {recovery&&<div className="authStatus">{Date.parse(recovery.deadline)>now?'Undo window: '+remainingLabel(Math.ceil((Date.parse(recovery.deadline)-now)/1000)):'Undo window expired.'}<button className="outline" disabled={!lobbyGate.undoLeave||busy||Date.parse(recovery.deadline)<=now} onClick={()=>gatedAction('undoLeave')}>Undo Leave unavailable</button></div>}
 </section><aside><section className="schedule"><h2>Waitlist</h2>{state.waitlistError?<p role="alert">{state.waitlistError}</p>:state.waitlist?<><p className="subhead">Your status: {state.waitlist.status.replaceAll('_',' ')}</p>{seatSeconds>0&&<p className="authStatus" role="timer">Shared seat offer · {remainingLabel(seatSeconds)} remaining. The first eligible claim wins; a place is not reserved for you.</p>}{state.waitlist.offer&&!seatSeconds&&<p>Seat offer expired. Refresh for the latest state.</p>}<div className="liveControls"><button className="outline" disabled={!lobbyGate.waitlistJoin||busy} onClick={()=>gatedAction('waitlistJoin')}>Join waitlist</button>{state.waitlist.status==='WAITING'&&<button className="outline" disabled={busy} onClick={()=>confirm('remove')}>Leave waitlist</button>}{seatSeconds>0&&<button className="solid" disabled={!lobbyGate.seatClaim||busy} onClick={()=>gatedAction('seatClaim')}>Claim seat unavailable</button>}</div></>:<p className="subhead">Waitlist controls are available to students.</p>}</section>
 <section className="schedule ownershipPanel"><h2>Ownership</h2>{state.ownershipError?<p role="alert">{state.ownershipError}</p>:<><p className="subhead">{state.ownership?.denied?'Ownership offers are visible to confirmed players.':'Eligible confirmed players share a 10-minute claim window. You may own at most two active games; the server checks this limit.'}</p>{state.ownership?.offer&&<p className="authStatus" role="timer">{ownerSeconds?'Shared ownership offer · '+remainingLabel(ownerSeconds)+' remaining':'Offer expired or resolved. Refresh for current state.'}</p>}{permissions.owner&&<button className="outline" disabled={!permissions.relinquish||busy||!state.ownership||state.ownership.denied} onClick={()=>confirm('relinquish')}>Open ownership claims</button>}{permissions.claim&&<button className="solid" disabled={!lobbyGate.ownershipClaim||busy} onClick={()=>gatedAction('ownershipClaim')}>Claim ownership unavailable</button>}</>}</section></aside></div>{error&&!action&&<p className="error" role="alert">{error}</p>}<LobbyAttendance key={id+user.id} gameId={id} user={user}/></>}
 {action&&<Confirm key={action} {...{action,busy,error}} onCancel={()=>{confirm(null);fail('');}} onSubmit={mutate}/>}</Layout>;
}
