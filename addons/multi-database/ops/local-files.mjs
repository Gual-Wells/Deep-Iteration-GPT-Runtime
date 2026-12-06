import {readFile} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import policy from '../series-storage.json' with {type:'json'};
import {hfObjectStore} from '../worker/shared/hf-object-store.mjs';
import {windowsProtect} from './onedrive-quota.mjs';
export {graphRequest,downloadItem} from './onedrive-quota.mjs';

export const root=fileURLToPath(new URL('../',import.meta.url));
export const configFile=()=>process.env.DIGR_STORAGE_LOCAL_CONFIG||path.join(root,'.cache/series-storage-local.json');

export async function localSeriesFiles(project,{forWrite=false}={}) {
 const pool=policy.filePools.huggingface,bucket=pool.buckets[project];
 if(!Object.hasOwn(pool.buckets,project))throw Error('项目文件接口无效');
 if(forWrite){
  const resource=policy.resources.find(value=>value.id===pool.resourceId);
  if(resource?.state!=='active'||!policy.allocations[project].some(value=>value.resourceId===pool.resourceId&&value.mode==='current'))
   throw Error('当前分配未启用该项目的新文件写入');
 }
 const config=JSON.parse(await readFile(configFile(),'utf8'));
 if(!path.isAbsolute(config.hfCredentialFile||''))throw Error('DIGR 未绑定 HF 凭据');
 const credentials=JSON.parse((await windowsProtect(await readFile(config.hfCredentialFile),true)).toString('utf8'));
 return hfObjectStore({namespace:pool.namespace,bucket,accessKeyId:credentials.accessKeyId,secretAccessKey:credentials.secretAccessKey});
}
