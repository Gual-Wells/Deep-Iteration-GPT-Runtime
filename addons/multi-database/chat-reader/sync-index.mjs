import {readFile,lstat} from 'node:fs/promises';
import {digest,safeFile,credentialName} from './common.mjs';
import {d1} from '../ops/cloudflare.mjs';

// Run only on the trusted archive host. Do not interpret registry locators as commands.
const id=process.argv[2];
const db=d1();
const entry=await db.prepare("SELECT locator,binding_source FROM storage_resources WHERE resource_id=? AND provider='local' AND kind='experiment-raw-index'").bind(id).first();
const root='D:/CodexStorage/workspaces/';
if(!entry?.locator.startsWith(root)) throw Error('Outside archive workspace');
const rel=entry.locator.slice(root.length);
if(!safeFile(rel)||!/^[a-zA-Z0-9_.\/-]+\/source\.json$/.test(rel)||credentialName(rel)) throw Error('Invalid index');
let path=root.slice(0,-1);
for(const name of rel.split('/')){
  path+='/'+name;
  const s=await lstat(path);
  if(s.isSymbolicLink()||(!s.isDirectory()&&!s.isFile())) throw Error('Unexpected path');
}
const raw=await readFile(path);
const sha=await digest(raw);
if(!entry.binding_source.includes('index SHA256 '+sha)||raw.length>500000) throw Error('Unverified index');
const body=raw.toString('utf8');
for(const row of JSON.parse(body)){
  const url=new URL(row.url);
  if(url.origin!=='https://huggingface.co'||url.search||url.hash||url.username||url.password||
     !safeFile(row.path)||credentialName(row.path)||!(/^[0-9a-f]{64}$/.test(row.sha256))||
     Object.keys(row).some(k=>!['path','sha256','url','bytes','size','repo','rev'].includes(k))) throw Error('Review index fields');
}
await db.prepare('INSERT INTO reader_indexes(resource_id,sha256,body) VALUES(?,?,?) ON CONFLICT(resource_id) DO NOTHING').bind(id,sha,body).run();
const saved=await db.prepare('SELECT body FROM reader_indexes WHERE resource_id=?').bind(id).first();
if(saved.body!==body) throw Error('Index readback mismatch');
console.log('Index verified',sha);
