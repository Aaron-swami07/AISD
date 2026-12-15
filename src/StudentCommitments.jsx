import React,{useEffect,useRef,useState} from 'react';
import {Link} from 'react-router-dom';
import {auth} from './accounts.js';
import {gameTime} from './games-api.mjs';
import {appendPersonal,createStudentClient,offerClock,personalOfferSeconds} from './student-api.mjs';
import './student.css';

const api=createStudentClient(auth);
const empty=()=>({items:[],total:null,next_cursor:null,loading:true,error:null,server_time:null,sentAt:0});

function usePersonalPage(kind,user,revision){
 const [state,set]=useState(empty),[retry,R]=useState(0),serial=useRef(0),busy=useRef(false);
 const enabled=user?.role==='STUDENT';
 useEffect(()=>{
  const request=++serial.current;
  busy.current=false;
  set(empty());
  if(!enabled)return;
  const sentAt=performance.now();
  api[kind]().then(data=>{if(request===serial.current)set({...data,loading:false,error:null,sentAt});})
   .catch(error=>{if(request===serial.current)set({...empty(),loading:false,error});});
  return()=>{serial.current++;};
 },[kind,user?.id,enabled,revision,retry]);
 async function more(){
  if(!enabled||busy.current||state.loading||!state.next_cursor)return;
  busy.current=true;
  const request=serial.current,sentAt=performance.now();
  set(s=>({...s,loading:true,error:null}));
  try{
   const data=await api[kind]({cursor:state.next_cursor});
   if(request===serial.current)set(s=>({...data,items:appendPersonal(s.items,data.items),loading:false,error:null,sentAt}));
  }catch(error){if(request===serial.current)set(s=>({...s,loading:false,error}));}
  finally{if(request===serial.current)busy.current=false;}
 }
 return {state,more,retry:()=>state.items.length&&state.next_cursor?more():R(n=>n+1),refresh:()=>R(n=>n+1)};
}

function PageStatus({state,onMore,onRetry,onRefresh,noun}){
 return <>
  {state.error&&<div className="personalError" role="alert">{state.error.message} <button className="outline" onClick={onRetry}>Retry {noun}</button></div>}
  {state.loading&&<p className="subhead" role="status">Loading {noun}…</p>}
  {!state.loading&&!state.error&&!state.items.length&&<p className="subhead">{noun==='joined games'?'No confirmed active games in your schedule.':'No recorded waitlist entries for upcoming lobbies.'}</p>}
  {state.total!==null&&<p className="personalCount">{state.items.length} loaded · {state.total} total {noun} at last refresh.</p>}
  <div className="liveControls">
   {state.next_cursor&&<button className="outline" disabled={state.loading} onClick={onMore}>Load more {noun}</button>}
   <button className="outline" disabled={state.loading} onClick={onRefresh}>Refresh {noun}</button>
  </div>
 </>;
}

export function JoinedSchedule({state,onMore,onRetry,onRefresh}){
 return <section className="schedule personalPanel" aria-label="Your joined-game schedule">
  <div className="line"><h2>Your joined games</h2>{state.total!==null&&<span className="personalTotal" aria-label="Total joined games">{state.total}</span>}</div>
  <p className="subhead">Your confirmed participation in active games, including games you host. Times are IST.</p>
  <div className="personalRows">{state.items.map(game=><Link className="personalRow" key={game.id} to={'/lobby/'+game.id}>
   <strong>{game.sport.name}<small>{game.game_format.name}</small></strong>
   <span>{gameTime(game.scheduled_start_at)} IST<small>{game.actual_end_at?'Ends '+gameTime(game.actual_end_at)+' IST':'End not recorded'}</small></span>
   <span className="personalTag">{game.status.replaceAll('_',' ')}{game.is_owner?' · Hosting':''}</span>
   <span className="personalOpen">View lobby ↗</span>
  </Link>)}</div>
  <PageStatus {...{state,onMore,onRetry,onRefresh}} noun="joined games"/>
 </section>;
}

export function PersonalWaitlist({state,onMore,onRetry,onRefresh,elapsedMs=0}){
 return <section className="schedule personalPanel" aria-label="Your personal waitlist">
  <div className="line"><h2>Your waitlist</h2>{state.total!==null&&<span className="personalTotal" aria-label="Total waitlist entries">{state.total}</span>}</div>
  <p className="subhead">Your recorded waiting entries for upcoming lobbies. Shared offers do not reserve a seat for you.</p>
  <div className="personalRows">{state.items.map(entry=>{
   const seconds=personalOfferSeconds(entry,state.server_time,elapsedMs);
   const expired=entry.offer_state==='EXPIRED'||entry.offer_state==='OPEN'&&!seconds;
   return <Link className="personalRow" key={entry.id} to={'/lobby/'+entry.game.id}>
    <strong>{entry.game.sport.name}<small>{entry.game.game_format.name}</small></strong>
    <span>{gameTime(entry.game.scheduled_start_at)} IST<small>Waitlisted {gameTime(entry.joined_at)} IST</small></span>
    {seconds>0?<span className="personalOffer">Shared seat offer · <span role="timer" aria-live="off">{offerClock(seconds)}</span> remaining</span>:<span className="personalTag">{expired?'Offer expired · check lobby':entry.offer_state==='NONE'?'No open seat offer':'Offer unavailable · check lobby'}</span>}
    <span className="personalOpen">View lobby ↗</span>
   </Link>;
  })}</div>
  <PageStatus {...{state,onMore,onRetry,onRefresh}} noun="waitlist entries"/>
  <p className="personalCount">Opening this panel makes no changes. Lobby details check the latest offer and availability.</p>
 </section>;
}

export default function StudentCommitments({user,revision=0}){
 const joined=usePersonalPage('schedule',user,revision),waiting=usePersonalPage('waitlist',user,revision);
 const [,tick]=useState(0);
 useEffect(()=>{
  if(!waiting.state.items.some(row=>row.offer_state==='OPEN'))return;
  const timer=setInterval(()=>tick(n=>n+1),1000);
  return()=>clearInterval(timer);
 },[waiting.state.items]);
 if(user?.role!=='STUDENT')return null;
 const props=page=>({state:page.state,onMore:page.more,onRetry:page.retry,onRefresh:page.refresh});
 return <div className="personalPanels"><JoinedSchedule {...props(joined)}/><PersonalWaitlist {...props(waiting)} elapsedMs={Math.max(0,performance.now()-waiting.state.sentAt)}/></div>;
}
