const sessionKey='unisport-api-session-v1';
export class ApiError extends Error {
 constructor(message,status=0,fields={}){super(message);this.name='ApiError';this.status=status;this.fields=fields;}
}
export function homeFor(user){return user.role==='ADMINISTRATOR'?'/admin':user.role==='SPORTS_COORDINATOR'?'/coordinator':'/dashboard';}
export function canAccess(user,page){return page==='admin'?user.role==='ADMINISTRATOR':page==='coordinator'?user.role==='SPORTS_COORDINATOR':true;}
export function verificationToken(value){
 const trimmed=value.trim();
 if(/^https?:\/\//i.test(trimmed)){
  try{const url=new URL(trimmed);return new URLSearchParams(url.hash.split('?')[1]||url.search).get('token')||'';}catch{return '';}
 }
 return trimmed;
}
export function createAuthClient({base='/api/v1',storage,fetcher=(...args)=>fetch(...args),onExpired=()=>{}}={}){
 let token='';try{token=storage?.getItem(sessionKey)||'';}catch{}
 const logout=()=>{token='';try{storage?.removeItem(sessionKey);}catch{}};
 async function request(path,body,protectedCall=false,resource=false,method){
  const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),15000);
  try{
   const response=await fetcher(base.replace(/\/$/,'')+(resource?'/':'/auth/')+path,{
    method:method||(body===undefined?'GET':'POST'),headers:{Accept:'application/json',...(body===undefined?{}:{'Content-Type':'application/json'}),...(protectedCall?{Authorization:'Bearer '+token}:{})},
    ...(body===undefined?{}:{body:JSON.stringify(body)}),signal:controller.signal,cache:'no-store',credentials:'omit',referrerPolicy:'no-referrer'
   });
   let data;try{data=response.status===204?null:await response.json();}catch{throw new ApiError('The service returned an unexpected response.',response.status);}
   if(!response.ok){
    if(protectedCall&&(response.status===401||(!resource&&response.status===403))){logout();onExpired();}
    const fields={};
    if(Array.isArray(data.detail))for(const error of data.detail){const field=error.loc?.at(-1);if(['full_name','email','password','token','game_format_id','starting_slot_id','extension_minutes','target_player_count','reason','statement','evidence','outcome','participant_id','request_id','expected_role','expected_active','role','is_active','expected_version','campus_name','announcement','registration_enabled','lobby_creation_enabled'].includes(field))fields[field==='full_name'?'name':field]=error.msg||'Check this field.';}
    const error=new ApiError(typeof data.detail==='string'?data.detail:data.detail?.outcome?'Recovery outcome: '+data.detail.outcome:response.status===422?'Please check the highlighted fields.':'The service is unavailable. Try again later.',response.status,fields);
    error.detail=data.detail;error.retryAfter=response.headers.get('Retry-After');throw error;
   }
   return data;
  }catch(error){if(error instanceof ApiError)throw error;throw new ApiError('Cannot reach the account service. Check your connection and try again.');}
  finally{clearTimeout(timer);}
 }
 const user=data=>({...data,name:data.full_name,authSource:'api'});
 return {
  logout,
  read:path=>request(path,undefined,true,true),
  send:(path,body,method='POST')=>request(path,method==='POST'?(body??{}):body,true,true,method),
  async current(){return token?user(await request('me',undefined,true)):null;},
  register:({name,email,password})=>request('register',{full_name:name.trim(),email:email.trim().toLowerCase(),password}),
  async login({email,password}){
   const data=await request('login',{email:email.trim().toLowerCase(),password});
   if(!data.access_token||!data.user)throw new ApiError('The account service returned an incomplete login response.');
   token=data.access_token;try{storage?.setItem(sessionKey,token);}catch{}
   try{return await this.current();}catch(error){logout();throw error;}
  },
  verify:value=>request('verify-email',{token:verificationToken(value)}),
  resend:email=>request('resend-verification',{email:email.trim().toLowerCase()})
 };
}
