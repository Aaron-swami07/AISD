import React,{useEffect,useLayoutEffect,useRef,useState} from 'react';
import {Link,Navigate} from 'react-router-dom';
import {auth} from './accounts.js';
import {createGamesClient,gameTime} from './games-api.mjs';
import {createOperationsClient,isCoordinator,mergeRows,notificationRows,attendanceOperations} from './operations-api.mjs';
import {CasesPanel,CoordinatorAttendance} from './AttendanceLive.jsx';
import './campus.css';
import './operations.css';
import {CampusHeader,Icon,WorkspaceHero} from './LiquidUI.jsx';
const operations=createOperationsClient(auth),games=createGamesClient(auth);
function Shell({user,Brand,title,children}){
 useLayoutEffect(()=>{window.unisport.setPage(false);document.title=title+' · UniSport AI';window.scrollTo(0,0);},[title]);
 return <div className="campus liveCampus liveOperations liquidCampus"><CampusHeader {...{user,Brand}} active={title==='Sports coordinator'?'coordinator':'notifications'}/><div className="campusContent ops"><div className="pageHead"><div><h1>{title}<em>.</em></h1><p className="subhead">Your university sports community · Campus time (IST)</p></div>{isCoordinator(user)&&title!=='Sports coordinator'&&<Link className="outline" to="/coordinator">Coordinator dashboard</Link>}</div>{children}<div className="campusFoot"><Link to="/profile">Your university account ↗</Link></div></div></div>;
}
export function NotificationsLive({user,Brand}){
 const [state,set]=useState({items:[],cursor:null,loading:true,error:''}),[refresh,reload]=useState(0),[query,Q]=useState(''),[filter,F]=useState('all'),[mutating,wait]=useState(null),[actionError,fail]=useState('');
 const serial=useRef(0),working=useRef(false);
 useEffect(()=>{if(!user)return;const request=++serial.current;set({items:[],cursor:null,loading:true,error:''});operations.inbox().then(data=>{if(request===serial.current)set({items:data.items,cursor:data.next_cursor,loading:false,error:''});}).catch(e=>{if(request===serial.current)set({items:[],cursor:null,loading:false,error:e.message});});return()=>{serial.current++;};},[refresh,user?.id]);
 async function more(){
  if(state.loading||!state.cursor||working.current)return;const request=serial.current;set(s=>({...s,loading:true,error:''}));
  try{const data=await operations.inbox({cursor:state.cursor});if(request===serial.current)set(s=>({...s,items:mergeRows(s.items,data.items),cursor:data.next_cursor,loading:false,error:''}));}
  catch(e){if(request===serial.current)set(s=>({...s,loading:false,error:e.message}));}
 }
 async function mark(note){
  if(working.current||state.loading)return;working.current=true;wait(note.id);fail('');const request=serial.current;
  try{const saved=await operations.markRead(note.id,!note.read_at);if(request===serial.current)set(s=>({...s,items:s.items.map(n=>n.id===saved.id?saved:n)}));}
  catch(e){fail(e.message+' Refresh the inbox to confirm its current state.');}
  finally{working.current=false;wait(null);}
 }
 if(!user)return <Navigate to="/login" replace/>;
 const rows=notificationRows(state.items,{query,filter}),unread=state.items.filter(n=>!n.read_at).length;
 return <Shell {...{user,Brand}} title="Notifications"><div className="opLayout"><WorkspaceHero tag="Your sports inbox" title={'Stay in the loop.\nShow up for your game.'} description="Game updates, shared offers and campus decisions, all in one place." sport="Football"/><div className="opStats"><div className="opBox"><span className="statLabel"><Icon name="bell"/>Unread in loaded messages</span><b>{state.loading||state.error?'—':unread}</b><small>Your latest updates</small></div><div className="opBox"><span className="statLabel"><Icon name="mail"/>Loaded notifications</span><b>{state.loading||state.error?'—':state.items.length}</b><small>{state.cursor?'More messages available':'Current loaded results'}</small></div></div></div><div className="liveControls"><button className="outline" disabled={state.loading||!!mutating} onClick={()=>{fail('');reload(n=>n+1);}}>Refresh inbox</button><span className="subhead">{unread} unread in {state.items.length} loaded notifications</span></div><div className="filterBar"><label className="searchBox"><Icon name="search"/><input type="search" aria-label="Search loaded notifications" placeholder="Search loaded notifications" value={query} onChange={e=>Q(e.target.value)}/></label><label className="choice"><select aria-label="Notification read status" value={filter} onChange={e=>F(e.target.value)}><option value="all">All messages</option><option value="unread">Unread</option><option value="read">Read</option></select></label></div>
 {state.loading&&<p className="authStatus" role="status">Loading notifications…</p>}{state.error&&<div className="authStatus" role="alert">{state.error} <button onClick={()=>state.items.length&&state.cursor?more():reload(n=>n+1)}>Retry</button></div>}{actionError&&<p className="authStatus" role="alert">{actionError}</p>}
 <section className="opBox inboxList" aria-label="Your notifications">{rows.map(note=><article className={'opRow '+(!note.read_at?'fresh':'')} key={note.id}><div className="opIcon"><Icon name={note.kind.startsWith('NO_SHOW_')?'shield':'bell'} size={20}/></div><div className="notificationCopy"><small>{gameTime(note.created_at)} IST · {note.kind.replaceAll('_',' ')}</small><h2>{note.title}</h2><p className="notificationBody">{note.body}</p><div className="liveControls">{note.game_id&&<Link className="outline" to={'/lobby/'+note.game_id}>View lobby ↗</Link>}{note.kind.startsWith('NO_SHOW_')&&<Link className="outline" to={isCoordinator(user)?'/coordinator':'/cases'}>{isCoordinator(user)?'Review cases':'My cases'}</Link>}<button className="outline" disabled={!!mutating||state.loading} onClick={()=>mark(note)}>{mutating===note.id?'Saving…':note.read_at?'Mark unread':'Mark read'}</button></div></div>{!note.read_at&&<span className="opBadge">Unread</span>}</article>)}</section>
 {!state.loading&&!state.error&&!rows.length&&<div className="blank"><h2>{state.items.length?'No matching loaded notifications':'Your inbox is clear'}</h2><p>Unread and search filters apply to loaded messages.</p></div>}
 <div className="livePagination"><p className="subhead">{state.cursor?'More notifications available.':'End of loaded results.'} Opening this page never marks messages as read.</p>{state.cursor&&<button className="outline" disabled={state.loading||!!mutating} onClick={more}>Load older notifications</button>}</div></Shell>;
}
function ConfirmOperation({selection,busy,error,onClose,onSubmit}){
 const ref=useRef(null),[reason,R]=useState(''),[decision,D]=useState('');
 useLayoutEffect(()=>{const dialog=ref.current;dialog.showModal();return()=>dialog.close();},[]);
 const cancellation=selection.type==='cancel';
 return <dialog className="campusModal" ref={ref} aria-label={cancellation?'Operational cancellation':'Penalty waiver review'} onCancel={e=>{if(busy)e.preventDefault();else onClose();}}><div className="modalBody"><h2>{cancellation?'Cancel for operational reasons':'Review penalty waiver'}</h2><p>{cancellation?'This cancels the confirmed game for everyone and releases its booking. No host cancellation penalty applies.':'Record a final decision on this penalty waiver. The server checks the current status and restriction history.'}</p>{!cancellation&&<div className="statement">{selection.row.reason}</div>}<form className="liveForm" onSubmit={e=>{e.preventDefault();onSubmit({decision,reason:reason.trim()});}}>{!cancellation&&<label>Decision<select required value={decision} onChange={e=>D(e.target.value)} disabled={busy}><option value="">Choose an outcome</option><option value="APPROVE">Approve waiver</option><option value="REJECT">Reject waiver</option></select></label>}<label>Reason<textarea required maxLength={1000} value={reason} onChange={e=>R(e.target.value)} disabled={busy}/></label>{error&&<p role="alert" className="error">{error}</p>}<div className="liveControls"><button type="button" className="outline" disabled={busy} onClick={onClose}>Keep current state</button><button className="solid" disabled={busy||!reason.trim()||!cancellation&&!decision}>{busy?'Submitting…':'Confirm decision'}</button></div></form></div></dialog>;
}
export function CoordinatorLive(props){
 if(!props.user)return <Navigate to="/login" replace/>;
 if(!isCoordinator(props.user))return <Shell {...props} title="Coordinator access"><p className="authStatus" role="alert">This page requires the Sports Coordinator role.</p><Link className="outline" to="/dashboard">Back to dashboard</Link></Shell>;
 return <CoordinatorDashboard key={props.user.id} {...props}/>;
}
function CoordinatorDashboard({user,Brand}){
 const [tab,T]=useState('Games'),[state,set]=useState({items:[],cursor:null,loading:true,error:'',hasMore:false}),[refresh,reload]=useState(0),[status,S]=useState('CONFIRMED'),[query,Q]=useState(''),[selection,choose]=useState(null),[busy,wait]=useState(false),[error,fail]=useState(''),[message,tell]=useState('');
 const serial=useRef(0),working=useRef(false),attendanceTab=attendanceOperations.includes(tab);
 useEffect(()=>{const request=++serial.current;set({items:[],cursor:null,loading:!attendanceTab,error:'',hasMore:false});if(attendanceTab)return;
  const promise=tab==='Games'?games.list({status}):operations.pendingWaivers();
  promise.then(data=>{if(request===serial.current)set({items:tab==='Games'?data.items:data,cursor:tab==='Games'?data.next_cursor:null,hasMore:tab!=='Games'&&data.length===50,loading:false,error:''});}).catch(e=>{if(request===serial.current)set({items:[],cursor:null,loading:false,error:e.message,hasMore:false});});
  return()=>{serial.current++;};
 },[tab,status,refresh]);
 async function more(){
  if(state.loading||working.current)return;const request=serial.current;set(s=>({...s,loading:true,error:''}));
  try{const data=tab==='Games'?await games.list({status,cursor:state.cursor}):await operations.pendingWaivers({offset:state.items.length});if(request===serial.current)set(s=>({...s,items:mergeRows(s.items,tab==='Games'?data.items:data),cursor:tab==='Games'?data.next_cursor:null,hasMore:tab!=='Games'&&data.length===50,loading:false,error:''}));}
  catch(e){if(request===serial.current)set(s=>({...s,loading:false,error:e.message}));}
 }
 async function submit({decision,reason}){
  if(working.current)return;working.current=true;wait(true);fail('');tell('');
  try{if(selection.type==='cancel')await operations.cancelGame(selection.row.id,reason);else await operations.reviewWaiver(selection.row.id,decision,reason);choose(null);tell('Decision recorded. Refreshing the latest records…');reload(n=>n+1);}
  catch(e){fail(e.message+' Refresh the dashboard before trying again.');}
  finally{working.current=false;wait(false);}
 }
 function switchTab(name){serial.current++;set({items:[],cursor:null,loading:!attendanceOperations.includes(name),error:'',hasMore:false});T(name);Q('');fail('');tell('');}
 const needle=query.trim().toLowerCase(),rows=state.items.filter(row=>!needle||(tab==='Games'?[row.sport.name,row.game_format.name]:[row.reason,row.id,row.requested_by]).some(v=>String(v).toLowerCase().includes(needle)));
 return <Shell {...{user,Brand}} title="Sports coordinator"><div className="opLayout"><WorkspaceHero tag="Campus operations" title={'Good games.\nA campus that shows up.'} description="Support your players, manage attendance and make fair decisions." sport="Basketball"/><div className="opStats">{[['Attendance','calendar','Check-ins'],['No-show reports','people','Review reports'],['Disputes','shield','Review responses'],['Penalty waivers','check','Review waivers']].map(([name,icon,description])=><button key={name} className="opBox" disabled={busy} onClick={()=>switchTab(name)}><span className="statLabel"><Icon name={icon}/>{name}</span><span>{description} <Icon name="diagonal" size={16}/></span></button>)}</div></div><div className="opTabs" role="group" aria-label="Coordinator sections">{['Games','Penalty waivers',...attendanceOperations].map(name=><button key={name} aria-pressed={tab===name} disabled={busy} onClick={()=>switchTab(name)}>{name}</button>)}</div>
 {attendanceTab?<section className="opBox opPad"><h2>{tab}</h2>{tab==='Attendance'?<CoordinatorAttendance user={user}/>:<CasesPanel key={tab} coordinator initialStage={tab==='Disputes'?'READY_FOR_REVIEW':'ALL'}/>}</section>:<><div className="liveControls"><button className="outline" disabled={state.loading||busy} onClick={()=>{fail('');reload(n=>n+1);}}>Refresh dashboard</button><span className="subhead">{state.items.length} loaded {tab==='Games'?'games':'pending waivers'}</span></div><div className="filterBar"><label className="searchBox"><Icon name="search"/><input type="search" aria-label="Search loaded coordinator records" placeholder="Search loaded records" value={query} onChange={e=>Q(e.target.value)}/></label>{tab==='Games'&&<label className="choice"><select aria-label="Game status" value={status} onChange={e=>S(e.target.value)} disabled={busy}>{['CONFIRMED','IN_PROGRESS','COMPLETED','CANCELLED','CLOSED','ENDED_EARLY'].map(s=><option key={s} value={s}>{s.replaceAll('_',' ')}</option>)}</select></label>}</div>
 {message&&<p className="authStatus" role="status">{message}</p>}{error&&!selection&&<p className="authStatus" role="alert">{error}</p>}{state.loading&&<p role="status" className="authStatus">Loading records…</p>}{state.error&&<p role="alert" className="authStatus">{state.error} <button onClick={()=>state.items.length&&(state.cursor||state.hasMore)?more():reload(n=>n+1)}>Retry</button></p>}
 <section className="opBox opPad">{rows.map(row=>tab==='Games'?<article key={row.id} className="opRow"><div><h2>{row.sport.name}</h2><small>{row.game_format.name} · {gameTime(row.scheduled_start_at)} IST</small><small>{row.confirmed_player_count}/{row.target_player_count} confirmed · {row.status.replaceAll('_',' ')}</small></div><div className="liveControls"><Link className="outline" to={'/lobby/'+row.id}>View lobby</Link><button className="outline" disabled={busy||state.loading||row.status!=='CONFIRMED'} onClick={()=>{fail('');choose({type:'cancel',row});}}>Operational cancellation</button></div></article>:<article key={row.id} className="opRow"><div className="notificationCopy"><h2>Penalty waiver</h2><small>Requested {gameTime(row.requested_at)} IST</small><small>Student reference: {row.requested_by}</small><p className="notificationBody">{row.reason}</p></div><button className="outline" disabled={busy||state.loading||row.status!=='PENDING'} onClick={()=>{fail('');choose({type:'waiver',row});}}>Review waiver</button></article>)}</section>
 {!state.loading&&!state.error&&!rows.length&&<div className="blank"><h2>{query?'No matching loaded records':tab==='Games'?'No games in these results':'No pending waivers in these results'}</h2></div>}<div className="livePagination"><p className="subhead">Counts and search apply to loaded records. Penalty waivers are separate from no-show disputes.</p>{(state.cursor||state.hasMore)&&<button className="outline" disabled={busy||state.loading} onClick={more}>Load more records</button>}</div></>}
 {selection&&<ConfirmOperation {...{selection,busy,error}} onClose={()=>{choose(null);fail('');}} onSubmit={submit}/>}</Shell>;
}
