import {readFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {d1} from './cloudflare.mjs';
import {SERIES_STORAGE_RESOURCE_IDS} from '../worker/series-storage.js';

const sourceDB='e9d0f4ee-a720-4fa9-8c45-3f1974243092';
const columns=['resource_id','write_version','revision','observed_at','attempted_at','snapshot_json','failed'];
const select='SELECT '+columns.join(',')+' FROM service_series_storage ORDER BY resource_id';
const newerAttempt=`excluded.revision>=service_series_storage.revision
 AND excluded.attempted_at>=service_series_storage.attempted_at
 AND (excluded.revision>service_series_storage.revision OR excluded.attempted_at>service_series_storage.attempted_at OR excluded.failed<service_series_storage.failed)`;
const newerMeasurement=`excluded.observed_at IS NOT NULL
 AND (service_series_storage.observed_at IS NULL OR excluded.observed_at>service_series_storage.observed_at)`;
const insert=`INSERT INTO service_series_storage (${columns.join(',')}) VALUES (?,?,?,?,?,?,?)
 ON CONFLICT(resource_id) DO UPDATE SET
 write_version=MAX(service_series_storage.write_version,excluded.write_version)+1,
 revision=CASE WHEN ${newerAttempt} THEN excluded.revision ELSE service_series_storage.revision END,
 attempted_at=CASE WHEN ${newerAttempt} THEN excluded.attempted_at ELSE service_series_storage.attempted_at END,
 failed=CASE WHEN ${newerAttempt} THEN excluded.failed ELSE service_series_storage.failed END,
 observed_at=CASE WHEN ${newerMeasurement} THEN excluded.observed_at ELSE service_series_storage.observed_at END,
 snapshot_json=CASE WHEN ${newerMeasurement} THEN excluded.snapshot_json ELSE service_series_storage.snapshot_json END
 WHERE (${newerAttempt}) OR (${newerMeasurement})`;

export async function copyRegistry(source,target) {
 const {results:rows}=await source.prepare(select).all();
 if(!rows.length||rows.some(row=>!SERIES_STORAGE_RESOURCE_IDS.includes(row.resource_id)))throw Error('原系列容量记录无法核对');
 const schema=await readFile(new URL('../worker/migrations/0001_series_storage.sql',import.meta.url),'utf8');
 await target.prepare(schema).run();
 let changed=0;
 for(const row of rows)changed+=Number((await target.prepare(insert).bind(...columns.map(key=>row[key])).run()).meta?.changes??0);
 const {results:copied}=await target.prepare(select).all();
 const copiedById=new Map(copied.map(row=>[row.resource_id,row]));
 for(const row of rows){
  const saved=copiedById.get(row.resource_id);
  if(!saved||saved.revision<row.revision||saved.attempted_at<row.attempted_at||
     row.observed_at!==null&&(saved.observed_at===null||saved.observed_at<row.observed_at)||
     row.observed_at!==null&&saved.observed_at===row.observed_at&&saved.snapshot_json!==row.snapshot_json)throw Error('接管库回读与原记录不一致');
 }
 return {sourceRows:rows.length,targetRows:copied.length,changed};
}

if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
 console.log(JSON.stringify(await copyRegistry(d1(sourceDB),d1())));
}
