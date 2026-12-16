// Development-only visual fixtures. No API proxy, database or email connection.
import {createServer} from 'vite';
import {readFile} from 'node:fs/promises';
import tailwind from 'tailwindcss';
import autoprefixer from 'autoprefixer';
const gameId='11111111-1111-4111-8111-111111111111',caseId='22222222-2222-4222-8222-222222222222';
const now=new Date(),stamp=offset=>new Date(now.getTime()+offset*3600000).toISOString();
const report={id:caseId,game_id:gameId,participant_id:'visual-participant',actor_user_id:'visual-reporter',occurred_at:stamp(-18),dispute_deadline:stamp(6),server_time:stamp(0),target_name:'Aarav Sharma',statement:'A player was not present when the group gathered. Please review the attendance evidence before deciding.',evidence:'The check-in list and a supporting statement are available for review.',stage:'AWAITING_RESPONSE',statements:[{id:'visual-statement',occurred_at:stamp(-17),statement:'I saw Aarav arrive and join the second set.',evidence:'We played on the same team.'}],response:{id:'visual-response',occurred_at:stamp(-16),statement:'I arrived after warm-up and played the second set.',evidence:'My check-in and teammate statement support this.'},decision:null,can_respond:false,can_review:false};
const game={id:gameId,sport:{id:'visual-sport',name:'Football',category:'OUTDOOR'},game_format:{id:'visual-format',name:'Five-a-side'},scheduled_start_at:stamp(-18),actual_end_at:stamp(-17),status:'COMPLETED',target_player_count:10,minimum_player_count:4,confirmed_player_count:8,is_creator:false,is_owner:false};
const displayGames=[{...game,scheduled_start_at:stamp(24),actual_end_at:stamp(25),status:'CONFIRMED',is_creator:true,is_owner:true},{...game,id:'33333333-3333-4333-8333-333333333333',sport:{id:'badminton',name:'Badminton',category:'INDOOR'},game_format:{id:'doubles',name:'Doubles'},scheduled_start_at:stamp(28),actual_end_at:stamp(29),status:'CONFIRMED',target_player_count:4,minimum_player_count:4,confirmed_player_count:2},{...game,id:'44444444-4444-4444-8444-444444444444',sport:{id:'basketball',name:'Basketball',category:'OUTDOOR'},game_format:{id:'3v3',name:'3v3'},scheduled_start_at:stamp(48),actual_end_at:stamp(49),status:'CONFIRMED',target_player_count:6,minimum_player_count:6,confirmed_player_count:3}];
const displayCatalog=displayGames.map(g=>({...g.sport,is_active:true,game_formats:[{...g.game_format,min_players:g.minimum_player_count,max_players:g.target_player_count,is_active:true}]}));
const fixturePlugin={name:'unisport-visual-fixtures',configureServer(server){server.middlewares.use(async(req,res,next)=>{
 const url=new URL(req.url,'http://127.0.0.1'),path=url.pathname;
 if(path.startsWith('/api/')){
  res.setHeader('Content-Type','application/json');res.setHeader('Cache-Control','no-store');
  if(req.method!=='GET'){res.statusCode=403;res.end(JSON.stringify({detail:'Visual fixtures are read-only. No database or email action exists in this preview.'}));return;}
  const closed=url.searchParams.get('visual_state')==='closed';
  if(closed&&(path.includes('attendance')||path.includes('no-show-reports')||path.includes('witness-opportunities'))){res.statusCode=503;res.end(JSON.stringify({detail:'Attendance is not activated. This is a simulated closed-gate view.'}));return;}
  let result;
  if(path.startsWith('/api/v1/students/me/')){
   if(url.searchParams.get('visual_state')==='closed'){res.statusCode=503;res.end(JSON.stringify({detail:'Personal games are temporarily unavailable. This is a simulated read error.'}));return;}
   const current=new Date(),personal={...game,id:gameId,scheduled_start_at:stamp(24),actual_end_at:null,status:'CONFIRMED',is_owner:false,sport:{...game.sport,name:'Badminton · Interdepartmental student sports community'},game_format:{...game.game_format,name:'Mixed doubles'}};
   const empty=url.searchParams.get('visual_state')==='empty';
   if(path.endsWith('/schedule'))result={items:empty?[]:url.searchParams.get('cursor')?[{...personal,id:'visual-third',status:'IN_PROGRESS'}]:[personal,{...personal,id:'visual-second',is_owner:true}],total:empty?0:3,next_cursor:!empty&&!url.searchParams.get('cursor')?'visual-next':null,server_time:current.toISOString(),timezone:'Asia/Kolkata'};
   else result={items:empty?[]:[{id:'visual-entry',game:personal,joined_at:stamp(-2),offer_state:'OPEN',offer:{id:'visual-offer',expires_at:new Date(current.getTime()+300000).toISOString()}},{id:'visual-expired-entry',game:{...personal,id:'visual-other-game',sport:{...personal.sport,name:'Football'}},joined_at:stamp(-3),offer_state:'EXPIRED',offer:null}],total:empty?0:2,next_cursor:null,server_time:current.toISOString(),timezone:'Asia/Kolkata'};
  }
  else if(path.endsWith('/witness-opportunities'))result={items:url.searchParams.get('visual_state')==='empty'?[]:[{report_id:caseId,game_id:gameId,target_name:'Ananya Krishnamurthy · Department of Computer Science',reported_at:stamp(-2),can_submit:true}],next_cursor:null,server_time:stamp(0)};
  else if(path.endsWith('/witness-eligibility'))result={report_id:caseId,game_id:gameId,target_name:'Ananya Krishnamurthy · Department of Computer Science',reported_at:stamp(-2),can_submit:true,server_time:stamp(0)};
  else if(path==='/api/v1/admin/capabilities')result={user_directory:true,game_analytics:true,user_management:false,configuration:false,administrative_audit:false,settings_read:url.searchParams.get('visual_state')==='populated',audit_read:url.searchParams.get('visual_state')==='populated'};
  else if(path==='/api/v1/admin/users'){
   const rows=[{id:'visual-user',full_name:'Aarav Sharma',email:'aarav.visual@kletech.ac.in',role:'ADMINISTRATOR',is_active:true,is_email_verified:true},{id:'visual-student',full_name:'Ananya Krishnamurthy · Department of Computer Science',email:'ananya.krishnamurthy.long-address@kletech.ac.in',role:'STUDENT',is_active:true,is_email_verified:true},{id:'visual-inactive',full_name:'Sam Roy',email:'sam.visual@kletech.ac.in',role:'SPORTS_COORDINATOR',is_active:false,is_email_verified:false}];
   const filtered=rows.filter(row=>(!url.searchParams.get('q')||(row.full_name+' '+row.email).toLowerCase().includes(url.searchParams.get('q').toLowerCase()))&&(!url.searchParams.get('role')||row.role===url.searchParams.get('role'))&&(!url.searchParams.get('active')||String(row.is_active)===url.searchParams.get('active')));
   result={items:url.searchParams.get('after_id')?filtered.slice(2):filtered.slice(0,2),next_after_id:!url.searchParams.get('after_id')&&filtered.length>2?filtered[1].id:null};
  }
  else if(path==='/api/v1/admin/analytics')result={start_date:url.searchParams.get('start_date'),end_date:url.searchParams.get('end_date'),timezone:'Asia/Kolkata',total_scheduled_games:24,non_cancelled_games:21,games_by_current_status:{CONFIRMED:10,IN_PROGRESS:2,COMPLETED:7,CANCELLED:3,CLOSED:1,ENDED_EARLY:1},definition:'Scheduled start in the inclusive campus date range; current lifecycle status. Non-cancelled excludes CANCELLED only. These counts are not attendance or participation rates.'};
  else if(path==='/api/v1/admin/settings')result={version:4,campus_name:'University campus · Sports and student activities',announcement:'Sports day registration opens next week. Please review your university timetable before joining a game.',registration_enabled:true,lobby_creation_enabled:false};
  else if(path==='/api/v1/admin/audit')result={items:[{id:'visual-event',actor_user_id:'11111111-1111-4111-8111-111111111111',target_user_id:null,action:'SETTINGS_CHANGED',occurred_at:stamp(-2),reason:'Reviewed the university sports announcement. <script>This text must remain plain text.</script>',before_state:{version:3,announcement:'Previous announcement'},after_state:{version:4,announcement:'Sports day registration opens next week. Review your timetable before joining.',registration_enabled:true,lobby_creation_enabled:false}}],next_cursor:null};
  else if(path==='/api/v1/sports')result=displayCatalog;
  else if(path==='/api/v1/games/slots'){
   const day=new Intl.DateTimeFormat('en-CA',{timeZone:'Asia/Kolkata',year:'numeric',month:'2-digit',day:'2-digit'}).format(new Date(Date.now()+86400000));
   result={items:[14,15,16,17].map(hour=>({id:'visual-slot-'+hour,campus_date:day,start_time:hour+':00:00',end_time:(hour+1)+':00:00',status:'AVAILABLE'}))};
  }
  else if(path==='/api/v1/games')result={items:url.searchParams.get('visual_state')==='empty'?[]:displayGames.filter(g=>!url.searchParams.get('sport_id')||g.sport.id===url.searchParams.get('sport_id')),next_cursor:null};
  else if(displayGames.some(g=>path==='/api/v1/games/'+g.id))result=displayGames.find(g=>path.endsWith('/'+g.id));
  else if(path.includes('/attendance'))result={game_id:gameId,server_time:stamp(0),schedule_available:true,can_check_in:false,records:path.endsWith('/me')?[{participant_id:'visual-self',name:'Aarav Sharma',state:'PRESENT',can_report:false}]:[{participant_id:'visual-self',name:'Aarav Sharma',state:'PRESENT',can_report:false},{participant_id:'visual-other',name:'Ira Rao',state:'PRESENT',can_report:false},{participant_id:'visual-third',name:'Sam Roy',state:'NO_SHOW_REPORTED',can_report:false}]};
  else if(path==='/api/v1/no-show-reports/me'||path==='/api/v1/coordinator/no-show-reports'){
   const stage=url.searchParams.get('stage');result={items:stage==='RESOLVED'?[]:[{...report,stage:stage==='READY_FOR_REVIEW'?'READY_FOR_REVIEW':report.stage}],next_cursor:null};
  }else if(path==='/api/v1/no-show-reports/'+caseId)result=report;
  else if(path==='/api/v1/notifications')result={items:[{id:'visual-notice',game_id:gameId,created_at:stamp(-1),kind:'NO_SHOW_RESPONSE_SUBMITTED',title:'A response is ready for review',body:'The student’s explanation has been preserved. Review the case after the response window closes.',read_at:null}],next_cursor:null};
  else if(path==='/api/v1/penalty-waivers')result=[];
  else if(path.endsWith('/ownership'))result={is_owner:false,offer:null};
  else if(path.endsWith('/waitlist/me'))result={status:'NONE',offer:null};
  else{res.statusCode=404;result={detail:'This route is not part of the visual fixtures.'};}
  res.end(JSON.stringify(result));return;
 }
 if(path!=='/__visual/')return next();
 try{const shell=await readFile('src/carousel.html','utf8');res.setHeader('Content-Type','text/html');res.end(await server.transformIndexHtml('/__visual/',shell.replace('<!-- ACCOUNT_APP -->','<script type="module" src="/test/visual-preview.jsx"></script>')));}catch(error){next(error);}
 });}};
const server=await createServer({configFile:false,plugins:[fixturePlugin],css:{postcss:{plugins:[tailwind({content:['./src/**/*.{jsx,js}','./test/visual-preview.jsx'],corePlugins:{preflight:false}}),autoprefixer()]}},server:{host:'127.0.0.1',port:5183,strictPort:true}});
await server.listen();server.printUrls();
console.log('Visual fixtures: http://127.0.0.1:5183/__visual/ — no databases; all writes rejected.');
