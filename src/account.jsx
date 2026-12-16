import {homeFor} from './auth-api.mjs';
import {Account,Verification,Frame} from './AuthPages.jsx';
import AdminLive from './AdminLive.jsx';
import StudentPages from './StudentPages.jsx';
import {LobbyCreate,LobbyDetails} from './LobbyLive.jsx';
import {NotificationsLive,CoordinatorLive} from './OperationsLive.jsx';
import {AttendancePages} from './AttendanceLive.jsx';
import React,{useState,useEffect,useLayoutEffect,useRef} from 'react';
import {createRoot} from 'react-dom/client';
import {createPortal} from 'react-dom';
import {HashRouter,Routes,Route,Link,useNavigate,Navigate} from 'react-router-dom';
import {current,logout} from './accounts.js';
import './account.css';
import './liquid-restore.css';

const api=window.unisport,photos=api.photos;
const icons={
 arrow:<path d="M4 12h16m-7-7 7 7-7 7"/>,
 diagonal:<path d="M5 19 19 5M6 5h13v13"/>,
 mail:<><rect x="2.5" y="4.5" width="19" height="15" rx="3"/><path d="m4 6 8 6 8-6"/></>,
 lock:<><rect x="4" y="10" width="16" height="11" rx="3"/><path d="M7.5 10V7a4.5 4.5 0 0 1 9 0v3M12 14v3"/></>,
 person:<><circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/></>,
 eye:<><path d="M2 12Q12-3 22 12 12 27 2 12Z"/><circle cx="12" cy="12" r="3"/></>,
 hidden:<><path d="m3 3 18 18M9 5.5Q16 3 22 12l-3 3m-4 3Q8 21 2 12l3-4"/></>,
 check:<path d="m4 12 5 5 11-11"/>,plus:<path d="M4 12h16M12 4v16"/>
};
function Icon({type,size=20}){return <svg width={size} height={size} viewBox="0 0 24 24" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" fill="none" aria-hidden="true">{icons[type]}</svg>}
function Brand(){return <Link className="authBrand brand" to="/dashboard" aria-label="UniSport AI home"><svg viewBox="0 0 48 38" fill="currentColor" aria-hidden="true"><path d="M9 2h10l-6 19a5 5 0 0 0 5 7h3l-3 9h-3C5 37 0 29 3 20zM35 2h11l-7 21c-3 9-10 14-19 14l3-9c3-1 5-3 6-7zM22 2h10l-7 21H15z"/></svg>UniSport<span>AI</span></Link>}
const scenes=[1,3,2,5];
function Gallery(){
 const [i,set]=useState(0),image=photos[scenes[i]];
 return <aside className="scene relative overflow-hidden" aria-label="Campus sports gallery">
 <img key={i} className="absolute inset-0 w-full h-full object-cover" src={image.url} alt={image.name}/>
 <div className="shade absolute inset-0"/>
 <Brand/>
 <div className="sceneBottom">
 <div className="sportTag flex items-center gap-2"><i/>{image.name}</div>
 <div className="slogan">Find your game.</div>
 <div className="flex items-center justify-between">
 <div className="sceneSteps flex items-center gap-2">{scenes.map((n,j)=><button type="button" key={n} onClick={()=>set(j)} aria-current={i===j} aria-label={'Show '+photos[n].name}/>)}</div>
 <div className="flex gap-2">{[-1,1].map(d=><button className="glassArrow" key={d} onClick={()=>set((i+d+scenes.length)%scenes.length)} aria-label={d<0?'Previous photo':'Next photo'}><Icon type="arrow"/></button>)}</div>
 </div></div></aside>
}
function Discover({user}){
 useLayoutEffect(()=>{document.title='UniSport AI · Discover campus games';api.setPage(true);window.scrollTo(0,0)},[user]);
 return createPortal(user?<Link to="/profile" className="avatar" aria-label="Your profile" title={user.name}>{user.name.split(/\s+/).slice(0,2).map(s=>s[0]).join('').toUpperCase()}</Link>:<Link to="/login" className="loginLink">Log in</Link>,document.getElementById('identity'))
}

const entry=new URL(window.location.href);
let verificationSecret=new URLSearchParams(entry.hash.split('?')[1]||entry.search).get('token')||'';
if(entry.pathname==='/verify-email'||entry.hash.startsWith('#/verify-email'))window.history.replaceState(null,'','/#/verify-email');
function App(){
 const [user,onUser]=useState(null),[loading,load]=useState(true),[error,fail]=useState('');
 const [initialToken]=useState(()=>{const value=verificationSecret;verificationSecret='';return value;});
 async function restore(){load(true);fail('');try{onUser(await current());}catch(e){if(![401,403].includes(e.status))fail(e.message);else onUser(null);}finally{load(false);}}
 useEffect(()=>{restore();},[]);
 useEffect(()=>{const expired=()=>onUser(null);window.addEventListener('unisport-auth-expired',expired);return()=>window.removeEventListener('unisport-auth-expired',expired);},[]);
 useEffect(()=>{if(!user)return;const timer=setInterval(()=>{current().then(onUser).catch(e=>{if([401,403].includes(e.status))onUser(null);});},60000);return()=>clearInterval(timer);},[user?.id]);
 return <HashRouter>{loading?<Frame Gallery={Gallery} title="Welcome" description="Checking your session…"><div role="status">Please wait…</div></Frame>:error?<Frame Gallery={Gallery} title="Let’s reconnect" description={error}><button className="authSubmit" onClick={restore}>Try again</button><div className="switch"><button onClick={()=>{logout();fail('');onUser(null);}}>Continue logged out</button></div></Frame>:<Routes>
 {['dashboard','lobbies','games'].map(page=><Route key={page} path={'/'+page} element={<StudentPages key={page} page={page} user={user} Brand={Brand}/>}/>)}
 <Route path="/create" element={<LobbyCreate user={user} Brand={Brand}/>}/>
 <Route path="/lobby/:id" element={<LobbyDetails key="lobby" user={user} Brand={Brand}/>}/>
 <Route path="/notifications" element={<NotificationsLive key={user?.id||'guest'} user={user} Brand={Brand}/>}/>
 <Route path="/cases" element={<AttendancePages key={user?.id||'guest'} user={user} Brand={Brand}/>}/>
 <Route path="/cases/:id" element={<AttendancePages key={user?.id||'guest'} user={user} Brand={Brand}/>}/>
 <Route path="/coordinator" element={<CoordinatorLive user={user} Brand={Brand}/>}/>
 <Route path="/admin" element={<AdminLive key={user?.id||'guest'} user={user} Brand={Brand}/>}/>
 <Route path="/discover" element={<Discover user={user}/>}/>
 <Route path="/verify-email" element={<Verification initialToken={initialToken} Gallery={Gallery}/>}/>
 <Route path="/profile" element={user?<Account key="profile" mode="profile" {...{user,onUser}} Gallery={Gallery}/>:<Navigate to="/login" replace/>}/>
 {['login','register'].map(mode=><Route key={mode} path={'/'+mode} element={user?<Navigate to={homeFor(user)} replace/>:<Account key={mode} mode={mode} onUser={onUser} Gallery={Gallery}/>}/>)}
 <Route path="*" element={<Navigate to={user?homeFor(user):'/login'} replace/>}/>
 </Routes>}</HashRouter>
}
createRoot(document.getElementById('account-root')).render(<App/>);
