import {readFile} from 'node:fs/promises';
import path from 'node:path';
import {configFile} from './local-files.mjs';
import {d1} from './cloudflare.mjs';
import {registeredBucket} from './ownership-registry.mjs';
import {windowsProtect} from './onedrive-quota.mjs';
import {hfObjectStore} from '../worker/shared/hf-object-store.mjs';

export async function registeredFiles(userId,{resourceId=null,forWrite=false}={}) {
 const target=await registeredBucket(d1(),userId,{resourceId,forWrite});
 const config=JSON.parse(await readFile(configFile(),'utf8'));
 if(!path.isAbsolute(config.hfCredentialFile||''))throw Error('DIGR 未绑定 HF 凭据');
 const credentials=JSON.parse((await windowsProtect(await readFile(config.hfCredentialFile),true)).toString('utf8'));
 return hfObjectStore({...target,accessKeyId:credentials.accessKeyId,secretAccessKey:credentials.secretAccessKey});
}
