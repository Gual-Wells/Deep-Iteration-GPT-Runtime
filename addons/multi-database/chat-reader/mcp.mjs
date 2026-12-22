import {headers, limitedBytes} from './common.mjs';

const modern = '2026-07-28';
const legacy = ['2025-11-25', '2025-06-18', '2025-03-26'];
const supported = [modern, ...legacy];
const serverInfo = {name: 'digr-multi-database', title: 'DIGR 多联数据库', version: '2.0.0'};
const capabilities = {tools: {}};
const instructions = '只读查询 DIGR 登记的真实资源。用短项目名、资源编号或归档文件名 search，再用 fetch 读取返回的 id。目录会提供可继续 fetch 的 id，文本直接返回。';
const infoKey = 'io.modelcontextprotocol/serverInfo';
const versionKey = 'io.modelcontextprotocol/protocolVersion';
const commonOutput = {
  type: 'object',
  properties: {id: {type: 'string'}, title: {type: 'string'}, url: {type: 'string'}},
  required: ['id', 'title', 'url']
};
const readOnly = {readOnlyHint: true, destructiveHint: false, idempotentHint: true, openWorldHint: false};
const tools = [
  {
    name: 'search',
    title: '查资源',
    description: '搜索已登记的项目、数据库和归档文件名。使用短关键词或编号，例如 imv3-reproduction。空串列出项目和主要存储。',
    inputSchema: {type: 'object', properties: {query: {type: 'string', maxLength: 240}}, required: ['query'], additionalProperties: false},
    outputSchema: {type: 'object', properties: {results: {type: 'array', items: commonOutput}}, required: ['results']},
    annotations: readOnly
  },
  {
    name: 'fetch',
    title: '读正文或数据',
    description: '依据 search 或目录中的 id 直接读正文、源码、表和键。目录的 items 各有可继续读取的 id，长文本有 next_id。返回原件路径、摘要等可用信息。',
    inputSchema: {type: 'object', properties: {id: {type: 'string', minLength: 1, maxLength: 4096}}, required: ['id'], additionalProperties: false},
    outputSchema: {...commonOutput, properties: {...commonOutput.properties, text: {type: 'string'}, metadata: {type: 'object'}},
      required: [...commonOutput.required, 'text']},
    annotations: readOnly
  }
];

const maxText = 32_000;
const maxTextOffset = 8_000_000;
const paramsAllowed = new Set(['resource', 'project', 'q', 'kind', 'offset', 'start', 'column', 'table', 'key', 'prefix',
  'cursor', 'item', 'file', 'name', 'version', 'object', 'chunk', 'member', 'text_offset']);
const has = (obj, field) => Object.hasOwn(obj, field);
const plain = obj => obj && typeof obj === 'object' && !Array.isArray(obj);
const json = (payload, status = 200) => new Response(JSON.stringify(payload), {status, headers: {...headers, 'content-type': 'application/json; charset=utf-8'}});
const reply = (id, content, version) => json({jsonrpc: '2.0', id, result: {
  ...content, ...(version === modern && {_meta: {[infoKey]: serverInfo}})
}});
const fail = (id, code, message, status = 200, data) => json({
  jsonrpc: '2.0', id, error: {code, message, ...(data && {data})}
}, status);

function toId(params) {
  if (!plain(params)) return undefined;
  const query = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (paramsAllowed.has(key) && ['string', 'number'].includes(typeof value) && value !== '') query.set(key, value);
  }
  query.sort();
  const id = query.toString();
  return id.length <= 4096 && id || undefined;
}

