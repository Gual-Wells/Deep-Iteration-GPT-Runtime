import {expiresAt} from './auth.mjs';
import {gate} from './gate.mjs';
import {headers, indexParam, problem, stringParam} from './common.mjs';
import {readD1, readKV} from './databases.mjs';
import {readDrive, readKaggle} from './files.mjs';
import {readBucket, readManifest} from './hf.mjs';
import {serveMcp} from './mcp.mjs';

const routes = {
  d1: readD1, 'kv-namespace': readKV, drive: readDrive, dataset: readKaggle,
  bucket: readBucket, 'file-manifest': readManifest
};

const escaped = value => String(value).replace(/[&<>"']/g, char => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
})[char]);

const compact = record => Object.fromEntries(Object.entries(record).filter(([, value]) => value !== null && value !== undefined && value !== ''));

function present(result, context, status = 200) {
  const {path, query, json} = context;
  const makeLink = fields => path + '?' + new URLSearchParams(compact({...fields, ...(json && {format: 'json'})}));
  const rows = (result.rows ?? []).map(({href, ...data}) => ({...compact(data), ...(href && typeof href==='object' && {url: makeLink(href)})}));
  const output = {title: result.title, expiresAt: new Date(expiresAt(context.now)).toISOString(), detail: result.detail ?? null, items: rows, next: result.next ? makeLink(result.next) : null};
  if (json) return new Response(JSON.stringify(output, null, 2), {status, headers: {...headers, 'content-type': 'application/json; charset=utf-8'}});
  const htmlRows = rows.map(row => {
    const {url, name, ...meta} = row;
    const body = Object.keys(meta).length ? '<pre>' + escaped(JSON.stringify(meta, null, 2)) + '</pre>' : '';
    return '<li>' + (typeof url==='string' && url.startsWith(path+'?') ? '<a href="' + escaped(url) + '">' + escaped(name) + '</a>' : escaped(name ?? '') + (url === undefined ? '' : '<pre>'+escaped(url)+'</pre>')) + body + '</li>';
  }).join('');
  const detail = output.detail ? '<pre>' + escaped(JSON.stringify(output.detail, null, 2)) + '</pre>' : '';
  const filter = '<form method="get" action="' + escaped(path) + '"><label for="q">查项目或归档文件</label> <input id="q" name="q" value="' + escaped(query.get('q') ?? '') + '"> <button>查询</button></form>';
  const html = '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">' +
    '<title>' + escaped(result.title) + '</title><style>body{font:16px/1.5 system-ui,sans-serif;margin:2rem auto;max-width:68rem;padding:0 1.25rem;color:#16253a}a{color:#154f99}pre{white-space:pre-wrap;overflow-wrap:anywhere;margin:.35rem 0;font:13px/1.45 ui-monospace,monospace}li{margin:.6rem 0}input,button{font:inherit}label{margin-right:.5rem}</style>' +
    '<body><nav><a href="' + escaped(path) + '">全部资源</a> · <a href="' + escaped(makeLink({kind: 'file-manifest'})) + '">文件归档</a><form method="post" action="/logout" style="float:right"><button>退出</button></form></nav>' +
    '<h1>' + escaped(result.title) + '</h1>' + filter + detail + '<ul>' + htmlRows + '</ul>' +
    (output.next ? '<a rel="next" href="' + escaped(output.next) + '">下一页</a>' : '') + '</body></html>';
  return new Response(html, {status, headers: {...headers, 'content-type': 'text/html; charset=utf-8'}});
}

