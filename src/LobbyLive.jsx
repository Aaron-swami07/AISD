import React,{useEffect,useLayoutEffect,useRef,useState} from 'react';
import {Link,Navigate,useNavigate,useParams} from 'react-router-dom';
import {auth} from './accounts.js';
import {createGamesClient,gameTime,openSeats} from './games-api.mjs';
import {createLobbyClient,lobbyGate,gateNotice,lobbyPermissions,offerRemaining,remainingLabel,validateDraft} from './lobby-api.mjs';
import './campus.css';
import {LobbyAttendance} from './AttendanceLive.jsx';
import {isDemoLobby} from './demo-lobbies.mjs';
import {CampusHeader,Icon,SportVisual,CapacityMeter} from './LiquidUI.jsx';
import {bookableSlots,slotBookingError,campusSlotStart} from './slot-availability.mjs';
const games=createGamesClient(auth),lobbies=createLobbyClient(auth);
function Layout({user,Brand,title,children,compact=false,actions}){
 useLayoutEffect(()=>{window.unisport.setPage(false);document.title=title+' · UniSport AI';window.scrollTo(0,0);},[title]);
 return <div className="campus liveCampus liquidCampus"><CampusHeader {...{user,Brand}} active="lobbies"/><div className="campusContent"><div className="lobbyPage"><div className="crumbs"><Link className="backLink" to="/lobbies"><Icon name="prev" size={17}/>All lobbies</Link>{actions}</div><div className={compact?'pageHead detailHeading':'pageHead'}><div><h1 className={compact?'sr-only':undefined}>{title}<em>.</em></h1>{!compact&&<p className="subhead">Your sport. Your people. Your next game.</p>}</div></div>{children}<div className="campusFoot"><span>Campus time · IST</span><Link to="/games">My hosting <Icon name="diagonal" size={15}/></Link></div></div></div></div>;
}
export function LobbyCreate({user,Brand}){
 const nav=useNavigate(),[catalog,setCatalog]=useState([]),[slots,setSlots]=useState([]),[sport,setSport]=useState(''),[loading,load]=useState(true),[busy,wait]=useState(false),[errors,setErrors]=useState({}),[retry,again]=useState(0);
 const [values,setValues]=useState({game_format_id:'',starting_slot_id:'',extension_minutes:0,target_player_count:''});
 const [now,tick]=useState(Date.now),[timetableLoaded,markTimetableLoaded]=useState(false);
 useEffect(()=>{const timer=setInterval(()=>tick(Date.now()),15000);return()=>clearInterval(timer);},[]);
 const availableSlots=bookableSlots(slots,Number(values.extension_minutes),now);
 useEffect(()=>{
  if(!values.starting_slot_id)return;
  const error=slotBookingError(slots.find(s=>s.id===values.starting_slot_id),slots,Number(values.extension_minutes),now);
  if(error){setValues(v=>v.starting_slot_id===values.starting_slot_id?{...v,starting_slot_id:''}:v);setErrors(e=>({...e,starting_slot_id:error}));}
 },[slots,values.starting_slot_id,values.extension_minutes,now]);
 useEffect(()=>{
  if(!user)return;let active=true;load(true);
  const timetable=user.role==='STUDENT'&&lobbyGate.create?lobbies.slots():Promise.resolve(null);
  Promise.allSettled([games.sports(),timetable]).then(([catalog,slots])=>{
   if(!active)return;const problems=[];
   if(catalog.status==='fulfilled')setCatalog(catalog.value);else problems.push(catalog.reason.message);
   if(slots.status==='fulfilled'&&slots.value){setSlots(slots.value.items);tick(Date.now());markTimetableLoaded(true);}
   else if(slots.status==='rejected')problems.push(slots.reason.message);
   setErrors(problems.length?{form:problems.join(' ')}:{});load(false);
  });
  return()=>{active=false;};
 },[user?.id,user?.role,retry]);
 const formats=catalog.find(s=>s.id===sport)?.game_formats||[],format=formats.find(f=>f.id===values.game_format_id);
 const change=(key,value)=>{setValues(v=>({...v,[key]:value}));setErrors({});};
 async function timetable(){
  if(!lobbyGate.create||busy||loading||user?.role!=='STUDENT')return; // This endpoint can generate timetable rows.
  wait(true);setErrors({});try{setSlots((await lobbies.slots()).items);tick(Date.now());markTimetableLoaded(true);}catch(e){setErrors({form:e.message});}finally{wait(false);}
 }
 async function submit(e){
  e.preventDefault();if(!lobbyGate.create||busy||loading||user?.role!=='STUDENT')return;
  const errors=validateDraft(values,format,slots);setErrors(errors);if(Object.keys(errors).length)return;
  wait(true);try{const result=await lobbies.create(values);nav('/lobby/'+result.id,{replace:true});}
  catch(error){
   const uncertain=!error.status||error.status>=500;
   setErrors({...error.fields,uncertain,form:uncertain?error.message+' Check My hosting before retrying: the creation result may be unknown.':error.message});
   if(error.status===409&&/selected slot|required extension slot/i.test(error.message)){
    setValues(v=>({...v,starting_slot_id:''}));
    try{setSlots((await lobbies.slots()).items);tick(Date.now());markTimetableLoaded(true);}catch{/* Keep the original rejection visible; never retry creation automatically. */}
   }
  }finally{wait(false);}
 }
 if(!user)return <Navigate to="/login" replace/>;
 const chosenSport=catalog.find(item=>item.id===sport),chosenSlot=slots.find(item=>item.id===values.starting_slot_id);
 return <Layout {...{user,Brand}} title="Create lobby"><form className="buildGrid" onSubmit={submit} aria-busy={busy||loading} noValidate>
 <section className="glassPanel formBlock"><h2>Game setup</h2><p>Choose a sport and bring your campus together.</p>{user.role!=='STUDENT'&&<p className="error">Only students can create lobbies.</p>}<div className="liveForm setupForm"><div className="fieldSet">
 <label>Sport<select value={sport} disabled={loading||busy} onChange={e=>{setSport(e.target.value);setValues(v=>({...v,game_format_id:'',target_player_count:''}));}}><option value="">Choose a sport</option>{catalog.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}</select></label>
 <label>Format<select value={values.game_format_id} disabled={!sport||busy} onChange={e=>{const f=formats.find(f=>f.id===e.target.value);setValues(v=>({...v,game_format_id:e.target.value,target_player_count:f?.min_players||''}));setErrors({});}}><option value="">Choose a format</option>{formats.map(f=><option value={f.id} key={f.id}>{f.name} · {f.min_players}–{f.max_players} players</option>)}</select></label>
 <label>Total players, including you<input type="number" min={format?.min_players||1} max={format?.max_players} value={values.target_player_count} onChange={e=>change('target_player_count',e.target.value)} disabled={!format||busy}/></label>
 <label>Extra playing time<select value={values.extension_minutes} onChange={e=>change('extension_minutes',Number(e.target.value))} disabled={busy}>{[0,15,30,45].map(n=><option key={n} value={n}>{n?`+${n} minutes`:'No extension'}</option>)}</select></label>
 </div>{errors.game_format_id&&<p className="error">{errors.game_format_id}</p>}{errors.target_player_count&&<p className="error">{errors.target_player_count}</p>}<div className="ruleLine"/><div className="line"><h2>Schedule</h2><Icon name="calendar" size={22}/></div><p>Pick a real campus slot. You'll join automatically as host.</p>
 <label className="slotField">Campus slot<select value={values.starting_slot_id} onChange={e=>change('starting_slot_id',e.target.value)} disabled={!availableSlots.length||busy} aria-describedby="slotBookingHelp"><option value="">{loading?'Loading campus timetable…':!timetableLoaded?'Refresh timetable to load slots':availableSlots.length?'Choose an available campus slot':'No bookable slots for this selection'}</option>{availableSlots.map(s=><option key={s.id} value={s.id}>{s.campus_date} · {s.start_time}–{s.end_time} IST</option>)}</select></label>
 <p id="slotBookingHelp">Only starts more than four hours from now are shown. Extra playing time also requires the next consecutive campus slot.</p>{timetableLoaded&&!availableSlots.length&&<p className="authStatus" role="status">No bookable slots match this selection. Try no extension or refresh the timetable for current availability.</p>}{errors.starting_slot_id&&<p className="error" role="alert">{errors.starting_slot_id}</p>}
 <button type="button" className="outline" onClick={timetable} disabled={!lobbyGate.create||busy||loading||user.role!=='STUDENT'}><Icon name="clock"/>{loading?'Loading campus timetable…':'Refresh campus timetable'}</button>
 </div></section>
 <aside className="glassPanel sidePanel"><SportVisual sport={chosenSport?.name||'Football'} format={format?.name||'Choose your format'} tag="Live preview"/><div className="panelPad"><div className="draftSummary"><span><Icon name="calendar"/>{chosenSlot?gameTime(campusSlotStart(chosenSlot))+' IST':'Choose a campus slot'}</span><span><Icon name="clock"/>{values.extension_minutes?'1 hour + '+values.extension_minutes+' minutes':'1 hour of play'}</span><span><Icon name="people"/>You join automatically as host</span></div>{format?<CapacityMeter confirmed={1} target={Number(values.target_player_count)||0} minimum={format.min_players}/>:<p className="subhead">Choose a format to see player limits.</p>}<p className="subhead">Reach the format's minimum before the readiness check. Your original creator identity stays with the game, even if ownership changes.</p>
 {errors.form&&<div className="error" role="alert">{errors.form} {errors.uncertain&&<Link to="/games">Check My hosting →</Link>} {!catalog.length&&<button type="button" className="outline" onClick={()=>again(n=>n+1)}>Retry sports</button>}</div>}
 <button className="solid wide" disabled={!lobbyGate.create||busy||loading||user.role!=='STUDENT'||!availableSlots.some(s=>s.id===values.starting_slot_id)}>{busy?'Creating…':'Create lobby'}<Icon name="next"/></button><small className="limit">Up to 2 active hosted games · Capacity and eligibility checked on booking</small></div></aside>
 </form></Layout>;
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
 return <Layout {...{user,Brand}} title={game?game.sport.name+' lobby':'Lobby details'} compact actions={<button className="outline" disabled={busy||state.loading} onClick={()=>{fail('');refresh();}}>Refresh lobby</button>}>{state.loading&&<p className="authStatus" role="status">Loading lobby…</p>}{state.error&&<p className="authStatus" role="alert">{state.error.status===404?'This lobby is no longer available.':state.error.message}</p>}{message&&<p className="authStatus" role="status">{message}</p>}
 {game&&<><p className="authStatus bookingNote"><Icon name="shield" size={15}/>{gateNotice}</p><div className="detailGrid"><div className="detailMain"><SportVisual sport={game.sport.name} format={game.game_format.name} tag={game.status.replaceAll('_',' ')}/><section className="glassPanel detailSummary"><h2>Game details</h2><CapacityMeter confirmed={game.confirmed_player_count} target={game.target_player_count} minimum={game.minimum_player_count}/>{isDemoLobby(game.id)&&<p className="authStatus">Demo lobby · Synthetic hosts for exploring the app. Normal joining and attendance rules apply.</p>}<dl className="profileDetails"><dt>Status</dt><dd>{game.status.replaceAll('_',' ')}</dd><dt>Start · IST</dt><dd>{gameTime(game.scheduled_start_at)}</dd><dt>End · IST</dt><dd>{game.actual_end_at?gameTime(game.actual_end_at):'Not recorded for this legacy game'}</dd><dt>Players</dt><dd>{game.confirmed_player_count}/{game.target_player_count} confirmed · {openSeats(game)} open seats</dd><dt>Your relationship</dt><dd>{game.is_owner?'Current owner':permissions.member?'Confirmed participant':'Participation not confirmed'}{game.is_creator?' · Original creator':''}</dd></dl>
 <div className="liveControls"><button className="solid" disabled={!lobbyGate.join||!permissions.join||busy} onClick={()=>gatedAction('join')}>{permissions.owner?'You’re hosting':permissions.member?'Joined':openSeats(game)===0?'Lobby full':'Join game'}</button>{permissions.leave&&<button className="outline" disabled={busy} onClick={()=>confirm('leave')}>Leave game</button>}{permissions.owner&&<button className="outline" disabled={!permissions.cancel||busy} onClick={()=>confirm('cancel')}>Cancel game</button>}</div>
 {permissions.owner&&<p className="subhead">Owners cannot leave directly. Use cancellation or the ownership workflow.</p>}{permissions.member&&!permissions.owner&&!permissions.leave&&<p className="subhead">Leaving is unavailable within four hours of the start or after the game is no longer confirmed.</p>}
 {recovery&&<div className="authStatus">{Date.parse(recovery.deadline)>now?'Undo window: '+remainingLabel(Math.ceil((Date.parse(recovery.deadline)-now)/1000)):'Undo window expired.'}<button className="outline" disabled={!lobbyGate.undoLeave||busy||Date.parse(recovery.deadline)<=now} onClick={()=>gatedAction('undoLeave')}>Undo Leave unavailable</button></div>}
 </section></div><aside className="detailsSide"><section className="schedule"><h2>Waitlist</h2>{state.waitlistError?<p role="alert">{state.waitlistError}</p>:state.waitlist?<><p className="subhead">Your status: {state.waitlist.status.replaceAll('_',' ')}</p>{seatSeconds>0&&<p className="authStatus" role="timer">Shared seat offer · {remainingLabel(seatSeconds)} remaining. The first eligible claim wins; a place is not reserved for you.</p>}{state.waitlist.offer&&!seatSeconds&&<p>Seat offer expired. Refresh for the latest state.</p>}<div className="liveControls"><button className="outline" disabled={!lobbyGate.waitlistJoin||busy} onClick={()=>gatedAction('waitlistJoin')}>Join waitlist</button>{state.waitlist.status==='WAITING'&&<button className="outline" disabled={busy} onClick={()=>confirm('remove')}>Leave waitlist</button>}{seatSeconds>0&&<button className="solid" disabled={!lobbyGate.seatClaim||busy} onClick={()=>gatedAction('seatClaim')}>Claim seat unavailable</button>}</div></>:<p className="subhead">Waitlist controls are available to students.</p>}</section>
 <section className="schedule ownershipPanel"><h2>Ownership</h2>{state.ownershipError?<p role="alert">{state.ownershipError}</p>:<><p className="subhead">{state.ownership?.denied?'Ownership offers are visible to confirmed players.':'Eligible confirmed players share a 10-minute claim window. You may own at most two active games; the server checks this limit.'}</p>{state.ownership?.offer&&<p className="authStatus" role="timer">{ownerSeconds?'Shared ownership offer · '+remainingLabel(ownerSeconds)+' remaining':'Offer expired or resolved. Refresh for current state.'}</p>}{permissions.owner&&<button className="outline" disabled={!permissions.relinquish||busy||!state.ownership||state.ownership.denied} onClick={()=>confirm('relinquish')}>Open ownership claims</button>}{permissions.claim&&<button className="solid" disabled={!lobbyGate.ownershipClaim||busy} onClick={()=>gatedAction('ownershipClaim')}>Claim ownership unavailable</button>}</>}</section></aside></div>{error&&!action&&<p className="error" role="alert">{error}</p>}<LobbyAttendance key={id+user.id} gameId={id} user={user}/></>}
 {action&&<Confirm key={action} {...{action,busy,error}} onCancel={()=>{confirm(null);fail('');}} onSubmit={mutate}/>}</Layout>;
}
