const leadTimeMs=4*60*60*1000;
const extensions=new Set([0,15,30,45]);

// KLE's campus timetable is in IST, regardless of the browser's timezone.
export function campusSlotStart(slot){
 if(!slot||!/^\d{4}-\d{2}-\d{2}$/.test(slot.campus_date)||!/^\d{2}:\d{2}(?::\d{2}(?:\.\d{1,6})?)?$/.test(slot.start_time))return NaN;
 return Date.parse(slot.campus_date+'T'+slot.start_time+'+05:30');
}
function timeKey(value){return typeof value==='string'&&/^(?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d(?:\.\d{1,6})?)?$/.test(value)?value.slice(0,5):null;}
export function slotBookingError(slot,slots,extension=0,now=Date.now()){
 if(!slot||slot.status!=='AVAILABLE')return 'Choose an available campus slot. Refresh the timetable for current availability.';
 const start=campusSlotStart(slot);
 if(!Number.isFinite(start)||!Number.isFinite(now))return 'This slot’s start time is unavailable. Refresh the campus timetable.';
 if(start<=now+leadTimeMs)return 'Choose a slot starting more than four hours from now. Earlier slots cannot be booked.';
 if(!extensions.has(Number(extension)))return 'Choose 0, 15, 30 or 45 extra minutes.';
 if(Number(extension)>0){
  const end=timeKey(slot.end_time);
  const next=end&&slots.find(candidate=>candidate.campus_date===slot.campus_date&&timeKey(candidate.start_time)===end);
  if(!next||next.id===slot.id||next.status!=='AVAILABLE')return 'Extra playing time needs the next consecutive campus slot to be available. Choose another slot or no extension.';
 }
 return '';
}
export function bookableSlots(slots,extension=0,now=Date.now()){
 return slots.filter(slot=>!slotBookingError(slot,slots,extension,now));
}
