// Separate dev entry; never imported by the production account entry/build.
import React,{useLayoutEffect} from 'react';
import {createRoot} from 'react-dom/client';
import {HashRouter,Routes,Route,Link,useLocation} from 'react-router-dom';
import {AttendancePages,LobbyAttendance,AttendanceCommandDialog,WitnessOpportunities} from '../src/AttendanceLive.jsx';
import {CoordinatorLive,NotificationsLive} from '../src/OperationsLive.jsx';
import '../src/account.css';
import AdminLive from '../src/AdminLive.jsx';
import {AdminCommandDialog} from '../src/AdminPanels.jsx';
import StudentCommitments from '../src/StudentCommitments.jsx';
import '../src/campus.css';
import StudentPages from '../src/StudentPages.jsx';
import {LobbyCreate,LobbyDetails} from '../src/LobbyLive.jsx';
import '../src/liquid-restore.css';
const caseId='22222222-2222-4222-8222-222222222222',gameId='11111111-1111-4111-8111-111111111111';
const originalFetch=window.fetch.bind(window);
window.fetch=(input,options)=>{
 const url=new URL(input,window.location.origin);
 if(url.origin===window.location.origin&&url.pathname.startsWith('/api/'))url.searchParams.set('visual_state',new URLSearchParams(window.location.hash.split('?')[1]||'').get('state')||'open');
 return originalFetch(url,options);
};
function Brand(){return <Link className="brand authBrand" to="/cases">UniSport<span>AI</span></Link>;}
function StudentPreview({user}){
 const location=useLocation();
 useLayoutEffect(()=>{window.unisport.setPage(false);document.title='Student visual fixtures · UniSport AI';},[]);
 return <><div className="visualBanner"><strong>VISUAL FIXTURES · No live data</strong><span>No database, authentication or email connection. All writes blocked. Records and offers below are simulated.</span><nav><Link to="/student">Populated panels</Link><Link to="/student?state=empty">Empty panels</Link><Link to="/student?state=closed">Read error</Link></nav></div><div className="campus liveCampus"><div className="campusContent"><div className="pageHead"><h1>Your campus games<em>.</em></h1></div><StudentCommitments key={location.search} user={user}/><div className="campusFoot">Read-only visual fixtures · IST</div></div></div></>;
}
function WitnessPreview(){
 const location=useLocation();
 useLayoutEffect(()=>{window.unisport.setPage(false);document.title='Witness visual fixtures · UniSport AI';},[]);
 return <><div className="visualBanner"><strong>VISUAL FIXTURES · No live data</strong><span>No database/authentication connection. All submissions blocked. Witness context is simulated.</span><nav><Link to="/witness">Opportunity</Link><Link to="/witness?state=empty">Empty</Link><Link to="/witness?state=closed">Closed gate</Link><Link to="/witness-dialog">Disabled statement dialog</Link></nav></div><div className="campus liveCampus liveOperations"><div className="campusContent"><div className="pageHead"><h1>Supporting statements<em>.</em></h1></div>{location.pathname==='/witness-dialog'?<AttendanceCommandDialog kind="statement" participant={{name:'Ananya Krishnamurthy · Department of Computer Science'}} available={false} onClose={()=>{window.location.hash='/witness';}} onSubmit={()=>{throw Error('Visual submission forbidden');}}/>:<WitnessOpportunities key={location.search} gameId={gameId}/>}</div></div></>;
}
function Preview(){
 const location=useLocation(),user={id:'visual-user',name:'Aarav Sharma',email:'aarav.visual@kletech.ac.in',role:location.pathname.startsWith('/admin')?'ADMINISTRATOR':location.pathname.startsWith('/coordinator')?'SPORTS_COORDINATOR':'STUDENT'};
 if(['/dashboard','/lobbies','/games','/create'].includes(location.pathname)||location.pathname.startsWith('/lobby/'))return <><div className="visualBanner"><strong>DESIGN CHECK · Isolated visual fixtures</strong><span>No database or email connection. All writes are rejected. This entry is excluded from the application build.</span><nav>{['dashboard','lobbies','games','create','coordinator','notifications','admin'].map(path=><Link key={path} to={'/'+path}>{path}</Link>)}<Link to={'/lobby/'+gameId}>lobby details</Link></nav></div><Routes>{['dashboard','lobbies','games'].map(page=><Route key={page} path={'/'+page} element={<StudentPages key={page+location.search} {...{user,Brand,page}}/>}/>)}<Route path="/create" element={<LobbyCreate {...{user,Brand}}/>}/><Route path="/lobby/:id" element={<LobbyDetails {...{user,Brand}}/>}/></Routes></>;
 if(location.pathname==='/student')return <StudentPreview user={user}/>;
 if(location.pathname==='/witness'||location.pathname==='/witness-dialog')return <WitnessPreview/>;
 if(location.pathname.startsWith('/admin'))return <><div className="visualBanner"><strong>VISUAL FIXTURES · No live data</strong><span>No database connection. All writes blocked. Populated settings/audit are simulated only.</span><nav><Link to="/admin">Admin gates</Link><Link to="/admin?state=populated">Populated admin</Link><Link to="/admin-access">Disabled access dialog</Link><Link to="/admin-settings">Disabled settings dialog</Link></nav></div>{location.pathname==='/admin-access'||location.pathname==='/admin-settings'?<div className="campus liveCampus liveOperations admin"><AdminCommandDialog kind={location.pathname==='/admin-access'?'access':'settings'} row={location.pathname==='/admin-access'?{id:'visual-student',full_name:'Ananya Krishnamurthy',role:'STUDENT',is_active:true}:null} available={false} onClose={()=>{window.location.hash='/admin';}} onSaved={()=>{throw Error('No visual fixture writes');}}/></div>:<AdminLive key={location.search} {...{user,Brand}}/>}</>;
 return <><div className="visualBanner"><strong>VISUAL FIXTURES · No live data</strong><span>No database connection. All write requests blocked.</span><nav><Link to={'/cases/'+caseId}>Case detail</Link><Link to="/cases">My cases</Link><Link to="/coordinator">Coordinator</Link><Link to="/notifications">Inbox</Link><Link to={'/cases/'+caseId+'?state=closed'}>Closed gate</Link><Link to="/attendance">Attendance</Link><Link to="/dialog">Disabled report form</Link></nav></div><Routes><Route path="/coordinator" element={<CoordinatorLive {...{user,Brand}}/>}/><Route path="/notifications" element={<NotificationsLive {...{user,Brand}}/>}/><Route path="/cases/:id" element={<AttendancePages key={location.search} {...{user,Brand}}/>}/><Route path="/attendance" element={<div className="campus liveCampus"><div className="campusContent"><LobbyAttendance gameId={gameId} user={user}/></div></div>}/><Route path="/dialog" element={<div className="campus liveCampus"><AttendanceCommandDialog kind="report" participant={{name:'Aarav Sharma'}} available={false} onClose={()=>{window.location.hash='/cases/'+caseId;}} onSubmit={()=>{throw new Error('Visual forms cannot submit');}}/></div>}/><Route path="*" element={<AttendancePages {...{user,Brand}}/>}/></Routes></>;
}
createRoot(document.getElementById('account-root')).render(<HashRouter><Preview/></HashRouter>);
const style=document.createElement('style');style.textContent='.visualBanner{position:relative;z-index:5;padding:14px 24px;background:#fff5d6;border-bottom:1px solid #dbc990;font:12px/1.6 "Space Mono",monospace}.visualBanner strong{display:block}.visualBanner nav{position:static;transform:none;left:auto;top:auto;width:auto;height:auto;display:flex;gap:10px 16px;flex-wrap:wrap;margin-top:8px}.visualBanner a{color:#4b3a0b;text-underline-offset:3px}';document.head.append(style);
