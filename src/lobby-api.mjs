import {slotBookingError} from './slot-availability.mjs';
// Expose the activated booking actions. The API remains authoritative for
// deployment readiness, campus policy, verified accounts and every eligibility rule.
export const lobbyGate=Object.freeze({create:true,join:true,waitlistJoin:false,seatClaim:false,ownershipClaim:false,undoLeave:false});
export const gateNotice='Create or join an upcoming lobby. The server checks campus policy, eligibility, schedule conflicts and available seats.';
export function createLobbyClient(auth){
 const path=id=>'games/'+encodeURIComponent(id);
 return {
  slots:()=>auth.read('games/slots'), // Explicit only: this GET generates timetable rows.
  create:values=>auth.send('games',{game_format_id:values.game_format_id,starting_slot_id:values.starting_slot_id,extension_minutes:Number(values.extension_minutes),target_player_count:Number(values.target_player_count)}),
  join:id=>auth.send(path(id)+'/participants'),
  leave:id=>auth.send(path(id)+'/participants/me',undefined,'DELETE'),
  cancel:(id,reason)=>auth.send(path(id)+'/cancel',reason.trim()?{reason:reason.trim()}:{}),
  waitlist:id=>auth.read(path(id)+'/waitlist/me'),
  waitlistJoin:id=>auth.send(path(id)+'/waitlist'),
  removeWaitlist:id=>auth.send(path(id)+'/waitlist/me',undefined,'DELETE'),
  claimSeat:(id,offer)=>auth.send(path(id)+'/waitlist/claim',{offer_id:offer}),
  ownership:id=>auth.read(path(id)+'/ownership'),
  relinquish:(id,reason)=>auth.send(path(id)+'/ownership/relinquish',{reason:reason.trim()}),
  claimOwnership:(id,offer)=>auth.send(path(id)+'/ownership/claim',{offer_id:offer}),
  undoLeave:(id,event,request)=>auth.send(path(id)+'/participants/me/undo-leave',{leave_event_id:event,request_id:request})
 };
}
export function offerRemaining(offer,now=Date.now()){
 if(!offer||offer.expired||offer.status&&offer.status!=='OPEN')return 0;
 return Math.max(0,Math.ceil((Date.parse(offer.expires_at)-now)/1000))||0;
}
export function remainingLabel(seconds){return Math.floor(seconds/60)+':'+String(seconds%60).padStart(2,'0');}
export function lobbyPermissions(game,ownership,user,now=Date.now()){
 const student=user?.role==='STUDENT',upcoming=game.status==='CONFIRMED'&&Date.parse(game.scheduled_start_at)>now;
 const member=student&&!!ownership&&!ownership.denied;
 const owner=!!game.is_owner;
 return {member,owner,join:student&&upcoming&&!member&&!owner&&(game.confirmed_player_count??0)<(game.target_player_count??0),leave:student&&member&&!owner&&upcoming&&Date.parse(game.scheduled_start_at)-now>4*3600000,
  cancel:student&&owner&&upcoming,relinquish:student&&owner&&upcoming&&!!ownership&&!ownership.denied&&!ownership.offer,
  claim:student&&member&&!owner&&offerRemaining(ownership?.offer,now)>0};
}
export function validateDraft(values,format,slots,now=Date.now()){
 const errors={};
 if(!format||values.game_format_id!==format.id)errors.game_format_id='Select an available format.';
 const count=Number(values.target_player_count);
 if(!Number.isInteger(count)||!format||count<format.min_players||count>format.max_players)errors.target_player_count='Use a player count within the selected format’s limits.';
 if(![0,15,30,45].includes(Number(values.extension_minutes)))errors.extension_minutes='Choose 0, 15, 30 or 45 minutes.';
 const slotError=slotBookingError(slots.find(s=>s.id===values.starting_slot_id),slots,Number(values.extension_minutes),now);
 if(slotError)errors.starting_slot_id=slotError;
 return errors;
}
