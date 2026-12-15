export function createOperationsClient(auth){
 return {
  inbox:({cursor=null}={})=>{
   const query=new URLSearchParams({limit:'50'});
   if(cursor){if(!cursor.before_at||!cursor.before_id)throw new Error('Both notification cursor fields are required.');query.set('before_at',cursor.before_at);query.set('before_id',cursor.before_id);}
   return auth.read('notifications?'+query);
  },
  markRead:(id,read)=>auth.send('notifications/'+encodeURIComponent(id)+'/read',{read:!!read},'PATCH'),
  pendingWaivers:({offset=0}={})=>auth.read('penalty-waivers?'+new URLSearchParams({limit:'50',offset:String(offset)})),
  reviewWaiver:(id,decision,reason)=>auth.send('penalty-waivers/'+encodeURIComponent(id)+'/review',{decision,reason:reason.trim()}),
  cancelGame:(id,reason)=>auth.send('games/'+encodeURIComponent(id)+'/coordinator-cancel',{reason:reason.trim()})
 };
}
export function notificationRows(rows,{query='',filter='all'}={}){
 const needle=query.trim().toLowerCase();
 return rows.filter(n=>(filter==='all'||(filter==='unread'?!n.read_at:!!n.read_at))&&(!needle||[n.title,n.body,n.kind].some(v=>String(v).toLowerCase().includes(needle))));
}
export function mergeRows(previous,next){const rows=new Map(previous.map(n=>[n.id,n]));for(const row of next)rows.set(row.id,row);return [...rows.values()];}
export const isCoordinator=user=>user?.role==='SPORTS_COORDINATOR';
export const attendanceOperations=Object.freeze(['Attendance','No-show reports','Disputes']);
