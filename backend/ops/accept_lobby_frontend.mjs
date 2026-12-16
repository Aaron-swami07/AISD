// Explicit local acceptance through the SAME clients used by LobbyCreate.
// Default is plan-only. --apply uses one existing synthetic host and keeps its
// new labelled lobby; it never modifies a real student's account or history.
import {readFile,writeFile,lstat} from 'node:fs/promises';
import {createAuthClient} from '../../src/auth-api.mjs';
import {createLobbyClient,validateDraft} from '../../src/lobby-api.mjs';
import {createGamesClient} from '../../src/games-api.mjs';
import {bookableSlots,campusSlotStart} from '../../src/slot-availability.mjs';

const root=new URL('../../',import.meta.url);
const directory=new URL('backend/.local-ops/setup/',root);
const resultPath=new URL('manual-lobby-client-result.json',directory);
const publicPath=new URL('src/demo-lobbies.json',root);
const base='http://127.0.0.1:5173/api/v1';
const ensure=(value,message)=>{if(!value)throw new Error(message);};
async function publish(id){
 const current=JSON.parse(await readFile(publicPath,'utf8'));
 await writeFile(publicPath,JSON.stringify({ids:[...new Set([...current.ids,id])]},null,2)+'\n');
}
async function run(){
 // The existing private parent inherits the owner/SYSTEM-only Windows ACL.
 for(const location of [new URL('backend/.local-ops/',root),directory]){
  const stat=await lstat(location);ensure(stat.isDirectory()&&!stat.isSymbolicLink(),'Private path must be a real directory.');
 }
 const receipt=JSON.parse(await readFile(new URL('demo-lobbies-receipt.json',directory),'utf8'));
 ensure(receipt.target==='unisport_ai'&&receipt.accounts.length===3,'Expected the approved existing demo receipt.');
 const account=receipt.accounts[0];
 ensure(account.name==='Demo Sports Host 1'&&account.email===`unisport.demo.${receipt.batch.slice(0,12)}.1@kletech.ac.in`,'Only the allocated synthetic account may be used.');
 const requests=[];
 const storage=new Map();
 const auth=createAuthClient({base,storage:{getItem:key=>storage.get(key),setItem:(key,value)=>storage.set(key,value),removeItem:key=>storage.delete(key)},fetcher:async(url,options)=>{
  const response=await fetch(url,{...options,redirect:'error'});
  requests.push({method:options.method,path:new URL(url).pathname,status:response.status});
  return response;
 }});
 const profile=await auth.login({email:account.email,password:account.password});
 ensure(profile.id===account.id&&profile.role==='STUDENT'&&profile.is_active&&profile.is_email_verified,'Expected active verified demo Student.');
 const games=createGamesClient(auth),lobbies=createLobbyClient(auth);
 let retained;
 try{retained=JSON.parse(await readFile(resultPath,'utf8'));}catch(error){if(error.code!=='ENOENT')throw error;}
 if(retained){
  ensure(retained.status==='READY'&&retained.demo_actor_id===account.id,'Prior attempt needs review; never automatically retry an ambiguous creation.');
  const game=await games.detail(retained.game_id);
  ensure(game.id===retained.game_id&&game.is_creator,'Retained demo identity changed.');
  await publish(game.id);
  return {status:'EXISTING_ACCEPTANCE_REUSED',additional_creates:0,game_id:game.id,requests};
 }
 const [sports,window]=await Promise.all([games.sports(),lobbies.slots()]);
 const format=sports.find(sport=>sport.name==='Badminton')?.game_formats.find(format=>format.name==='Singles');
 ensure(format,'Existing Badminton Singles format required.');
 const slot=bookableSlots(window.items,0).find(slot=>campusSlotStart(slot)>Date.now()+3*24*60*60*1000);
 ensure(slot,'No suitable future slot; no existing reservation changed.');
 const draft={game_format_id:format.id,starting_slot_id:slot.id,extension_minutes:'0',target_player_count:String(format.min_players)};
 ensure(Object.keys(validateDraft(draft,format,window.items)).length===0,'Real form draft failed validation.');
 // Exclusive receipt creation before POST: unknown outcomes cannot be retried.
 await writeFile(resultPath,JSON.stringify({status:'PENDING',demo_actor_id:account.id,draft},null,2),{flag:'wx'});
 const created=await lobbies.create(draft);
 const result={status:'CREATED_AWAITING_READBACK',demo_actor_id:account.id,game_id:created.id};
 await writeFile(resultPath,JSON.stringify(result,null,2));
 await publish(created.id);
 const [detail,listed,ownership,waitlist]=await Promise.all([games.detail(created.id),games.list(),lobbies.ownership(created.id),lobbies.waitlist(created.id)]);
 ensure(detail.is_creator&&detail.is_owner&&detail.confirmed_player_count===1&&detail.target_player_count===2&&detail.status==='CONFIRMED','Created lobby readback mismatch.');
 ensure(listed.items.some(game=>game.id===created.id),'New lobby missing from discovery.');
 ensure(ownership&&waitlist,'Lobby detail side panels did not load.');
 const createStatus=requests.findLast(request=>request.path==='/api/v1/games'&&request.method==='POST')?.status;
 ensure(createStatus===201,'Creation did not return 201.');
 Object.assign(result,{status:'READY',created_http_status:createStatus,scheduled_start_at:detail.scheduled_start_at,confirmed:1,target:2,discovery:true,detail_panels:true,requests});
 await writeFile(resultPath,JSON.stringify(result,null,2));
 return {...result,demo_actor_id:undefined};
}

if(!process.argv.includes('--apply')){
 console.log(JSON.stringify({status:'PLAN_ONLY',database_writes:0,new_lobbies:1,existing_synthetic_accounts_only:true}));
}else{
 try{console.log(JSON.stringify(await run()));}
 catch(error){console.log(JSON.stringify({status:'STOPPED_FOR_REVIEW',error_type:error.name,http_status:error.status||null,message:error.message,details_redacted:true}));process.exitCode=1;}
}
