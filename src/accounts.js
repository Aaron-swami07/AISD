import {access,localDB} from './admin.mjs';
// Browser-only demo. The API must own authentication and permissions in production.
const key='unisport-students-v1', session='unisport-session-v1';
function accounts(){return JSON.parse(localStorage.getItem(key)||'[]')}
async function derive(password,salt){
 const bytes=new TextEncoder(), subtle=crypto.subtle;
 if(!subtle)throw Error('Open this demo on localhost or HTTPS to use login.');
 const material=await subtle.importKey('raw',bytes.encode(password),'PBKDF2',false,['deriveBits']);
 const bits=await subtle.deriveBits({name:'PBKDF2',salt:bytes.encode(salt),iterations:600000,hash:'SHA-256'},material,256);
 return btoa(String.fromCharCode(...new Uint8Array(bits)));
}
export function current(){
 try{return accounts().find(a=>a.id===sessionStorage.getItem(session)&&access(localDB(),a.id).active)||null}catch{return null}
}
export function logout(){sessionStorage.removeItem(session)}
export async function authenticate({name,email,password,sports},register){
 email=email.trim().toLowerCase();
 let user=accounts().find(a=>a.email===email);
 if(register){
 if(localDB().settings?.registration===false)throw Error('Student registration is paused.');
 if(user)throw Error('This email is already registered on this device. Log in instead.');
 const salt=crypto.randomUUID(), hash=await derive(password,salt);
 user={id:crypto.randomUUID(),name:name.trim(),email,salt,hash,sports};
 const rows=accounts();
 if(rows.some(a=>a.email===email))throw Error('This email is already registered. Log in instead.');
 localStorage.setItem(key,JSON.stringify([...rows,user]));
 }else if(!user||await derive(password,user.salt)!==user.hash){
 throw Error('Email or password didn’t match. Use an account registered in this browser.');
 }
 if(!access(localDB(),user.id).active)throw Error('This account is suspended. Contact campus administration.');
 sessionStorage.setItem(session,user.id);return user;
}
export function updateProfile(user,values){
 const next={...user,...values};
 localStorage.setItem(key,JSON.stringify(accounts().map(row=>row.id===user.id?next:row)));
 return next;
}
