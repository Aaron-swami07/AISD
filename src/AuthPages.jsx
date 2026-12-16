import React,{useState,useLayoutEffect} from 'react';
import {Link,useNavigate,useLocation} from 'react-router-dom';
import {auth} from './accounts.js';
import {homeFor} from './auth-api.mjs';

export function Frame({title,description,children,Gallery}){
 useLayoutEffect(()=>{window.unisport.setPage(false);document.title=title+' · UniSport AI';window.scrollTo(0,0)},[title]);
 return <div className="accountPage"><Gallery/><section className="accountSide"><div className="topLine flex items-center justify-between"><Link className="dashboardLink" to="/dashboard">Dashboard</Link><Link to="/discover" className="browse">Browse sports ↗</Link></div><div className="formZone"><div className="accountIntro"><h1>{title}<em>.</em></h1><p>{description}</p></div>{children}</div><div className="notice">University account · Verified email required</div></section></div>;
}
function Input({id,label,value,onChange,error,password=false,autoComplete}){
 const [visible,show]=useState(false);
 return <div className="field"><label htmlFor={id}>{label}</label><div className={'fieldBox flex items-center '+(error?'bad':'')}><input id={id} type={password&&!visible?'password':id==='email'?'email':'text'} value={value} onChange={e=>onChange(id,e.target.value)} autoComplete={autoComplete} required maxLength={id==='token'?2048:password?128:id==='email'?255:150} aria-invalid={!!error} aria-describedby={error?id+'-error':undefined}/>{password&&<button className="eye textToggle" type="button" onClick={()=>show(!visible)} aria-label={(visible?'Hide ':'Show ')+label.toLowerCase()}>{visible?'Hide':'Show'}</button>}</div>{error&&<div className="error" id={id+'-error'}>{error}</div>}</div>;
}
export function Account({mode,user,onUser,Gallery}){
 const nav=useNavigate(),reg=mode==='register';
 const [details,set]=useState({name:'',email:'',password:'',confirm:''}),[errors,show]=useState({}),[busy,wait]=useState(false);
 const change=(k,v)=>{set(s=>({...s,[k]:v}));show({})};
 const input=(id,label,password=false)=><Input {...{id,label,password}} value={details[id]} onChange={change} error={errors[id]} autoComplete={id==='name'?'name':id==='email'?'username':reg?'new-password':'current-password'}/>;
 async function submit(e){
  e.preventDefault();if(busy)return;
  const err={};
  if(reg&&details.name.trim().length<2)err.name='Enter your full name (at least 2 characters).';
  if(!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(details.email.trim()))err.email='Enter your university email address.';
  if(!details.password)err.password='Enter your password.';
  else if(reg&&(details.password.length<8||!/[a-z]/i.test(details.password)||!/[0-9]/.test(details.password)))err.password='Use 8–128 characters with a letter and a number.';
  if(reg&&details.password!==details.confirm)err.confirm='Passwords must match.';
  show(err);if(Object.keys(err).length){document.getElementById(Object.keys(err)[0])?.focus();return;}
  wait(true);
  try{
   if(reg){const result=await auth.register(details);nav('/verify-email',{replace:true,state:{email:details.email,sent:result.verification_email_sent,deliveryMode:result.delivery_mode}});}
   else{const account=await auth.login(details);onUser(account);nav(homeFor(account),{replace:true});}
  }catch(error){show({...error.fields,form:error.message});}
  finally{wait(false);set(s=>({...s,password:'',confirm:''}));}
 }
 if(mode==='profile')return <Frame Gallery={Gallery} title="Your profile" description="Your university account"><dl className="profileDetails"><dt>Full name</dt><dd>{user.full_name}</dd><dt>University email</dt><dd>{user.email}</dd><dt>Role</dt><dd>{user.role.replaceAll('_',' ')}</dd><dt>Email status</dt><dd>{user.is_email_verified?'Verified':'Verification required'}</dd></dl><Link className="authSubmit flex items-center justify-center" to={homeFor(user)}>Go to dashboard →</Link><div className="switch"><button onClick={()=>{auth.logout();onUser(null);nav('/login',{replace:true})}}>Log out</button></div></Frame>;
 return <Frame Gallery={Gallery} title={reg?'Create account':'Welcome back'} description={reg?'Join your university’s sports community.':'Log in to find games and teammates on campus.'}><form noValidate onSubmit={submit} aria-busy={busy}>
 {reg&&input('name','Full name')}{input('email','University email')}{input('password',reg?'Password (8–128 characters, letter + number)':'Password',true)}{reg&&input('confirm','Confirm password',true)}
 {errors.form&&<div role="alert" className="error">{errors.form}</div>}<button disabled={busy} className="authSubmit">{busy?'Please wait…':reg?'Create account':'Log in'} →</button></form>
 <div className="switch">{reg?<>Already have an account? <Link to="/login">Log in</Link></>:<>New to UniSport AI? <Link to="/register">Create account</Link></>}</div>{!reg&&<div className="switch"><Link to="/verify-email" state={{email:details.email}}>Verify email or request a new link</Link></div>}</Frame>;
}
export function Verification({initialToken,Gallery}){
 const location=useLocation();
 const [details,set]=useState({token:initialToken,email:location.state?.email||''}),[busy,wait]=useState(false),[errors,show]=useState({}),[done,finish]=useState(false);
 const [message,tell]=useState(location.state?.sent===false?'Your account was created, but the email could not be delivered. Request a new link below.':location.state?.sent?(location.state?.deliveryMode==='console'?'Your account was created. Ask the local demo operator for your verification link. External email is disabled.':'Your account was created. Check your university inbox and open the latest verification link.'):'Open your latest email link, or paste its verification token below.');
 const change=(k,v)=>{set(s=>({...s,[k]:v}));show({})};
 async function submit(e,resend=false){
  e.preventDefault();if(busy)return;
  if(resend&&!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(details.email.trim())){show({email:'Enter your university email address.'});return;}
  if(!resend&&!details.token.trim()){show({token:'Enter the token from your latest verification email.'});return;}
  wait(true);show({});tell('');
  try{const result=await(resend?auth.resend(details.email):auth.verify(details.token));tell(result.message);if(!resend){finish(true);set(s=>({...s,token:''}));}}
  catch(error){show({...error.fields,form:error.message});}finally{wait(false);}
 }
 return <Frame Gallery={Gallery} title={done?'Email verified':'Verify your email'} description={done?'Your account is ready. Log in to continue.':'One more step before your first game.'}>
 {message&&<div className="authStatus" role="status">{message}</div>}{!done&&<><form onSubmit={e=>submit(e)} noValidate aria-busy={busy}><Input id="token" label="Verification token or link" password autoComplete="off" value={details.token} onChange={change} error={errors.token}/><button disabled={busy} className="authSubmit">{busy?'Please wait…':'Verify email'}</button></form><form onSubmit={e=>submit(e,true)} noValidate aria-busy={busy}><Input id="email" label="University email" autoComplete="email" value={details.email} onChange={change} error={errors.email}/><button disabled={busy} className="authSecondary">Send a new verification link</button></form></>}
 {errors.form&&<div className="error" role="alert">{errors.form}</div>}<div className="switch"><Link to="/login">Back to login</Link></div></Frame>;
}
