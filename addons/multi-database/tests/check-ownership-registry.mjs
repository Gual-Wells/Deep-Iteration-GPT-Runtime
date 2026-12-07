import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {changeOwner,installOwnershipRegistry,readOwnershipRegistry,registerOwnership,registeredBucket} from '../ops/ownership-registry.mjs';

function fixture(t) {
 const sqlite=new DatabaseSync(':memory:');
 sqlite.exec('PRAGMA foreign_keys=ON');
 t.after(()=>sqlite.close());
 return {
  async batch(items){
   sqlite.exec('BEGIN');
   try {
    const rows=items.map(({sql,params})=>{
     if (sql.startsWith('CREATE TABLE') && params.length===0) {
      sqlite.exec(sql);
      return {results:[]};
     }
     return {results:sqlite.prepare(sql).all(...params)};
    });
    sqlite.exec('COMMIT');
    return rows;
   }catch(error){
    sqlite.exec('ROLLBACK');
    throw error;
   }
  },
  prepare(sql){
   return {bind(...args){return {async first(){return sqlite.prepare(sql).get(...args)??null;}};}};
  }
 };
}

const work={id:'new-work',name:'新工作'};
const another={id:'work-测试',name:'另一项工作'};
const item={id:'work-assets',name:'资产',owner:work.id,kind:'bucket',provider:'huggingface',locator:'fixture/private',source:'fixture-provider'};

test('new users may register independently of the initial projects and add owned resources later',async t=>{
 const db=fixture(t);
 await installOwnershipRegistry(db);
 await installOwnershipRegistry(db);
 const users=[work,another,...Array.from({length:12},(_,i)=>({id:'other-'+i,name:'工作'+i}))];
 await registerOwnership(db,{users});
 assert.equal((await readOwnershipRegistry(db)).users.length,14);
 assert.deepEqual((await readOwnershipRegistry(db,work.id)).resources,[]);
 const planned={...item,provider:null,locator:null,kind:'collection',source:'declared'};
 await registerOwnership(db,{resources:[planned]});
 const staged=(await readOwnershipRegistry(db,work.id)).resources[0];
 assert.equal(staged.provider,null);
 assert.equal(staged.locator,null);
 await registerOwnership(db,{resources:[item]});
 await registerOwnership(db,{resources:[planned]});
 assert.deepEqual(await registeredBucket(db,work.id),{namespace:'fixture',bucket:'private'});
 assert.equal((await readOwnershipRegistry(db,work.id)).resources[0].source,'fixture-provider');
});

test('the registry preserves resource identity, rejects concurrent claims and supports explicit transfer',async t=>{
 const db=fixture(t);
 await installOwnershipRegistry(db);
 await registerOwnership(db,{users:[work,another],resources:[{...item,sharedWith:[{user:another.id,mode:'legacy-read'}]}]});
 await assert.rejects(registerOwnership(db,{resources:[{...item,locator:'fixture/unrelated'}]}),/different provider location/);
 await assert.rejects(registerOwnership(db,{resources:[{...item,owner:another.id}]}),/UNIQUE/);
 await assert.rejects(registerOwnership(db,{resources:[{...item,id:'duplicate'}]}),/UNIQUE/);
 await assert.rejects(registerOwnership(db,{resources:[{...item,id:'unknown-owner',locator:'fixture/other',owner:'unregistered'}]}),/FOREIGN KEY/);
 await assert.rejects(registeredBucket(db,another.id,{forWrite:true}),/尚未登记/);
 assert.deepEqual(await registeredBucket(db,another.id),{namespace:'fixture',bucket:'private'});
 assert.deepEqual(await changeOwner(db,item.id,work.id,another.id),{resourceId:item.id,owner:another.id});
 assert.deepEqual(await changeOwner(db,item.id,work.id,another.id),{resourceId:item.id,owner:another.id});
 await assert.rejects(changeOwner(db,item.id,work.id,'unregistered'),/属主已变化/);
 assert.deepEqual(await registeredBucket(db,another.id,{forWrite:true}),{namespace:'fixture',bucket:'private'});
 assert.deepEqual((await readOwnershipRegistry(db,work.id)).resources,[]);
});

test('several registrable buckets can be addressed by resource ID',async t=>{
 const db=fixture(t);
 await installOwnershipRegistry(db);
 await registerOwnership(db,{users:[work],resources:[item,{...item,id:'second-assets',locator:'fixture/second'}]});
 await assert.rejects(registeredBucket(db,work.id),/请指定/);
 assert.deepEqual(await registeredBucket(db,work.id,{resourceId:'second-assets'}),{namespace:'fixture',bucket:'second'});
});
