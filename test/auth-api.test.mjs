import {test} from 'node:test';
import assert from 'node:assert/strict';
import {createAuthClient,homeFor,canAccess,verificationToken} from '../src/auth-api.mjs';
const user={id:12,full_name:'Campus Player',email:'player@kletech.ac.in',role:'STUDENT',is_active:true,is_email_verified:true};
function setup(responses,initial=''){
 const calls=[],values=new Map(initial?[['unisport-api-session-v1',initial]]:[]);
 const storage={getItem:k=>values.get(k),setItem:(k,v)=>values.set(k,v),removeItem:k=>values.delete(k)};
 const client=createAuthClient({storage,fetcher:async(url,options)=>{
  calls.push({url,...options});const next=responses.shift();if(next instanceof Error)throw next;
  return new Response(JSON.stringify(next.data),{status:next.status||200,headers:{'Content-Type':'application/json'}});
 }});
 return {client,calls,values};
}
test('registration sends exact backend fields and never starts a session',async()=>{
 const {client,calls,values}=setup([{status:201,data:{user,verification_email_sent:false}}]);
 const result=await client.register({name:' Player ',email:' PLAYER@KLETECH.AC.IN ',password:'Example123',sports:['Football'],confirm:'ignored'});
 assert.deepEqual(JSON.parse(calls[0].body),{full_name:'Player',email:'player@kletech.ac.in',password:'Example123'});
 assert.equal(result.verification_email_sent,false);assert.equal(values.size,0);assert.equal(await client.current(),null);
});
test('login validates JWT with protected profile and uses authoritative role',async()=>{
 const {client,calls,values}=setup([{data:{access_token:'mock-only-jwt',user:{...user,role:'ADMINISTRATOR'}}},{data:user}]);
 const account=await client.login({email:user.email,password:'Example123'});
 assert.equal(calls[1].url,'/api/v1/auth/me');assert.equal(calls[1].headers.Authorization,'Bearer mock-only-jwt');
 assert.equal(account.name,user.full_name);assert.equal(homeFor(account),'/dashboard');assert.equal(values.size,1);
 client.logout();assert.equal(values.size,0);assert.equal(await client.current(),null);
});
test('restoring session asks backend rather than trusting browser profile',async()=>{
 const {client,calls}=setup([{data:user}],'existing-mock-jwt');
 assert.equal((await client.current()).id,12);assert.equal(calls[0].method,'GET');
});
for(const status of [401,403])test(`protected ${status} clears stored session`,async()=>{
 const {client,values}=setup([{status,data:{detail:'Session unavailable'}}],'mock-jwt');
 await assert.rejects(client.current(),e=>e.status===status);assert.equal(values.size,0);
});
test('network outage during restoration keeps session for retry',async()=>{
 const {client,values}=setup([new Error('offline')],'mock-jwt');
 await assert.rejects(client.current(),/Cannot reach/);assert.equal(values.size,1);
});
test('login forbidden response remains visible and does not create a session',async()=>{
 const {client,values}=setup([{status:403,data:{detail:'Verify your university email before logging in.'}}]);
 await assert.rejects(client.login({email:user.email,password:'Example123'}),e=>e.status===403&&e.message.includes('Verify'));assert.equal(values.size,0);
});
test('validation maps backend names without copying rejected values',async()=>{
 const {client}=setup([{status:422,data:{detail:[{loc:['body','full_name'],msg:'Too short',input:'private input'}]}}]);
 await assert.rejects(client.register({name:'A',email:user.email,password:'Example123'}),e=>e.fields.name==='Too short'&&!e.message.includes('private input'));
});
test('verification extracts raw token from path and hash links',async()=>{
 for(const link of ['https://example.test/verify-email?token=mock%2Btoken','https://example.test/#/verify-email?token=mock%2Btoken',' mock+token '])assert.equal(verificationToken(link),'mock+token');
 const {client,calls,values}=setup([{data:{user,message:'Verified'}}]);await client.verify('https://example.test/verify-email?token=mock%2Btoken');
 assert.deepEqual(JSON.parse(calls[0].body),{token:'mock+token'});assert.equal(values.size,0);
});
test('resend preserves generic message and rate limit; no automatic retries',async()=>{
 const {client,calls}=setup([{data:{message:'If an unverified account exists, instructions have been sent.'}},{status:429,data:{detail:'Please wait before resending.'}}]);
 assert.match((await client.resend(user.email)).message,/If an unverified/);
 await assert.rejects(client.resend(user.email),e=>e.status===429);assert.equal(calls.length,2);
});
test('failed token confirmation leaves backend error visible',async()=>{
 const {client}=setup([{status:400,data:{detail:'Verification token has expired.'}}]);
 await assert.rejects(client.verify('expired-mock-token'),e=>e.status===400&&e.message.includes('expired'));
});
test('backend roles control staff navigation',()=>{
 assert.equal(canAccess(user,'admin'),false);assert.equal(canAccess(user,'coordinator'),false);
 assert.equal(homeFor({...user,role:'ADMINISTRATOR'}),'/admin');assert.equal(homeFor({...user,role:'SPORTS_COORDINATOR'}),'/coordinator');
});
