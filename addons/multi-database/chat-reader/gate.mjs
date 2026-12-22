import {accepts,acceptsSession,newSession,expiresAt} from './auth.mjs';
import {headers,limitedBytes} from './common.mjs';

const html = {...headers,'content-type':'text/html; charset=utf-8'};
const cookie = '__Host-digr=';
const page = (message='',status=200) => new Response(
  '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'+
  '<title>DIGR · 只读访问</title><style>body{font:16px/1.6 system-ui;color:#152e3b;margin:9vh auto;max-width:32rem;padding:1.4rem}'+
  'b{color:#076a66;letter-spacing:.1em}h1{font-size:1.65rem}input,button{display:block;box-sizing:border-box;width:100%;font:inherit;padding:.62rem;border-radius:6px;margin:.3rem 0 1rem;border:1px solid #9aacb6}'+
  'button{background:#095952;color:white;border:0;cursor:pointer}strong{color:#ab3418}small{color:#506571}</style>'+
  '<body><b>DIGR</b><h1>多联数据库只读访问</h1><p>输入同一周期的三份完整凭据，保留开头的字母和短横线。</p><strong>'+message+'</strong>'+
  '<form action="/login" method="post" autocomplete="off">'+['A','B','C'].map((r,i)=>
  '<label>'+r+' · '+['第一邮箱','第二邮箱','本机 Codex'][i]+'<input type="password" name="'+r+'" required autocomplete="off" spellcheck="false" maxlength="64"></label>').join('')+
  '<button>打开项目目录</button></form><small>仅限授权读取。会话最长 30 分钟，每周三北京时间 00:00 失效。请勿保存密码。</small></body></html>',
  {status,headers:html});

export async function gate(request,secret,now) {
  const url = new URL(request.url);
  const path = url.pathname;
  if (url.protocol!=='https:') return new Response(null,{status:403,headers});
  if (path==='/' && request.method==='GET') return page();
  if (path==='/login' || path==='/logout') {
    if (request.method!=='POST' || request.headers.get('origin')!==url.origin ||
        !/^application\/x-www-form-urlencoded(?:;|$)/i.test(request.headers.get('content-type')??''))
      return new Response(null,{status:403,headers});
    let token='',age=0;
    if(path==='/login') {
      const form = new URLSearchParams(new TextDecoder().decode(await limitedBytes(request.body,1024)));
      if (form.size!==3 || !await accepts(['A','B','C'].map(r=>form.get(r)?.trim()),secret,now))
        return page('三份凭据不完整、无效或已过期。',401);
      token = await newSession(secret,now);
      age = Math.min(1800,Math.ceil((expiresAt(now)-now)/1000));
    }
    return new Response(null,{status:303,headers:{...headers,location:token?'/browse':'/',
      'set-cookie':cookie+token+'; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age='+age}});
  }
  if (!['/browse','/read','/mcp'].includes(path)) return new Response(null,{status:404,headers});
  if (request.method!==(path==='/mcp'?'POST':'GET')) return new Response(null,{status:405,headers});
  if (path==='/browse') {
    const session = (request.headers.get('cookie')??'').split(/;\s*/).find(s=>s.startsWith(cookie));
    if (!await acceptsSession(session?.slice(cookie.length),secret,now))
      return page('请重新验证以打开目录。',401);
  } else {
    const bearer = /^Bearer ([\w.-]{137})$/i.exec(request.headers.get('authorization')??'')?.[1];
    if (!bearer || !await accepts(bearer.split('.'),secret,now))
      return new Response('Unauthorized',{status:401,headers:{...headers,'www-authenticate':'Bearer'}});
  }
  return null;
}
