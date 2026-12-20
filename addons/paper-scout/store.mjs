// DIGR Paper Scout. Rely on the registered-files gateway and its digest verification.
import {pathToFileURL} from 'node:url';
import {readFile,open,mkdir,stat,lstat,link,unlink,statfs} from 'node:fs/promises';
import {resolve,dirname,parse,relative,sep,isAbsolute} from 'node:path';
import {createHash,randomUUID} from 'node:crypto';
const hash=a=>createHash('sha256').update(a).digest('hex');
const fail=s=>{throw Error(s)};
const check=(b,m)=>{if(!b)fail(m)};
const dig=/^[a-f0-9]{64}$/;
const retry=async f=>{for(let n=0;;n++){try{return await f()}catch(e){if(n===3)throw e;await new Promise(r=>setTimeout(r,1000*(n+1)))}}};
async function safe(p,create=false){
 const f=resolve(p),root=process.env.SCOUT_HOME&&resolve(process.env.SCOUT_HOME);
 check(root,'SCOUT_HOME required');
 const sub=relative(root,f);
 check(sub && sub!=='..'&&!sub.startsWith('..'+sep)&&!isAbsolute(sub),'outside selected workspace');
 let curr=parse(f).root;
 for(const s of f.slice(curr.length).split(sep)){
  check(s&&!s.includes(':'),'invalid component');curr=resolve(curr,s);
  const x=await lstat(curr).catch(e=>{if(e.code!=='ENOENT')throw e});
  if(!x&&curr===f&&create)return f;
  if(!x&&create&&curr!==f)await mkdir(curr);
  else check(x&&!x.isSymbolicLink()&&(curr===f?x.isFile():x.isDirectory()),'unsafe file path');
 }
 return f
}
async function execute(){
 const [action,config,...args]=process.argv.slice(2);
 check(['put','restore','check','list'].includes(action)&&config&&process.env.DIGR_OPS,'usage: store.mjs put|restore|check|list CONFIG ...');
 const {id,rid}=JSON.parse(await readFile(await safe(config),'utf8'));
 const base=pathToFileURL(resolve(process.env.DIGR_OPS)+sep).href;
 const {d1}=await import(base+'cloudflare.mjs');
 const {registerOwnership,readOwnershipRegistry}=await import(base+'ownership-registry.mjs');
 const {registeredFiles}=await import(base+'registered-files.mjs');
 const db=d1(),reg=()=>retry(()=>readOwnershipRegistry(db,id)),own=await reg();
 check(own.users.some(u=>u.id===id)&&own.resources.some(r=>r.id===rid&&r.mode==='current'),'no registration');
 const api=await retry(()=>registeredFiles(id,{resourceId:rid,forWrite:action==='put'}));
 const info=async key=>{
  const item=own.resources.find(v=>v.id===key&&v.mode==='current'&&v.kind==='file-manifest');
  check(item&&key.startsWith('hf-file-')&&dig.test(key.slice(8)),'not indexed for project');
  const o=await retry(()=>api.getContent(key.slice(8)));
  check(o&&o.digest===key.slice(8),'missing object');
  const m=await o.json();check(m.path===item.name&&dig.test(m.sha256)&&m.chunks&&m.bytes>0,'bad manifest');
  let at=0;for(const c of m.chunks){check(c.offset===at&&dig.test(c.digest)&&c.bytes>0,'invalid chunk');at+=c.bytes}
  check(at===m.bytes,'manifest length');return m
 };
 if(action==='list'){
  for(const r of own.resources)if(r.kind==='file-manifest'&&r.relation==='owner')console.log(r.id,r.name);
  return
 }
 if(action==='restore'||action==='check'){
  const [key,output]=args, m=await info(key);
  let h=createHash('sha256'),f,temp,file;
  if(action==='restore'){
   file=await safe(output,true);
   const fs=await statfs(dirname(file));check(fs.bavail*fs.bsize>m.bytes,'insufficient free space');
   const exists=await lstat(file).catch(e=>{if(e.code!=='ENOENT')throw e});
   check(!exists,'restore will not overwrite an existing file');
   temp=file+'.part-'+randomUUID();f=await open(temp,'wx')
  }
  try{
   for(const part of m.chunks){
    const o=await retry(()=>api.getContent(part.digest));check(o&&o.bytes===part.bytes,'stored length changed');
    const b=Buffer.from(await o.arrayBuffer());check(hash(b)===part.digest,'digest mismatch');
    h.update(b);if(f)await f.writeFile(b)
   }
   check(h.digest('hex')===m.sha256,'file digest');
   if(f){await f.sync();await f.close();f=null;await link(temp,file)}
  }finally{if(f)await f.close();if(temp)await unlink(temp)}
  console.log(JSON.stringify({key,name:m.path,bytes:m.bytes,sha256:m.sha256,verified:true}));return
 }
 const put=async(b)=>{
  const digest=hash(b),r=await retry(()=>api.putContent(b));
  check(r.digest===digest&&r.bytes===b.length,'write verification');
  const o=await retry(()=>api.getContent(digest));check(o&&o.bytes===b.length&&hash(Buffer.from(await o.arrayBuffer()))===digest,'read back mismatch');
  return r
 };
 for(const input of args){
  const file=await safe(input),name=parse(file).base;
  check(/^[a-zA-Z0-9][-a-zA-Z0-9_.]{0,140}$/.test(name),'use versioned ASCII names');
  const h=createHash('sha256'),chunks=[];let offset=0;
  const handle=await open(file,'r');
  try{
   const n=(await handle.stat()).size;check(n>0,'empty source');
   while(offset<n){
    const b=Buffer.alloc(Math.min(8388608,n-offset));
    check((await handle.read(b,0,b.length,offset)).bytesRead===b.length,'short read');h.update(b);
    const digest=hash(b);
    const old=await retry(()=>api.contentHead(digest));
    if(old){const r=await retry(()=>api.getContent(digest));check(r&&hash(Buffer.from(await r.arrayBuffer()))===digest,'existing chunk mismatch')}
    else await put(b);
    chunks.push({offset,digest,bytes:b.length});offset+=b.length
   }
  }finally{await handle.close()}
  const m={format:'logistics-experiment-file-v1',owner:id,path:name,bytes:offset,sha256:h.digest('hex'),chunks,source:'DIGR Paper Scout / immutable project snapshot'};
  const ref=await put(Buffer.from(JSON.stringify(m)));const l=ref.location;
  const entry={id:'hf-file-'+ref.digest,name,kind:'file-manifest',owner:id,provider:'huggingface',locator:[l.namespace,l.bucket,l.key].join('/'),source:m.source};
  const records=(await reg()).resources;
  if(records.some(x=>x.name===name&&x.id!==entry.id&&x.relation==='owner'))fail('name already registered with another digest');
  if(!records.some(r=>r.id===entry.id&&r.relation==='owner'))await registerOwnership(db,{resources:[entry]});
  check((await reg()).resources.some(x=>x.id===entry.id&&x.relation==='owner'&&x.mode==='current'&&x.locator===entry.locator),'registration');
  console.log(JSON.stringify({key:entry.id,name,bytes:m.bytes,sha256:m.sha256,verified:true}))
 }
}
execute().catch(e=>{console.error(String(e.message).replace(/https?:\S+/g,'[url]').replace(/[a-zA-Z0-9_\-]{30,}/g,'[id]').slice(0,160));process.exitCode=1});