function parseId(id) {
  if (typeof id !== 'string' || !id.length || id.length > 4096) return null;
  if (/^[a-zA-Z0-9._-]{1,150}$/.test(id)) return new URLSearchParams({resource: id});
  if (!/^[a-zA-Z_]+=[^#\r\n]*$/.test(id)) return null;
  const query = new URLSearchParams(id);
  const keys = [...query.keys()];
  if (!keys.length || keys.length !== new Set(keys).size || keys.some(key => !paramsAllowed.has(key))) return null;
  if (!(query.has('resource') || query.has('project') || query.has('kind') || query.has('q'))) return null;
  return query;
}

function toolResult(value) {
  return {content: [{type: 'text', text: JSON.stringify(value)}], structuredContent: value};
}

function toolError(text) {
  return {isError: true, content: [{type: 'text', text}]};
}

async function search(query, read) {
  const listing = await read(new URLSearchParams({q: query.trim()}));
  if (listing instanceof Response) return toolError('资源查询暂不可用。');
  const results = [];
  for (const row of listing.rows ?? []) {
    const id = toId(row.href);
    if (id) results.push({id, title: String(row.name ?? row.id), url: ''});
  }
  return toolResult({results});
}

async function textPage(stream, skip) {
  if (!stream) return {text: '', more: false};
  const reader = stream.getReader();
  const decoder = new TextDecoder();
  let text = '';
  let consumed = 0;
  try {
    for (;;) {
      const {done, value} = await reader.read();
      const chunk = done ? decoder.decode() : decoder.decode(value, {stream: true});
      const start = Math.max(0, skip - consumed);
      consumed += chunk.length;
      if (start < chunk.length) text += chunk.slice(start, start + Math.max(0, maxText + 2 - text.length));
      if (done || text.length > maxText) break;
    }
  } finally {
    await reader.cancel().catch(() => {});
  }
  const more = text.length > maxText;
  const split = text.charCodeAt(maxText - 1);
  const length = more && split >= 0xd800 && split <= 0xdbff ? maxText - 1 : maxText;
  return {text: text.slice(0, length), more};
}

function resultTitle(query) {
  return query.get('member') || query.get('object') || query.get('name') || query.get('key') ||
    query.get('table') || query.get('resource') || query.get('project') || 'DIGR 多联数据库';
}

async function fetchItem(id, read) {
  const query = parseId(id);
  if (!query) return toolError('读取编号无效，请使用 search 或目录返回的 id。');
  const rawOffset = query.get('text_offset') ?? '0';
  if (!/^\d{1,7}$/.test(rawOffset) || Number(rawOffset) > maxTextOffset) return toolError('正文分页起点超出范围。');
  const offset = Number(rawOffset);
  const view = await read(query);
  if (!(view instanceof Response)) {
    let items = (view.rows ?? []).map(({href, ...row}) => {
      const id = toId(href);
      return {...row, ...(id && {id})};
    });
    let text = JSON.stringify({detail: view.detail ?? null, items});
    let next = toId(view.next);
    if (text.length > maxText && items.every((_, index) => toId(view.rows[index].href))) {
      items = items.map(({id, name}) => ({id, name}));
      text = JSON.stringify({detail: view.detail ?? null, items});
    }
    if (text.length > maxText) {
      let count = items.length;
      while (count > 1 && text.length > maxText) {
        count = Math.ceil(count / 2);
        text = JSON.stringify({detail: view.detail ?? null, items: items.slice(0, count)});
      }
      if (count < items.length && view.detail?.table) {
        const current = Number(query.get('offset') ?? '0');
        next = toId({...Object.fromEntries(query), offset: current + count});
      }
      if (text.length > maxText) {
        text = JSON.stringify({preview: text.slice(0, maxText / 2), truncated: true});
      }
    }
    return toolResult({id, title: view.title, text, url: '', metadata: next ? {next_id: next} : {}});
  }

  const title = resultTitle(query);
  const type = view.headers.get('content-type') ?? '';
  const sha256 = view.headers.get('x-digr-file-sha256') ?? undefined;
  if (!view.ok) {
    await view.body?.cancel();
    return toolError('资源读取失败（HTTP ' + view.status + '）。');
  }
  if (!/^(?:text\/|application\/(?:json|xml)\b)/i.test(type)) {
    await view.body?.cancel();
    return toolResult({id, title, url: '', text: '二进制原件。通过 DIGR 读取页或按归档分块获取原件；此工具返回文本和元数据。',
      metadata: {content_type: type, ...(sha256 && {sha256})}});
  }
  const page = await textPage(view.body, offset);
  if (page.more) query.set('text_offset', String(offset + page.text.length));
  const next = page.more && offset + page.text.length <= maxTextOffset && toId(Object.fromEntries(query));
  return toolResult({id, title, text: page.text, url: '',
    metadata: {content_type: type, ...(sha256 && {sha256}), ...(next && {next_id: next}), truncated: page.more}});
}

export async function serveMcp(request, read) {
  const origin = request.headers.get('origin');
  if (origin && ![new URL(request.url).origin, 'https://chatgpt.com', 'https://chat.openai.com'].includes(origin)) {
    return fail(null, -32600, 'Forbidden origin', 403);
  }
  if (request.method !== 'POST') return new Response(null, {status: 405, headers: {...headers, allow: 'POST'}});
  if (!/^application\/json(?:\s*;|$)/i.test(request.headers.get('content-type') ?? '')) {
    return fail(null, -32600, 'Use application/json', 415);
  }
  const declared = Number(request.headers.get('content-length'));
  if (declared > 32_768) return fail(null, -32600, 'Request too large', 413);
  let message;
  try {
    message = JSON.parse(new TextDecoder('utf-8', {fatal: true}).decode(await limitedBytes(request.body, 32_768)));
  } catch (error) {
    return fail(null, -32700, error.readerStatus === 413 ? 'Request too large' : 'Parse error', error.readerStatus === 413 ? 413 : 400);
  }
  if (!plain(message) || message.jsonrpc !== '2.0' || typeof message.method !== 'string') return fail(null, -32600, 'Invalid request', 400);
  const {id, method, params = {}} = message;
  if (id === undefined && method.startsWith('notifications/')) return new Response(null, {status: 202, headers});
  if (!['number', 'string'].includes(typeof id)) return fail(null, -32600, 'Invalid request id', 400);
  if (!plain(params)) return fail(id, -32602, 'Invalid params');
  const version = request.headers.get('mcp-protocol-version') ?? params._meta?.[versionKey] ?? legacy[0];
  if (method !== 'initialize' && !supported.includes(version)) {
    return fail(id, -32022, 'Unsupported protocol version', 400, {requested: version, supported});
  }
  if (method === 'server/discover') return reply(id, {supportedVersions: supported, capabilities, instructions}, modern);
  if (method === 'initialize') {
    const negotiated = legacy.includes(params.protocolVersion) ? params.protocolVersion : legacy[0];
    return reply(id, {protocolVersion: negotiated, serverInfo, capabilities, instructions}, negotiated);
  }
  if (method === 'ping') return reply(id, {}, version);
  if (method === 'tools/list') return reply(id, {tools}, version);
  if (method !== 'tools/call') return fail(id, -32601, 'Method not found');
  const {name, arguments: args} = params;
  if (!plain(args)) return fail(id, -32602, 'Invalid tool arguments');
  try {
    if (name === 'search' && typeof args.query === 'string' && args.query.length <= 240) return reply(id, await search(args.query, read), version);
    if (name === 'fetch' && typeof args.id === 'string') return reply(id, await fetchItem(args.id, read), version);
    return fail(id, -32602, 'Invalid tool name or arguments');
  } catch (error) {
    return reply(id, toolError(error.readerStatus ? error.message : 'DIGR 读取暂时未完成。'), version);
  }
}
