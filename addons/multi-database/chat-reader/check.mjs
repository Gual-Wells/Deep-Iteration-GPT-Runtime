import assert from 'node:assert/strict';
import {accepts,acceptsSession,expiresAt,newSession,issue} from './auth.mjs';
import app from './entry.mjs';
const secret='ab'.repeat(32);
const end=Date.parse('2026-12-23T00:00:00+08:00');
const trio=t=>Promise.all(['A','B','C'].map(role=>issue(secret,role,t)));
const parts=await trio(end-1);
assert.equal(expiresAt(end-1),end);
assert.equal(expiresAt(end),end+604800000);
assert.deepEqual(parts,await trio(end-604800000));
assert(await accepts(parts,secret,end-1));
assert(!await accepts(parts,secret,end));
for (const i of [0,1,2]) {
  for (const bad of [null,parts[(i+1)%3],(await trio(end))[i],parts[i].slice(0,-1)+'!'])
    assert(!await accepts(parts.with(i,bad),secret,end-1));
}
const session=await newSession(secret,end-100);
assert(await acceptsSession(session,secret,end-1));
assert(!await acceptsSession(session,secret,end));
assert(!await acceptsSession(session,'cd'.repeat(32),end-1));
assert(!await acceptsSession(await newSession(secret,end-3600000),secret,end-1800000));
const base='https://example.invalid';
const env={CHAT_KEY_SECRET:secret,SERIES_DB:{prepare:()=>({
  bind:()=>({all:async()=>({results:[{id:'fixture',name:'<script>'}]})}),
  all:async()=>({results:[]})
})}};
const call=(path,options)=>app.fetch(new Request(base+path,options),env);
const [A,B,C]=await trio(Date.now());
const value=[A,B,C].join('.');
const headers={authorization:'Bearer '+value};
assert.equal((await call('/r/'+value)).status,404);
assert.equal((await call('/read?key='+value)).status,401);
assert.equal((await call('/read',{headers:{authorization:'Bearer '+A+'.'+B}})).status,401);
assert.equal((await call('/read',{headers,method:'POST'})).status,405);
const api=await call('/read',{headers});
assert.equal(api.status,200);
assert(!(await api.text()).includes(A));
const login=(form,origin=base,path='/login')=>call(path,{method:'POST',headers:{origin},body:new URLSearchParams(form)});
assert.equal((await login({A,B,C},'https://other.invalid')).status,403);
assert.equal((await login({A,B})).status,401);
assert.equal((await login({A,B,C:C+'&A='+A})).status,401);
const ok=await login({A,B,C});
assert.equal(ok.status,303);
const cookie=ok.headers.get('set-cookie');
assert.match(cookie,/HttpOnly; Secure; SameSite=Strict/);
assert(!cookie.includes(A));
const html=await call('/browse',{headers:{cookie}});
assert.equal(html.status,200);
assert.equal(html.headers.get('cache-control'),'private, no-store');
assert((await html.text()).includes('&lt;script&gt;'));
assert.equal((await call('/read',{headers:{cookie}})).status,401);
assert.match((await login({},base,'/logout')).headers.get('set-cookie'),/Max-Age=0/);
console.log('3-of-3, rollover, session, HTTP and browser tests passed.');
