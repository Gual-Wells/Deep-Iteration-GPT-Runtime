export const utf8 = new TextDecoder();
export const headers = {
  'cache-control': 'private, no-store',
  'referrer-policy': 'no-referrer',
  'x-robots-tag': 'noindex, noarchive, nosnippet',
  'x-content-type-options': 'nosniff',
  'content-security-policy': "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
};

export function problem(status, message) {
  return Object.assign(new Error(message), {readerStatus: status});
}

export function stringParam(query, name, max = 2048) {
  const value = query.get(name) ?? '';
  if (value.length > max || /[\u0000-\u001f\u007f]/.test(value)) throw problem(400, '请求参数无效');
  return value;
}

export function indexParam(query, name, fallback = 0) {
  const value = stringParam(query, name, 12);
  if (!value) return fallback;
  if (!/^\d{1,12}$/.test(value)) throw problem(400, '页码或范围无效');
  return Number(value);
}

export function safeFile(path) {
  const parts = path.split('/');
  return parts.length > 0 && parts.every(part => part && part !== '.' && part !== '..' && !/[\\\u0000-\u001f\u007f]/.test(part));
}

export function credentialName(name) {
  return /(?:^|[/_.-])(?:auth|app_tokens|push_subscriptions|notification_subscriptions|storage_connection|token|lease_token|claim_token|ticket_hash|bootstrap_hash|session_id|p256dh|endpoint|credentials?|secrets?|password(?:_hash)?|client[_-]?secret|access[_-]?token|refresh[_-]?token|api[_-]?key|private[_-]?key|secret[_-]?access[_-]?key|auth[_-]?cookie|api[_-]?token)(?:$|[/_.-])/i.test(name)
    || /(?:^|\/)(?:\.env(?:$|\.)|\.dev\.vars|\.ssh|\.aws|\.kaggle)/i.test(name)
    || /\.(?:dpapi|pfx|p12|pem|key)$/i.test(name);
}

export function textName(name) {
  return /(?:\.(?:txt|md|markdown|jsonl?|csv|tsv|xml|html?|ini|cfg|toml|ya?ml|log|py|m?js|ts|css|c|h|cpp|rs|go|sql|r|sh|ps1|tex|bib)|(?:^|\/)(?:LICENSE|README|Makefile|Dockerfile))$/i.test(name);
}

export function fileResponse(body, name, {status = 200, range, type, download = false, extra = {}} = {}) {
  const text = !download && (textName(name) || /^(?:text\/|application\/(?:json|xml)\b)/i.test(type ?? ''));
  const selected = new Headers(headers);
  selected.set('content-type', text ? 'text/plain; charset=utf-8' : 'application/octet-stream');
  if (!text) selected.set('content-disposition', "attachment; filename*=UTF-8''" + encodeURIComponent(name.split('/').pop() || 'file'));
  if (range) selected.set('content-range', range);
  for (const [key, value] of Object.entries(extra)) selected.set(key, String(value));
  return new Response(body, {status, headers: selected});
}

export async function digest(bytes) {
  const hash = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes));
  return Array.from(hash, value => value.toString(16).padStart(2, '0')).join('');
}

export async function limitedBytes(stream, limit) {
  if (!stream) return new Uint8Array();
  const reader = stream.getReader();
  const parts = [];
  let size = 0;
  while (true) {
    const {value, done} = await reader.read();
    if (done) break;
    size += value.byteLength;
    if (size > limit) {
      await reader.cancel();
      throw problem(413, '内容超过在线预览大小');
    }
    parts.push(value);
  }
  const result = new Uint8Array(size);
  let offset = 0;
  for (const part of parts) {
    result.set(part, offset);
    offset += part.length;
  }
  return result;
}


export async function followDownload(response, allowedHosts, requestHeaders) {
  for (let hop = 0; [301, 302, 303, 307, 308].includes(response.status); hop++) {
    if (hop === 3) throw problem(502, '下载地址跳转次数过多');
    const location = response.headers.get('location');
    if (!location) throw problem(502, '存储未提供下载地址');
    const destination = new URL(location);
    if (destination.protocol !== 'https:' || destination.username || destination.password || destination.port ||
        !allowedHosts(destination.hostname)) throw problem(502, '存储返回了无效下载地址');
    await response.body?.cancel();
    response = await fetch(destination.toString(), {headers: requestHeaders, redirect: 'manual', signal: AbortSignal.timeout(45_000)});
  }
  return response;
}
