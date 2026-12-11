import {access,localDB} from './admin.mjs';
import Campus,{openCounts} from './campus.jsx';
import React,{useState,useEffect,useLayoutEffect,useRef} from 'react';
import {createRoot} from 'react-dom/client';
import {createPortal} from 'react-dom';
import {HashRouter,Routes,Route,Link,useNavigate,Navigate} from 'react-router-dom';
import {authenticate,current,logout,updateProfile} from './accounts.js';
import './account.css';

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
function Field({label,id,value,change,error,pass,auto,placeholder,icon}){
 const [shown,toggle]=useState(false);
 return <div className="field"><label htmlFor={id}>{label}</label>
 <div className={'fieldBox flex items-center '+(error?'bad':'')}>
 <Icon type={icon}/><input id={id} type={pass&&!shown?'password':id==='email'?'email':'text'} required autoComplete={auto} value={value} onChange={e=>change(id,e.target.value)} placeholder={placeholder} aria-invalid={!!error} aria-describedby={error?id+'-error':undefined} maxLength={pass?256:120}/>
 {pass&&<button type="button" className="eye" onClick={()=>toggle(!shown)} aria-label={(shown?'Hide ':'Show ')+label.toLowerCase()}><Icon type={shown?'hidden':'eye'}/></button>}
 </div>{error&&<div className="error" id={id+'-error'}>{error}</div>}</div>
}
function Preferences({sports,set}){
 return <div className="flex flex-wrap gap-2 choices">{photos.map(({name})=>{
 const on=sports.includes(name);
 return <button key={name} type="button" aria-pressed={on} onClick={()=>set(on?sports.filter(s=>s!==name):[...sports,name])}><Icon type={on?'check':'plus'} size={16}/>{name}</button>
 })}</div>
}
function Account({mode,user,onUser}){
 const nav=useNavigate(),profile=mode==='profile',reg=mode==='register';
 const [details,set]=useState({name:user?.name||'',email:user?.email||'',password:'',confirm:'',sports:user?.sports||[]});
 const [step,next]=useState(profile),[errors,show]=useState({}),[busy,wait]=useState(false);
 const form=useRef(null),focusError=useRef(false);
 const change=(k,v)=>{set(s=>({...s,[k]:v}));show(e=>({...e,[k]:null,form:null}))};
 const field=(id,label,placeholder,icon,auto,pass=false)=><Field {...{id,label,placeholder,icon,auto,pass,change}} value={details[id]} error={errors[id]}/>;
 const title=profile?'Your profile':step?'Pick your sports':reg?'Create account':'Welcome back';
 useLayoutEffect(()=>{api.setPage(false);document.title=title+' · UniSport AI';window.scrollTo(0,0)},[title]);
 useEffect(()=>{if(focusError.current){focusError.current=false;form.current?.querySelector('[aria-invalid=true]')?.focus()}},[errors]);
 async function submit(e){
 e.preventDefault();if(busy)return;
 const {name,email,password,confirm,sports}=details,err={};
 if((reg||profile)&&!name.trim())err.name='Enter your full name.';
 if(!step){
 if(!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim()))err.email='Enter a valid email address.';
 if(!password)err.password='Enter your password.';
 else if(reg&&password.length<8)err.password='Use at least 8 characters.';
 if(reg&&confirm!==password)err.confirm='Passwords must match.';
 }
 focusError.current=Object.keys(err).length>0;show(err);if(focusError.current)return;
 if(reg&&!step){next(true);return}
 wait(true);
 try{
 const account=profile?updateProfile(user,{name:name.trim(),sports}):await authenticate(details,reg);
 onUser(account);const role=access(localDB(),account.id).role;nav(role==='Administrator'?'/admin':role==='Sports Coordinator'?'/coordinator':'/dashboard',{replace:true});
 }catch(ex){show({form:ex.name==='Error'?ex.message:'Browser storage is unavailable. Enable it to use demo accounts.'});if(reg)next(false)}
 finally{wait(false)}
 }
 return <div className="accountPage"><Gallery/>
 <section className="accountSide">
 <div className="topLine flex items-center justify-between"><Link className="dashboardLink" to="/dashboard">Dashboard</Link><Link to="/discover" className="browse inline-flex items-center gap-2">Browse sports <Icon type="diagonal" size={16}/></Link></div>
 <div className="formZone">
 <div key={title} className="accountIntro">
 {reg&&<div className="phase flex items-center gap-2"><span/><span className={step?'filled':''}/>{step?'02':'01'} / 02</div>}
 <h1>{title}<em>.</em></h1>
 <p>{profile?user.email:step?'Choose the sports you play. You can change these later.':reg?'Join your university’s sports community.':'Log in to find games and teammates on campus.'}</p></div>
 {!profile&&!step&&<div className="smallNotice">Local demo · Use a test email and password.</div>}
 <form noValidate onSubmit={submit} ref={form}>
 {(profile||reg&&!step)&&field('name','Full name','Your full name','person','name')}
 {!step&&<>
 {field('email','University email','you@university.edu','mail','username')}
 {field('password','Password',reg?'At least 8 characters':'Enter your password','lock',reg?'new-password':'current-password',true)}
 {reg&&field('confirm','Confirm password','Re-enter your password','lock','new-password',true)}
 </>}
 {step&&<>{profile&&<div className="prefLabel">Preferred sports</div>}<Preferences sports={details.sports} set={v=>change('sports',v)}/></>}
 {errors.form&&<div role="alert" className="error">{errors.form}</div>}
 <button disabled={busy} className="authSubmit flex items-center justify-center gap-3">{busy?'Please wait…':profile?'Save changes':step?'Create account':reg?'Continue':'Log in'}<Icon type="arrow"/></button>
 </form>
 <div className="switch">{profile?<button onClick={()=>{logout();onUser(null);nav('/login',{replace:true})}}>Log out</button>:step?<button onClick={()=>next(false)}>Back to account details</button>:reg?<>Already have an account? <Link to="/login">Log in</Link></>:<>New to UniSport AI? <Link to="/register">Create account</Link></>}</div>
 </div>
 <div className="notice flex items-center justify-center gap-2"><Icon type="lock" size={15}/>{profile?'Student profile saved in this browser.':'Local demo · Use a test email and password.'}</div>
 </section></div>
}
function Discover({user}){
 useLayoutEffect(()=>{document.title='UniSport AI · Discover campus games';api.setPage(true,openCounts());window.scrollTo(0,0)},[user]);
 return createPortal(user?<Link to="/profile" className="avatar" aria-label="Your profile" title={user.name}>{user.name.split(/\s+/).slice(0,2).map(s=>s[0]).join('').toUpperCase()}</Link>:<Link to="/login" className="loginLink">Log in</Link>,document.getElementById('identity'))
}
function App(){
 const [user,onUser]=useState(current);
 useEffect(()=>{const sync=()=>{if(user&&!current())onUser(null)};window.addEventListener('storage',sync);return()=>window.removeEventListener('storage',sync)},[user]);
 return <HashRouter><Routes>
 {['dashboard','lobbies','games','create','lobby/:id','notifications','coordinator','admin'].map(page=><Route key={page} path={'/'+page} element={<Campus key={page} page={page.split('/')[0]} user={user} Brand={Brand}/>}/>)}
 <Route path="/discover" element={<Discover user={user}/>}/>
 <Route path="/profile" element={user?<Account key="profile" mode="profile" {...{user,onUser}}/>:<Navigate to="/login" replace/>}/>
 {['login','register'].map(mode=><Route key={mode} path={'/'+mode} element={user?<Navigate to="/discover" replace/>:<Account key={mode} mode={mode} onUser={onUser}/>}/>)}
 <Route path="*" element={<Navigate to={user?'/dashboard':'/login'} replace/>}/>
 </Routes></HashRouter>
}
createRoot(document.getElementById('account-root')).render(<App/>);
