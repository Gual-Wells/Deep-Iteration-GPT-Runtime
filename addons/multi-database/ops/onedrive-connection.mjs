import {readFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {d1} from './cloudflare.mjs';
import {windowsProtect} from './onedrive-quota.mjs';

const oldDatabase='e9d0f4ee-a720-4fa9-8c45-3f1974243092';
const schema=new URL('../worker/migrations/0002_onedrive_connection.sql',import.meta.url);
const getRecord=db=>db.prepare('SELECT credentials,updated_at FROM storage_connection WHERE id=1').first();
const toBytes=value=>Uint8Array.from(atob(value),byte=>byte.charCodeAt(0));
const toBase64=value=>Buffer.from(value).toString('base64');
const protectedJson=async path=>JSON.parse((await windowsProtect(await readFile(path),true)).toString('utf8'));

async function keyFrom(filename){
 const {key}=await protectedJson(filename);
 const bytes=toBytes(key);
 if(bytes.length!==32)throw Error('OneDrive 加密密钥长度无效');
 return crypto.subtle.importKey('raw',bytes,'AES-GCM',false,['encrypt','decrypt']);
}

async function migrate(target, key) {
 const row=await getRecord(d1(oldDatabase));
 if(!row||!Number.isSafeInteger(row.updated_at))throw Error('旧 OneDrive 连接尚未登记');
 const envelope=JSON.parse(row.credentials);
 const decoded=JSON.parse(new TextDecoder().decode(await crypto.subtle.decrypt({name:'AES-GCM',iv:toBytes(envelope.iv)},key,toBytes(envelope.data))));
 if(!decoded.refreshToken||!decoded.accessToken)throw Error('旧连接记录无法核对');
 await target.prepare(await readFile(schema,'utf8')).run();
 await target.prepare('INSERT OR IGNORE INTO storage_connection(id,credentials,refresh_lock,updated_at) VALUES(1,?,0,?)').bind(row.credentials,row.updated_at).run();
 const saved=await getRecord(target);
 if(!saved?.credentials||saved.updated_at<row.updated_at)throw Error('DIGR 连接记录回读未完成');
 console.log(JSON.stringify({connected:true,migrated:true}));
}

async function install(target,key,filename) {
 const value=await protectedJson(filename);
 if(value.clientId!=='69e35375-8fe6-497b-9e02-7e7425058e19'||!value.refreshToken||!value.accessToken||
    value.scope!=='https://graph.microsoft.com/Files.ReadWrite.AppFolder offline_access')throw Error('OneDrive 应用连接无效');
 const iv=crypto.getRandomValues(new Uint8Array(12));
 const data=await crypto.subtle.encrypt({name:'AES-GCM',iv},key,new TextEncoder().encode(JSON.stringify(value)));
 const envelope=JSON.stringify({iv:toBase64(iv),data:toBase64(data)});
 const now=Date.now();
 await target.prepare(await readFile(schema,'utf8')).run();
 await target.prepare(`INSERT INTO storage_connection(id,credentials,refresh_lock,updated_at) VALUES(1,?,0,?)
  ON CONFLICT (id) DO UPDATE SET credentials=excluded.credentials,refresh_lock=0,updated_at=excluded.updated_at
  WHERE storage_connection.refresh_lock < ?`).bind(envelope,now,now).run();
 const saved=await getRecord(target);
 if(saved?.credentials!==envelope)throw Error('DIGR 连接记录更新未完成');
 console.log(JSON.stringify({connected:true,installed:true}));
}

if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
 try {
  const [action,keyfile,credentialFile]=process.argv.slice(2);
  if(!keyfile||!(action==='migrate'&&!credentialFile||action==='install'&&credentialFile))throw Error('使用 migrate KEYFILE 或 install KEYFILE CREDENTIALS');
  const key=await keyFrom(keyfile),target=d1();
  if(action==='migrate')await migrate(target,key);
  else await install(target,key,credentialFile);
 }catch {
  console.error('OneDrive 连接迁移或登记失败，请核对原有保护凭据与 D1 授权。');
  process.exitCode=1;
 }
}
