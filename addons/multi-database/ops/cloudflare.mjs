import project from '../project.json' with {type:'json'};

export const account = '5410a3d3a18318f1da25db1dc5629e86';
const databaseId = project.runtime.databaseId;

export async function cloudflareRequest(route, options={}) {
 const token = process.env.CLOUDFLARE_API_TOKEN;
 if(!token)throw Error('缺少已授权的 Cloudflare 凭据');
 if(!route.startsWith('/')||route.startsWith('//'))throw Error('Cloudflare 路径无效');
 const response=await fetch('https://api.cloudflare.com/client/v4'+route,{
  ...options,headers:{...options.headers,authorization:'Bearer '+token},
  redirect:'error',signal:AbortSignal.timeout(45000)
 });
 if(!response.ok)throw Error('Cloudflare HTTP '+response.status);
 return response;
}

export const cloudflare=(route,options)=>cloudflareRequest('/accounts/'+account+route,options);

export function d1(database=databaseId) {
 if(!/^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/.test(database))throw Error('D1 数据库身份无效');
 async function execute(body){
  const response=await cloudflare('/d1/database/'+database+'/query',{
   method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(body)
  });
  const value=await response.json();
  if(!value.success||!Array.isArray(value.result)||value.result.some(row=>!row.success))throw Error('D1 查询未完成');
  return value.result;
 }
 return {
  prepare(sql){
   let params=[];
   async function run(){
    const result=await execute({sql,params});
    if(result.length!==1)throw Error('D1 查询未完成');
    return result[0];
   }
   return {bind(...values){params=values;return this;},run,all:run,async first(){return (await run()).results?.[0]??null;}};
  },
  batch(batch){return execute({batch});},
 };
}
