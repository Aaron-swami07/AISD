export function createAttendanceClient(auth){
 const game=id=>'games/'+encodeURIComponent(id),report=id=>'no-show-reports/'+encodeURIComponent(id);
 const evidence=body=>({request_id:body.request_id,statement:body.statement.trim(),evidence:(body.evidence||'').trim()});
 function page(path,{cursor=null,stage}={}){
  const query=new URLSearchParams({limit:'50'});
  if(stage)query.set('stage',stage);
  if(cursor){if(!cursor.before_at||!cursor.before_id)throw new Error('Both case cursor fields are required.');query.set('before_at',cursor.before_at);query.set('before_id',cursor.before_id);}
  return auth.read(path+'?'+query);
 }
 return {
  mine:id=>auth.read(game(id)+'/attendance/me'),roster:id=>auth.read(game(id)+'/attendance'),
  cases:options=>page('no-show-reports/me',options),queue:options=>page('coordinator/no-show-reports',options),
  case:id=>auth.read(report(id)),
  witnessOpportunities:(id,options)=>page(game(id)+'/witness-opportunities',options),
  witnessEligibility:id=>auth.read(report(id)+'/witness-eligibility'),
  checkIn:(id,body)=>auth.send(game(id)+'/attendance/check-in',{request_id:body.request_id}),
  report:(id,body)=>auth.send(game(id)+'/no-show-reports',{...evidence(body),participant_id:body.participant_id}),
  respond:(id,body)=>auth.send(report(id)+'/response',evidence(body)),
  statement:(id,body)=>auth.send(report(id)+'/statements',evidence(body)),
  decide:(id,body)=>auth.send('coordinator/'+report(id)+'/decision',{request_id:body.request_id,outcome:body.outcome,reason:body.reason.trim()})
 };
}
// Commands are held in component memory only. Explicit retry reuses the frozen
// payload and request ID; closing a page never submits or retries a command.
export function attendanceCommand(kind,values={},requestId){
 const base={request_id:requestId};
 if(kind==='checkIn')return Object.freeze(base);
 if(kind==='decide')return Object.freeze({...base,outcome:values.outcome,reason:values.reason.trim()});
 return Object.freeze({...base,statement:values.statement.trim(),evidence:(values.evidence||'').trim(),...(kind==='report'?{participant_id:values.participant_id}:{})});
}
export function remainingDisputeSeconds(row,elapsedMs=0){
 const remaining=Date.parse(row.dispute_deadline)-Date.parse(row.server_time)-Math.max(0,elapsedMs);
 return Number.isFinite(remaining)?Math.max(0,Math.ceil(remaining/1000)):0;
}
export function visibleCaseActions(row,coordinator=false,elapsedMs=0){
 return {respond:!!row.can_respond&&!row.decision&&remainingDisputeSeconds(row,elapsedMs)>0,
  review:coordinator&&!!row.can_review&&!row.decision};
}
export function caseStage(stage){return ({AWAITING_RESPONSE:'Response window open',READY_FOR_REVIEW:'Ready for coordinator review',CONFIRMED:'No-show confirmed',OVERTURNED:'No-show overturned'})[stage]||stage;}
export function witnessCanSubmit(context,gameId){return context?.can_submit===true&&context.game_id===gameId&&typeof context.report_id==='string'&&!!context.report_id;}
