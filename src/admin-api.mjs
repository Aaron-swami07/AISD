export const administratorRoles=Object.freeze(['STUDENT','SPORTS_COORDINATOR','ADMINISTRATOR']);
export const isAdministrator=user=>user?.role==='ADMINISTRATOR';
export function createAdminClient(auth){
 return {
  capabilities:()=>auth.read('admin/capabilities'),
  users:({q='',role='',active='',after_id=null}={})=>{
   const query=new URLSearchParams({limit:'25'});
   if(q.trim())query.set('q',q.trim());if(role)query.set('role',role);
   if(active!==''&&active!==null&&active!==undefined)query.set('active',String(active));
   if(after_id)query.set('after_id',after_id);
   return auth.read('admin/users?'+query);
  },
  analytics:({start_date,end_date})=>auth.read('admin/analytics?'+new URLSearchParams({start_date,end_date})),
  settings:()=>auth.read('admin/settings'),
  audit:({cursor=null,target_user_id=''}={})=>{
   const query=new URLSearchParams({limit:'25'});
   if(cursor){if(!cursor.before_at||!cursor.before_id)throw new Error('Both audit cursor fields are required.');query.set('before_at',cursor.before_at);query.set('before_id',cursor.before_id);}
   if(target_user_id)query.set('target_user_id',target_user_id);
   return auth.read('admin/audit?'+query);
  },
  access:(id,command)=>auth.send('admin/users/'+encodeURIComponent(id)+'/access',command,'PATCH'),
  saveSettings:command=>auth.send('admin/settings',command,'PUT')
 };
}
export function adminCommand(kind,values,request_id,row){
 const common={request_id,reason:values.reason.trim()};
 return Object.freeze(kind==='access'?{...common,expected_role:row.role,expected_active:row.is_active,role:values.role,is_active:values.is_active}:
  {...common,expected_version:row?.version??0,campus_name:values.campus_name.trim(),announcement:values.announcement,
   registration_enabled:values.registration_enabled,lobby_creation_enabled:values.lobby_creation_enabled});
}
export function campusToday(now=new Date()){
 const parts=new Intl.DateTimeFormat('en-GB',{timeZone:'Asia/Kolkata',year:'numeric',month:'2-digit',day:'2-digit'}).formatToParts(now);
 const value=type=>parts.find(part=>part.type===type).value;
 return `${value('year')}-${value('month')}-${value('day')}`;
}
export function validAnalyticsRange({start_date,end_date}){
 if(!/^\d{4}-\d{2}-\d{2}$/.test(start_date)||!/^\d{4}-\d{2}-\d{2}$/.test(end_date))return false;
 const start=Date.parse(start_date+'T00:00:00Z'),end=Date.parse(end_date+'T00:00:00Z');
 return Number.isFinite(start)&&Number.isFinite(end)&&new Date(start).toISOString().slice(0,10)===start_date&&new Date(end).toISOString().slice(0,10)===end_date&&end>=start&&end-start<=365*86400000;
}
