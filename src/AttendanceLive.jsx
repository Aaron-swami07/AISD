import React,{useEffect,useLayoutEffect,useRef,useState} from 'react';
import {Link,Navigate,useNavigate,useParams} from 'react-router-dom';
import {auth} from './accounts.js';
import {createGamesClient,gameTime} from './games-api.mjs';
import {mergeRows,isCoordinator} from './operations-api.mjs';
import {createAttendanceClient,attendanceCommand,remainingDisputeSeconds,visibleCaseActions,caseStage,witnessCanSubmit} from './attendance-api.mjs';
import './campus.css';
import './operations.css';
const api=createAttendanceClient(auth),games=createGamesClient(auth);
export function AttendanceFailure({error,retry}){
 return <div className="authStatus" role="alert"><strong>{error.status===503?'Attendance and case services are currently unavailable. ':''}</strong>{error.message}<p>No change was saved by opening this view.</p><button className="outline" onClick={retry}>Refresh availability</button></div>;
}
function useElapsed(key){
 const [elapsed,set]=useState(0);
 useEffect(()=>{const began=performance.now();set(0);const timer=setInterval(()=>set(performance.now()-began),1000);return()=>clearInterval(timer);},[key]);
 return elapsed;
}
export function CaseEvidence({title,row}){
 if(!row)return null;
 return <section className="caseEvidence"><h3>{title}</h3><small>{gameTime(row.occurred_at)} IST</small>{row.statement!==undefined&&<p className="notificationBody">{row.statement}</p>}{row.evidence&&<p className="notificationBody"><strong>Supporting evidence</strong><br/>{row.evidence}</p>}{row.reason!==undefined&&<p className="notificationBody">{row.reason}</p>}</section>;
}
export function AttendanceCommandDialog({kind,participant,onClose,onSubmit,available=true}){
 const ref=useRef(null),working=useRef(false),[busy,wait]=useState(false),[error,fail]=useState(''),[pending,freeze]=useState(null),[blocked,block]=useState(false);
 const [values,V]=useState({statement:'',evidence:'',reason:'',outcome:'',participant_id:participant?.participant_id});
 useLayoutEffect(()=>{const dialog=ref.current;dialog.showModal();return()=>dialog.close();},[]);
 const names={checkIn:'Confirm check-in',report:'Report a no-show',respond:'Respond to this report',statement:'Add supporting statement',decide:'Record final review'};
 async function submit(e){
  e.preventDefault();if(working.current||!available||blocked)return;
  working.current=true;wait(true);fail('');
  const command=pending||attendanceCommand(kind,values,crypto.randomUUID());freeze(command);
  try{await onSubmit(command);onClose();}
  catch(error){if([403,404,409,503].includes(error.status))block(true);const fields=Object.entries(error.fields||{}).map(([key,message])=>key+': '+message).join(' ');fail((fields||error.message)+' No retry was sent automatically. Refresh the record if the outcome is uncertain.');}
  finally{working.current=false;wait(false);}
 }
 return <dialog className="campusModal" ref={ref} aria-label={names[kind]} onCancel={e=>{if(busy)e.preventDefault();else onClose();}}><div className="modalBody"><h2>{names[kind]}</h2><p>{kind==='checkIn'?'This records your check-in with the server’s time.':kind==='report'?`Report what you observed about ${participant.name}. The student has a full 24-hour response window; a coordinator must review the case.`:kind==='statement'?`Describe only your own observations about ${participant.name}. Your statement will be preserved and visible to the reporter, reported student and coordinators. You will not receive access to other parties’ private evidence. You can submit once, until the case is decided.`:kind==='respond'?'Your explanation and supporting text will be preserved for review.':'This is a final decision. Review all visible evidence first. No-show decisions currently add no penalty points.'}</p>
 <form className="liveForm" onSubmit={submit}>
 {['report','respond','statement'].includes(kind)&&<><label>{kind==='respond'?'Your explanation':'What did you observe?'}<textarea required maxLength={2000} value={values.statement} disabled={busy||!!pending} onChange={e=>V(v=>({...v,statement:e.target.value}))}/></label><label>Supporting evidence (optional text)<textarea maxLength={4000} value={values.evidence} disabled={busy||!!pending} onChange={e=>V(v=>({...v,evidence:e.target.value}))}/></label></>}
 {kind==='decide'&&<><label>Outcome<select required value={values.outcome} disabled={busy||!!pending} onChange={e=>V(v=>({...v,outcome:e.target.value}))}><option value="">Choose the final outcome</option><option value="CONFIRMED">Confirm no-show</option><option value="OVERTURNED">Overturn report</option></select></label><label>Reason<textarea required maxLength={2000} value={values.reason} disabled={busy||!!pending} onChange={e=>V(v=>({...v,reason:e.target.value}))}/></label></>}
 {pending&&<p className="subhead">The submitted statement is fixed. An explicit retry uses the same request reference and text.</p>}{!available&&<p className="error">The server-authorized action is no longer available. Refresh the record.</p>}{error&&<p className="error" role="alert">{error}</p>}
 <div className="liveControls"><button type="button" className="outline" disabled={busy} onClick={onClose}>Close</button><button className="solid" disabled={busy||!available||blocked||(kind==='decide'?(!values.reason.trim()||!values.outcome):kind!=='checkIn'&&!values.statement.trim())}>{busy?'Submitting…':pending?'Retry same request':'Confirm submission'}</button></div></form></div></dialog>;
}
export function LobbyAttendance({gameId,user}){
 const nav=useNavigate(),[state,set]=useState({loading:true}),[refresh,reload]=useState(0),[selection,choose]=useState(null),[message,tell]=useState('');
 useEffect(()=>{let active=true;set({loading:true});Promise.allSettled([api.mine(gameId),api.roster(gameId)]).then(([mine,roster])=>{if(!active)return;
  if(mine.status==='rejected')set({error:mine.reason});else set({mine:mine.value,roster:roster.status==='fulfilled'?roster.value:null,rosterError:roster.status==='rejected'?roster.reason:null});});return()=>{active=false;};},[gameId,user.id,refresh]);
 async function submit(command){
  const result=await(selection.kind==='checkIn'?api.checkIn(gameId,command):api.report(gameId,command));
  if(selection.kind==='report'){nav('/cases/'+result.id);return;}
  tell('Check-in recorded. Refreshing the server state…');reload(n=>n+1);
 }
 return <section className="schedule attendancePanel"><div className="line"><h2>Attendance and reports</h2><Link to="/cases">My cases ↗</Link></div>{message&&<p className="authStatus" role="status">{message}</p>}{state.loading?<p role="status">Loading attendance…</p>:state.error?<AttendanceFailure error={state.error} retry={()=>reload(n=>n+1)}/>:<><p className="subhead">{state.mine.records[0]?.state?.replaceAll('_',' ')||'No personal attendance fact is recorded.'}</p>{!state.mine.schedule_available&&<p className="authStatus">This game has no recorded end time. Attendance actions require schedule review.</p>}<div className="liveControls"><button className="solid" disabled={!state.mine.can_check_in} onClick={()=>choose({kind:'checkIn'})}>Check in</button><button className="outline" onClick={()=>reload(n=>n+1)}>Refresh attendance</button></div>
 {state.rosterError?<p className="subhead">{state.rosterError.status===403?'The roster is restricted to eligible game members and coordinators.':state.rosterError.message}</p>:state.roster&&<div className="checkList">{state.roster.records.map(record=><div key={record.participant_id}><span>{record.name}<small>{record.state?record.state.replaceAll('_',' '):'Attendance not visible or not recorded'}</small></span>{record.can_report&&<button className="outline" onClick={()=>choose({kind:'report',participant:record})}>Report no-show</button>}</div>)}</div>}<p className="subhead">A missing check-in is not proof of absence. Reports do not automatically add penalties.</p></>}
 {selection&&<AttendanceCommandDialog {...selection} onClose={()=>choose(null)} available={selection.kind==='checkIn'?!!state.mine?.can_check_in:!!state.roster?.records.find(p=>p.participant_id===selection.participant?.participant_id)?.can_report} onSubmit={submit}/>}<WitnessOpportunities key={gameId+user.id} gameId={gameId}/></section>;
}