async function directory(db, query, rootResource) {
  const q = stringParam(query, 'q', 240);
  const kind = stringParam(query, 'kind', 60);
  const project = stringParam(query, 'project', 100);
  const offset = indexParam(query, 'offset');
  const limit = 48;
  const main = !rootResource && !q && !kind && !project && offset === 0;
  const provider = rootResource?.provider ?? '';
  const statement = db.prepare(
    'SELECT r.resource_id AS id, r.display_name AS name, r.kind, r.provider, r.registered_at AS registeredAt ' +
    'FROM storage_resources r WHERE (? = \'\' OR instr(lower(r.display_name || \' \' || r.resource_id), lower(?)) > 0) ' +
    'AND (? = \'\' OR r.kind=?) AND (? = \'\' OR r.provider=?) AND (? = 0 OR r.kind != \'file-manifest\') ' +
    'AND (? = \'\' OR EXISTS(SELECT 1 FROM storage_user_resource_index i WHERE i.resource_id=r.resource_id AND i.user_id=?)) ' +
    'ORDER BY CASE WHEN r.kind=\'file-manifest\' THEN 1 ELSE 0 END, r.registered_at DESC, r.resource_id LIMIT ? OFFSET ?'
  );
  const listing = await statement.bind(q, q, kind, kind, provider, provider, main ? 1 : 0, project, project, limit + 1, offset).all();
  const available = listing.results.map(row => ({...row, href: {resource: row.id}}));
  const next = available.length > limit && {resource: rootResource?.id, project, kind, q, offset: String(offset + limit)};
  const rows = available.slice(0, limit);
  if (main || (q && !rootResource && !project && !kind && !offset)) {
    const projects = await db.prepare('SELECT user_id AS id, display_name AS name FROM storage_users ORDER BY display_name').all();
    rows.unshift(...projects.results.filter(p=>!q || (p.name+' '+p.id).toLowerCase().includes(q.toLowerCase())).map(project => ({...project, kind: '登记项目', href: {project: project.id}})));
  }
  return {title: rootResource?.name ?? (project || 'DIGR 多联数据库'), rows, next};
}

async function readView(query, env, request) {
  const resource = stringParam(query, 'resource', 256);
  if (!resource) return directory(env.SERIES_DB, query);
  const entry = await env.SERIES_DB.prepare(
    'SELECT resource_id AS id, display_name AS name, kind, provider, locator FROM storage_resources WHERE resource_id=?'
  ).bind(resource).first();
  if (!entry) throw problem(404, '这个资源未登记');
  if (entry.kind==='experiment-raw-index') {
    const row=await env.SERIES_DB.prepare('SELECT body,sha256 FROM reader_indexes WHERE resource_id=?').bind(entry.id).first();
    if (!row) throw problem(503,'本机索引尚未同步');
    return new Response(row.body,{headers:{...headers,'content-type':'text/plain; charset=utf-8','x-digr-file-sha256':row.sha256}});
  }
  if (['public-model-revision','public-dataset-revision'].includes(entry.kind))
    return {title:entry.name,detail:{revision:entry.locator},rows:[]};
  if (entry.kind==='collection') {
    const owner=await env.SERIES_DB.prepare("SELECT user_id FROM storage_user_resource_index WHERE resource_id=? AND relation='owner'").bind(entry.id).first();
    return {title:entry.name,rows:owner?[{name:'所属项目',href:{project:owner.user_id}}]:[]};
  }
  if (!Object.hasOwn(routes, entry.kind)) return directory(env.SERIES_DB, query, entry);
  return routes[entry.kind](entry, query, env, request);
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === '/health' && request.method === 'GET') {
      return new Response('DIGR reader online', {headers: {'content-type': 'text/plain; charset=utf-8', 'cache-control': 'no-cache'}});
    }
    const context = {path:url.pathname, query:url.searchParams, now:Date.now(),
      json:url.pathname==='/read' || url.searchParams.get('format')==='json'};
    let verified = false;
    try {
      const denial = await gate(request,env.CHAT_KEY_SECRET,context.now);
      if (denial) return denial;
      verified = true;
      if (url.pathname==='/mcp') {
        const readRequest = new Request(url.origin + '/read');
        return await serveMcp(request, query => readView(query, env, readRequest));
      }
      const result = await readView(url.searchParams, env, new Request(url.origin+'/read', {headers:request.headers.has('range')?{range:request.headers.get('range')}:{}}));
      return result instanceof Response ? result : present(result, context);
    } catch (error) {
      const known = Number.isInteger(error.readerStatus);
      const detail = verified && url.searchParams.get('diagnostic') === '1' ? {
        type: error.name,
        code: /^[a-zA-Z0-9_]{2,50}$/.test(error.cause?.code ?? error.code ?? '') ? error.cause?.code ?? error.code : undefined,
        hint: String(error.message).match(/(?:DNS|redirect|timeout|timed out|network connection lost|fetch failed|unexpected token|connection reset|proxy|certificate|HTTP \d{3}|no such|abort|rate limit)/ig)
      } : undefined;
      return present({title: known ? error.message : '存储暂时未能返回结果', detail}, context, known ? error.readerStatus : 502);
    }
  }
};
