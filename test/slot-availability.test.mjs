import test from 'node:test';
import assert from 'node:assert/strict';
import {bookableSlots,campusSlotStart,slotBookingError} from '../src/slot-availability.mjs';
import {validateDraft} from '../src/lobby-api.mjs';
const slot=(id,start,end,status='AVAILABLE',day='2026-12-16')=>({id,campus_date:day,start_time:start,end_time:end,status});
const rows=[slot('two','14:00:00','15:00:00'),slot('three','15:00:00','16:00:00'),slot('four','16:00:00','17:00:00'),slot('five','17:00:00','18:00:00')];
const now=Date.parse('2026-12-16T05:19:36Z');

test('the screenshot’s available 2 PM slot is excluded inside the four-hour cutoff',()=>{
 assert.equal(campusSlotStart(rows[0]),Date.parse('2026-12-16T08:30:00Z'));
 assert.deepEqual(bookableSlots(rows,0,now).map(s=>s.id),['three','four','five']);
 assert.match(slotBookingError(rows[0],rows,0,now),/more than four hours/);
});
test('exactly four hours is rejected; one millisecond beyond it remains eligible',()=>{
 const cutoff=Date.parse('2026-12-16T04:30:00Z');
 assert.equal(bookableSlots([rows[0]],0,cutoff-1).length,1);
 assert.equal(bookableSlots([rows[0]],0,cutoff).length,0);
 assert.equal(bookableSlots([rows[0]],0,cutoff+1).length,0);
});
test('all extension lengths require an available immediate successor on the same date',()=>{
 for(const extension of [15,30,45]){
  assert.deepEqual(bookableSlots(rows,extension,now).map(s=>s.id),['three','four']);
  assert.match(slotBookingError(rows[1],[rows[1],{...rows[2],status:'RESERVED'}],extension,now),/next consecutive/);
  assert.ok(slotBookingError(rows[1],[rows[1],{...rows[2],campus_date:'2026-12-17'}],extension,now));
  assert.ok(slotBookingError(rows[1],[rows[1],rows[3]],extension,now));
 }
 assert.equal(slotBookingError(rows[3],rows,0,now),'');
});
test('reserved, cancelled and invalid slots are excluded without mutating timetable data',()=>{
 const input=[{...rows[1],status:'RESERVED'},{...rows[2],status:'CANCELLED'},{...rows[3],start_time:'invalid'}];
 const previous=JSON.stringify(input);
 assert.deepEqual(bookableSlots(input,0,now),[]);
 assert.equal(JSON.stringify(input),previous);
 assert.ok(slotBookingError({...rows[1],end_time:null},[rows[1]],15,now));
});
test('availability is recalculated as time advances and extensions change',()=>{
 const later=Date.parse('2026-12-16T05:30:00Z');
 assert.equal(bookableSlots(rows,0,now).some(s=>s.id==='three'),true);
 assert.equal(bookableSlots(rows,0,later).some(s=>s.id==='three'),false);
 assert.equal(bookableSlots(rows,0,now).some(s=>s.id==='five'),true);
 assert.equal(bookableSlots(rows,15,now).some(s=>s.id==='five'),false);
});
test('submission rechecks the current clock and rejects stale choices or extension conflicts',()=>{
 const values={game_format_id:'f',starting_slot_id:'three',target_player_count:2,extension_minutes:0};
 const format={id:'f',min_players:2,max_players:2};
 assert.deepEqual(validateDraft(values,format,rows,now),{});
 assert.match(validateDraft(values,format,rows,Date.parse('2026-12-16T05:30:00Z')).starting_slot_id,/four hours/);
 assert.match(validateDraft({...values,extension_minutes:15},format,[rows[1]],now).starting_slot_id,/next consecutive/);
});
