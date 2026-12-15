export function createStudentClient(auth){
 const page=(kind,{cursor=null}={})=>{
  const query=new URLSearchParams({limit:'10'});
  if(cursor)query.set('cursor',cursor);
  return auth.read('students/me/'+kind+'?'+query);
 };
 return {schedule:options=>page('schedule',options),waitlist:options=>page('waitlist',options)};
}

export function appendPersonal(previous,incoming){
 const rows=new Map(previous.map(row=>[row.id,row]));
 for(const row of incoming)rows.set(row.id,row);
 return [...rows.values()];
}

export function personalOfferSeconds(entry,serverTime,elapsedMs=0){
 if(entry.offer_state!=='OPEN'||!entry.offer)return 0;
 const end=Math.min(Date.parse(entry.offer.expires_at),Date.parse(entry.game.scheduled_start_at));
 const now=Date.parse(serverTime)+Math.max(0,elapsedMs);
 return Number.isFinite(end)&&Number.isFinite(now)?Math.max(0,Math.min(600,Math.ceil((end-now)/1000))):0;
}

export function offerClock(seconds){return Math.floor(seconds/60)+':'+String(seconds%60).padStart(2,'0');}
