const week = 604800000;
const anchor = Date.parse('2026-12-09T00:00:00+08:00');
const start = now => anchor + Math.floor((now - anchor) / week) * week;
export const expiresAt = (now = Date.now()) => start(now) + week;
const utf8 = new TextEncoder();

async function key(secret) {
  if (!/^[0-9a-f]{64}$/.test(secret ?? '')) throw Error('Reader unavailable');
  return crypto.subtle.importKey('raw', Uint8Array.from(secret.match(/../g), pair => parseInt(pair,16)),
    {name:'HMAC', hash:'SHA-256'}, false, ['sign','verify']);
}
const data = (now, role) => utf8.encode('digr-reader:v2:' + start(now) + ':' + role);
async function sign(k, now, role) {
  const bytes = new Uint8Array(await crypto.subtle.sign('HMAC', k, data(now,role)));
  return btoa(String.fromCharCode(...bytes)).replace(/\+/g,'-').replace(/\//g,'_').slice(0,-1);
}
function verify(k, now, role, sig) {
  // Only the canonical, unpadded encoding of a 32-byte signature is valid.
  if (!/^[A-Za-z0-9_-]{42}[AEIMQUYcgkosw048]$/.test(sig)) return false;
  const bytes = Uint8Array.from(atob(sig.replace(/-/g,'+').replace(/_/g,'/')+'='), c=>c.charCodeAt(0));
  return crypto.subtle.verify('HMAC',k,bytes,data(now,role));
}
export async function issue(secret,role,now=Date.now()) {
  if (!['A','B','C'].includes(role)) throw Error('Unknown role');
  return role+'-'+await sign(await key(secret),now,role);
}
export async function accepts(parts,secret,now) {
  const roles = ['A','B','C'];
  if (parts.length!==3 || !roles.every((r,i)=>parts[i]?.length===45 && parts[i].startsWith(r+'-'))) return false;
  const k = await key(secret);
  return (await Promise.all(roles.map((r,i)=>verify(k,now,r,parts[i].slice(2))))).every(Boolean);
}
export async function newSession(secret,now) {
  const until = Math.min(now+1800000,expiresAt(now));
  const id = until+'.'+crypto.randomUUID();
  return id+'.'+await sign(await key(secret),now,'browser:'+id);
}
export async function acceptsSession(value,secret,now) {
  const match = /^(\d{13})\.([a-f0-9-]{36})\.([\w-]{43})$/.exec(value ?? '');
  if (!match || +match[1]<=now || +match[1]>expiresAt(now) || +match[1]>now+1800000) return false;
  return verify(await key(secret),now,'browser:'+match[1]+'.'+match[2],match[3]);
}
