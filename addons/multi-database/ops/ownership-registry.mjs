import {readFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
import {d1} from './cloudflare.mjs';

function required(value, label) {
 if (typeof value !== 'string' || !value.trim()) throw Error('缺少' + label);
 return value.trim().normalize('NFC');
}

const sql = (statement, ...params) => ({sql:statement, params});

export async function installOwnershipRegistry(db) {
 const schema=await readFile(new URL('../worker/migrations/0003_storage_ownership.sql',import.meta.url),'utf8');
 await db.batch([sql(schema)]);
}

export async function registerOwnership(db, {users=[], resources=[]}, now=Date.now()) {
 const statements=[];
 for (const user of users) {
  const id=required(user.id,'用户编号');
  const name=required(user.name,'用户名称');
  statements.push(sql(`INSERT INTO storage_users(user_id,display_name,registered_at) VALUES(?,?,?)
   ON CONFLICT(user_id) DO UPDATE SET display_name=excluded.display_name`,id,name,now));
 }

 for (const resource of resources) {
  const id=required(resource.id,'资源编号');
  const owner=required(resource.owner,'所属用户');
  const name=required(resource.name,'资源名称');
  const kind=required(resource.kind,'资源类型');
  const provider=resource.provider==null?null:required(resource.provider,'供应商');
  const locator=resource.locator==null?null:required(resource.locator,'资源定位');
  if ((provider===null)!==(locator===null)) throw Error('供应商与资源定位须一并登记');
  const source=required(resource.source,'归属依据');
  statements.push(sql(`INSERT INTO storage_resources
    (resource_id,display_name,kind,provider,locator,binding_source,registered_at) VALUES(?,?,?,?,?,?,?)
    ON CONFLICT(resource_id) DO UPDATE SET
     display_name=excluded.display_name,
     kind=CASE WHEN excluded.provider IS NULL THEN storage_resources.kind ELSE excluded.kind END,
     provider=COALESCE(excluded.provider,storage_resources.provider),
     locator=COALESCE(excluded.locator,storage_resources.locator),
     binding_source=CASE WHEN excluded.provider IS NULL THEN storage_resources.binding_source ELSE excluded.binding_source END`,
   id,name,kind,provider,locator,source,now));
  statements.push(sql(`INSERT INTO storage_user_resource_index(user_id,resource_id,relation,mode,recorded_at)
    VALUES (?,?,'owner','current',?)
    ON CONFLICT(user_id,resource_id) DO UPDATE SET relation='owner',mode='current'`,owner,id,now));
  for (const share of resource.sharedWith??[]) {
   statements.push(sql(`INSERT INTO storage_user_resource_index(user_id,resource_id,relation,mode,recorded_at)
     VALUES (?,?,'shared',?,?) ON CONFLICT(user_id,resource_id) DO UPDATE SET mode=excluded.mode
     WHERE storage_user_resource_index.relation='shared'`,
    required(share.user,'共用用户'),id,share.mode??'current',now));
  }
 }
 if (statements.length) await db.batch(statements);
 return {users:users.length,resources:resources.length};
}

export async function readOwnershipRegistry(db, userId=null) {
 const who=userId===null?null:required(userId,'用户编号');
 const userQuery='SELECT user_id AS id, display_name AS name FROM storage_users';
 const resourceQuery=`SELECT i.user_id AS userId, i.relation, i.mode, r.resource_id AS id,
   r.display_name AS name, r.kind, r.provider, r.locator, r.binding_source AS source
  FROM storage_user_resource_index AS i JOIN storage_resources AS r USING(resource_id)`;
 const [users,resources]=await db.batch(who===null?[
  sql(userQuery+' ORDER BY user_id'),
  sql(resourceQuery+' ORDER BY i.user_id,r.resource_id'),
 ]:[
  sql(userQuery+' WHERE user_id=?',who),
  sql(resourceQuery+' WHERE i.user_id=? ORDER BY r.resource_id',who),
 ]);
 return {users:users.results,resources:resources.results};
}

export async function changeOwner(db, resourceId, from, to, now=Date.now()) {
 resourceId=required(resourceId,'资源编号');
 from=required(from,'当前属主');
 to=required(to,'新属主');
 const currentOwner="SELECT 1 FROM storage_user_resource_index WHERE resource_id=? AND user_id=? AND relation='owner'";
 if (from!==to) {
  await db.batch([
   sql(`DELETE FROM storage_user_resource_index WHERE resource_id=? AND user_id=? AND relation='shared'
      AND EXISTS (${currentOwner})`,resourceId,to,resourceId,from),
   sql(`UPDATE storage_user_resource_index SET user_id=?,recorded_at=?
      WHERE resource_id=? AND user_id=? AND relation='owner'`,to,now,resourceId,from),
  ]);
 }
 const owner=await db.prepare(`SELECT user_id AS id FROM storage_user_resource_index
   WHERE resource_id=? AND relation='owner'`).bind(resourceId).first();
 if (owner?.id!==to) throw Error('资源属主已变化或找不到此资源');
 return {resourceId,owner:to};
}

export async function registeredBucket(db,userId,{resourceId=null,forWrite=false}={}) {
 const membership=(await readOwnershipRegistry(db,userId)).resources;
 const buckets=membership.filter(record=>record.provider==='huggingface'&&record.kind==='bucket'
    &&(resourceId===null||record.id===resourceId)
    &&(record.mode==='current'||!forWrite&&record.mode==='legacy-read'));
 if (buckets.length!==1) throw Error(buckets.length?'请指定此次使用的资源编号':'该用户尚未登记对应的 Hugging Face 桶');
 const [namespace,bucket,...rest]=buckets[0].locator.split('/');
 if (!namespace || !bucket || rest.length) throw Error('桶定位必须是供应商的 namespace/bucket');
 return {namespace,bucket};
}

async function main(args) {
 const [action,...input]=args;
 const db=d1();
 if (action==='init'&&input.length===0) {
  await installOwnershipRegistry(db);
  return {ready:true};
 }
 if (action==='register'&&input.length===1)
  return registerOwnership(db,JSON.parse(await readFile(input[0],'utf8')));
 if (action==='register-user'&&input.length===2)
  return registerOwnership(db,{users:[{id:input[0],name:input[1]}]});
 if (action==='show'&&input.length<=1)
  return readOwnershipRegistry(db,input[0]??null);
 if (action==='transfer'&&input.length===3)
  return changeOwner(db,...input);
 throw Error('用法: init | register FILE | register-user ID NAME | show [USER] | transfer RESOURCE FROM TO');
}

if (process.argv[1]&&pathToFileURL(process.argv[1]).href===import.meta.url) {
 try {
  console.log(JSON.stringify(await main(process.argv.slice(2)),null,2));
 } catch (error) {
  console.error(error.message);
  process.exitCode=1;
 }
}