export function WitnessOpportunityRows({items,busy,onSelect}){
 return <div className="witnessRows">{items.map(row=><article className="witnessRow" key={row.report_id}><div><h3>{row.target_name}</h3><small>Reported {gameTime(row.reported_at)} IST</small></div><button className="outline" disabled={busy||row.can_submit!==true} onClick={()=>onSelect(row)}>Add your observation</button></article>)}</div>;
}

export function WitnessOpportunities({gameId}){
 const nav=useNavigate(),[state,set]=useState({items:[],loading:true}),[refresh,reload]=useState(0),[selection,choose]=useState(null),[busy,B]=useState(false),[error,E]=useState('');
 const serial=useRef(0),working=useRef(false);
 useEffect(()=>{
  const request=++serial.current;choose(null);E('');working.current=false;B(false);set({items:[],loading:true});
  api.witnessOpportunities(gameId).then(data=>{if(request===serial.current)set({items:data.items,cursor:data.next_cursor});})
   .catch(error=>{if(request===serial.current)set({items:[],error});});
  return()=>{serial.current++;};
 },[gameId,refresh]);
 async function more(){
  if(state.loading||working.current||!state.cursor)return;
  working.current=true;B(true);const request=serial.current;set(s=>({...s,loading:true,error:null}));
  try{const data=await api.witnessOpportunities(gameId,{cursor:state.cursor});if(request===serial.current)set(s=>({items:mergeRows(s.items.map(row=>({...row,id:row.report_id})),data.items.map(row=>({...row,id:row.report_id}))),cursor:data.next_cursor}));}
  catch(error){if(request===serial.current)set(s=>({...s,loading:false,error}));}
  finally{if(request===serial.current){working.current=false;B(false);}}
 }
 async function select(row){
  if(working.current)return;working.current=true;B(true);E('');const request=serial.current;
  try{
   const context=await api.witnessEligibility(row.report_id);
   if(request!==serial.current)return;
   if(!witnessCanSubmit(context,gameId)||context.report_id!==row.report_id)throw Error('This opportunity is no longer available. Refresh the list.');
   choose(context);
  }catch(error){if(request===serial.current)E(error.status===404?'This witness opportunity is no longer available. Refresh the list.':error.message);}
  finally{if(request===serial.current){working.current=false;B(false);}}
 }
 async function submit(command){
  const result=await api.statement(selection.report_id,command);
  nav('/cases/'+result.report_id);
 }
 return <section className="witnessPanel" aria-label="Supporting statements"><div className="line"><h2>Supporting statements</h2><button className="outline" disabled={state.loading||busy||!!selection} onClick={()=>reload(n=>n+1)}>Refresh opportunities</button></div>
  <p className="subhead">Separate confirmed participants may share their own observations for an undecided case. Only the context needed to submit is shown; private case evidence stays restricted.</p>
  {state.loading&&<p role="status">Loading witness opportunities…</p>}
  {state.error&&(state.error.status===404?<p className="subhead">No witness opportunities are available to this account for this game.</p>:<AttendanceFailure error={state.error} retry={()=>state.items.length&&state.cursor?more():reload(n=>n+1)}/>)}
  {error&&<p className="error" role="alert">{error}</p>}
  <WitnessOpportunityRows items={state.items} busy={busy||state.loading||!!selection} onSelect={select}/>
  {!state.loading&&!state.error&&!state.items.length&&<p className="subhead">No new supporting statements are available for you in this game.</p>}
  {state.cursor&&<button className="outline" disabled={state.loading||busy} onClick={more}>Load older opportunities</button>}
  <p className="subhead">Previously submitted statements are available in <Link to="/cases">My cases</Link>. A missing check-in does not prove absence.</p>
  {selection&&<AttendanceCommandDialog kind="statement" participant={{name:selection.target_name}} available={witnessCanSubmit(selection,gameId)} onClose={()=>choose(null)} onSubmit={submit}/>}
 </section>;
}
export function CasesPanel({coordinator=false,initialStage='READY_FOR_REVIEW'}){
 const [state,set]=useState({items:[],cursor:null,loading:true}),[stage,S]=useState(initialStage),[refresh,reload]=useState(0);const serial=useRef(0);
 useEffect(()=>{const request=++serial.current;set({items:[],cursor:null,loading:true});(coordinator?api.queue({stage}):api.cases()).then(data=>{if(request===serial.current)set({items:data.items,cursor:data.next_cursor});}).catch(error=>{if(request===serial.current)set({items:[],cursor:null,error});});return()=>{serial.current++;};},[stage,refresh,coordinator]);
 async function more(){
  if(!state.cursor||state.loading)return;const request=serial.current;set(s=>({...s,loading:true,error:null}));
  try{const data=await(coordinator?api.queue({stage,cursor:state.cursor}):api.cases({cursor:state.cursor}));if(request===serial.current)set(s=>({items:mergeRows(s.items,data.items),cursor:data.next_cursor}));}
  catch(error){if(request===serial.current)set(s=>({...s,loading:false,error}));}
 }
 return <section className="attendancePanel"><div className="liveControls"><button className="outline" disabled={state.loading} onClick={()=>reload(n=>n+1)}>Refresh cases</button>{coordinator&&<label>Queue<select aria-label="Case queue" value={stage} onChange={e=>S(e.target.value)}>{[['READY_FOR_REVIEW','Ready for review'],['AWAITING_RESPONSE','24-hour response window'],['RESOLVED','Resolved'],['ALL','All cases']].map(([value,label])=><option key={value} value={value}>{label}</option>)}</select></label>}</div><p className="subhead">Both disputed and undisputed reports require coordinator review after the full 24-hour response window.</p>
 {state.loading&&<p className="authStatus" role="status">Loading cases…</p>}{state.error&&<AttendanceFailure error={state.error} retry={()=>state.items.length&&state.cursor?more():reload(n=>n+1)}/>}
 <div className="opBox opPad">{state.items.map(row=><article className="opRow" key={row.id}><div><h3>{row.target_name}</h3><span className="opBadge">{caseStage(row.stage)}</span><small>Reported {gameTime(row.occurred_at)} IST</small><small>Response deadline {gameTime(row.dispute_deadline)} IST</small></div><Link className="outline" to={'/cases/'+row.id}>View case ↗</Link></article>)}</div>
 {!state.loading&&!state.error&&!state.items.length&&<div className="blank"><h2>No cases in these results</h2></div>}<div className="livePagination"><p className="subhead">{state.items.length} cases loaded. No case is decided by opening this view.</p>{state.cursor&&<button className="outline" disabled={state.loading} onClick={more}>Load older cases</button>}</div></section>;
}
export function CoordinatorAttendance({user}){
 const [state,set]=useState({items:[],loading:true}),[status,S]=useState('IN_PROGRESS'),[refresh,reload]=useState(0),[game,G]=useState('');const serial=useRef(0);
 useEffect(()=>{const request=++serial.current;G('');set({items:[],loading:true});games.list({status}).then(data=>{if(request===serial.current)set({items:data.items,cursor:data.next_cursor});}).catch(error=>{if(request===serial.current)set({items:[],error});});return()=>{serial.current++;};},[status,refresh]);
 async function more(){if(!state.cursor||state.loading)return;const request=serial.current;set(s=>({...s,loading:true}));try{const data=await games.list({status,cursor:state.cursor});if(request===serial.current)set(s=>({items:mergeRows(s.items,data.items),cursor:data.next_cursor}));}catch(error){if(request===serial.current)set(s=>({...s,loading:false,error}));}}
 return <><div className="liveControls"><label>Game status<select aria-label="Attendance game status" value={status} onChange={e=>S(e.target.value)}>{['IN_PROGRESS','COMPLETED','CONFIRMED','ENDED_EARLY'].map(value=><option key={value} value={value}>{value.replaceAll('_',' ')}</option>)}</select></label><button className="outline" onClick={()=>reload(n=>n+1)}>Refresh games</button></div>{state.loading&&<p role="status">Loading games…</p>}{state.error&&<AttendanceFailure error={state.error} retry={()=>reload(n=>n+1)}/>}<div className="opBox opPad">{state.items.map(row=><article className="opRow" key={row.id}><span>{row.sport.name}<small>{gameTime(row.scheduled_start_at)} IST</small></span><button className="outline" onClick={()=>G(row.id)}>View attendance</button></article>)}</div>{!state.loading&&!state.error&&!state.items.length&&<p className="authStatus">No games in the loaded results.</p>}{state.cursor&&<button className="outline" disabled={state.loading} onClick={more}>Load more games</button>}{game&&<LobbyAttendance key={game} gameId={game} user={user}/>}</>;
}
function CaseDetail({id,user}){
 const [state,set]=useState({loading:true}),[refresh,reload]=useState(0),[action,A]=useState(null);const elapsed=useElapsed(state.row?.server_time);
 useEffect(()=>{let active=true;set({loading:true});api.case(id).then(row=>{if(active)set({row});}).catch(error=>{if(active)set({error});});return()=>{active=false;};},[id,user.id,refresh]);
 const row=state.row,actions=row?visibleCaseActions(row,isCoordinator(user),elapsed):{},seconds=row?remainingDisputeSeconds(row,elapsed):0;
 async function submit(command){await(action==='respond'?api.respond(id,command):api.decide(id,command));reload(n=>n+1);}
 return <>{state.loading?<p role="status" className="authStatus">Loading case…</p>:state.error?<AttendanceFailure error={state.error} retry={()=>reload(n=>n+1)}/>:<><div className="sectionHead"><h2>{row.target_name}</h2><button className="outline" onClick={()=>reload(n=>n+1)}>Refresh case</button></div><p><span className="opBadge">{caseStage(row.stage)}</span></p><p className="subhead">Response deadline: {gameTime(row.dispute_deadline)} IST</p>{row.stage==='AWAITING_RESPONSE'&&<p className="authStatus" role="timer">{seconds?`${Math.floor(seconds/3600)}h ${Math.floor(seconds%3600/60)}m ${seconds%60}s remaining`:'The displayed window has ended. Refresh to check server availability.'}</p>}
 <section className="opBox opPad"><CaseEvidence title="Original report" row={row}/>{row.statement===undefined&&<p className="subhead">Original report evidence is restricted for this account.</p>}{row.statements.map((statement,index)=><CaseEvidence key={statement.id} title={'Visible supporting statement '+(index+1)} row={statement}/>)}{row.response?<CaseEvidence title="Student response" row={row.response}/>:<p className="subhead">No student response is visible to this account.</p>}{row.decision&&<><h3>Final outcome: {caseStage(row.decision.outcome)}</h3><CaseEvidence title="Coordinator decision" row={row.decision}/></>}
 <div className="liveControls">{row.can_respond&&<button className="solid" disabled={!actions.respond} onClick={()=>A('respond')}>Submit response</button>}{actions.review&&<button className="solid" onClick={()=>A('decide')}>Review final outcome</button>}<Link className="outline" to={'/lobby/'+row.game_id}>View lobby</Link></div><p className="subhead">Review is available only when authorized by the server. Coordinators involved in a case must recuse. No-show decisions currently add no penalty points.</p></section></>}
 {action&&<AttendanceCommandDialog kind={action} available={action==='respond'?actions.respond:actions.review} onClose={()=>A(null)} onSubmit={submit}/>}</>;
}
export function AttendancePages({user,Brand}){
 const {id}=useParams();
 useLayoutEffect(()=>{window.unisport.setPage(false);document.title='Attendance cases · UniSport AI';window.scrollTo(0,0);},[id]);
 if(!user)return <Navigate to="/login" replace/>;
 return <div className="campus liveCampus liveOperations"><div className="campusBar"><Brand/><nav className="tabs"><Link to="/dashboard">Dashboard</Link><Link to="/notifications">Inbox</Link><Link to="/cases">My cases</Link></nav><Link to="/profile" className="initials" aria-label="Your profile">{user.name[0]}</Link></div><div className="campusContent ops"><div className="pageHead"><div><h1>{id?'Case details':'My attendance cases'}<em>.</em></h1><p className="subhead">Private reports, responses and coordinator decisions · IST</p></div>{isCoordinator(user)&&<Link className="outline" to="/coordinator">Coordinator queues</Link>}</div>{id?<CaseDetail key={id+user.id} id={id} user={user}/>:<CasesPanel/>}<div className="campusFoot"><Link to="/lobbies">Discover lobbies ↗</Link></div></div></div>;
}
