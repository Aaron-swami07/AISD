export function createGamesClient(auth){
 return {
  sports:()=>auth.read('sports'),
  list:({sport='',status='CONFIRMED',cursor=null}={})=>{
   const query=new URLSearchParams({limit:'50'});
   if(sport)query.set('sport_id',sport);
   if(status)query.set('status',status);
   if(cursor)query.set('cursor',cursor);
   return auth.read('games?'+query);
  },
  detail:id=>auth.read('games/'+encodeURIComponent(id))
 };
}
export const campusZone='Asia/Kolkata';
export function campusDay(value){return new Intl.DateTimeFormat('en-CA',{timeZone:campusZone,year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date(value));}
export function gameTime(value){return new Intl.DateTimeFormat('en-IN',{timeZone:campusZone,day:'numeric',month:'short',hour:'numeric',minute:'2-digit'}).format(new Date(value));}
export function openSeats(game){return Math.max(0,game.target_player_count-game.confirmed_player_count);}
export function isUpcoming(game,now=Date.now()){return game.status==='CONFIRMED'&&Date.parse(game.scheduled_start_at)>now;}
export function selectGames(rows,{query='',date='',availability='',sort='soon'}={},now=Date.now()){
 const needle=query.trim().toLowerCase();
 return rows.filter(g=>(!needle||[g.sport.name,g.game_format.name].some(v=>v.toLowerCase().includes(needle)))&&(!date||campusDay(g.scheduled_start_at)===date)&&(!availability||(availability==='open'?isUpcoming(g,now)&&openSeats(g)>0:openSeats(g)===0)))
  .sort((a,b)=>sort==='spots'?openSeats(b)-openSeats(a)||Date.parse(a.scheduled_start_at)-Date.parse(b.scheduled_start_at):Date.parse(a.scheduled_start_at)-Date.parse(b.scheduled_start_at));
}
export function appendGames(previous,incoming){const rows=new Map(previous.map(g=>[g.id,g]));for(const game of incoming)rows.set(game.id,game);return [...rows.values()];}
