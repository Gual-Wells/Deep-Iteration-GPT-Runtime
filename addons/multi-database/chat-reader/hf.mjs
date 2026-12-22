import {AwsClient} from '../worker/shared/vendor/aws4fetch/aws4fetch.mjs';
import {hfObjectStore} from '../worker/shared/hf-object-store.mjs';
import {credentialName, digest, fileResponse, followDownload, indexParam, limitedBytes, problem, safeFile, stringParam, textName, utf8} from './common.mjs';

const component = /^[A-Za-z0-9][A-Za-z0-9._-]{0,95}$/;
const hash = /^[a-f0-9]{64}$/;
const previewLimit = 4 * 1024 * 1024;
const unpackLimit = 12 * 1024 * 1024;
const xmlEntities = {amp: '&', lt: '<', gt: '>', quot: '"', apos: "'"};

function bucketReference(locator) {
  const [namespace, bucket, ...rest] = (locator ?? '').split('/');
  if (rest.length || !component.test(namespace) || !component.test(bucket) || locator.includes('..')) {
    throw problem(502, '登记中的文件桶定位无效');
  }
  return {namespace, bucket};
}

function xmlValue(fragment, tag) {
  const value = fragment.match(new RegExp('<' + tag + '>([\\s\\S]*?)</' + tag + '>'))?.[1] ?? '';
  return value.replace(/&(amp|lt|gt|quot|apos|#\d{1,7}|#x[0-9a-f]{1,6});/gi, (_, code) => {
    if (code[0] !== '#') return xmlEntities[code.toLowerCase()];
    const number = /^#x/i.test(code) ? parseInt(code.slice(2), 16) : Number(code.slice(1));
    return number <= 0x10ffff ? String.fromCodePoint(number) : '';
  });
}

function signer(env) {
  return new AwsClient({accessKeyId: env.HF_S3_ACCESS_KEY_ID, secretAccessKey: env.HF_S3_SECRET_ACCESS_KEY, service: 's3', region: 'us-east-1', retries: 0});
}

function storage(env, reference) {
  return hfObjectStore({...reference, accessKeyId: env.HF_S3_ACCESS_KEY_ID, secretAccessKey: env.HF_S3_SECRET_ACCESS_KEY});
}

export async function readBucket(record, query, env, request) {
  const {namespace, bucket} = bucketReference(record.locator);
  const base = 'https://s3.hf.co/' + encodeURIComponent(namespace) + '/' + encodeURIComponent(bucket);
  const object = stringParam(query, 'object');
  if (object) {
    if (!safeFile(object) || credentialName(object)) throw problem(404, '文件不存在或属于凭据存储');
    const target = base + '/' + object.split('/').map(encodeURIComponent).join('/');
    const range = request.headers.get('range');
    const headers = range && /^bytes=(?:\d{1,13}-\d{0,13}|-\d{1,13})$/.test(range) ? {range} : {};
    const signed = await signer(env).sign(target, {method: 'GET', headers, redirect: 'manual', signal: AbortSignal.timeout(30_000)});
    const response = await followDownload(await fetch(signed),
      host => host.endsWith('.cdn.hf.co') || host === 'cas-bridge.xethub.hf.co', headers);
    if (!response.ok) throw problem(response.status === 404 ? 404 : 502, '文件桶读取失败');
    return fileResponse(response.body, object, {status: response.status, range: response.headers.get('content-range'),
      type: response.headers.get('content-type'), download: query.get('download') === '1'});
  }

  const prefix = stringParam(query, 'prefix');
  if (prefix && (!safeFile(prefix.replace(/\/$/, '')) || credentialName(prefix))) throw problem(400, '文件桶目录无效');
  const target = new URL(base);
  target.searchParams.set('list-type', '2');
  target.searchParams.set('delimiter', '/');
  target.searchParams.set('max-keys', '80');
  if (prefix) target.searchParams.set('prefix', prefix);
  const cursor = stringParam(query, 'cursor', 4096);
  if (cursor) target.searchParams.set('continuation-token', cursor);
  const response = await fetch(await signer(env).sign(target.toString(), {method: 'GET', signal: AbortSignal.timeout(30_000), redirect: 'manual'}));
  if (!response.ok) throw problem(502, '文件桶目录读取失败');
  const xml = utf8.decode(await limitedBytes(response.body, 512 * 1024));
  if (!/<ListBucketResult(?:\s|>)/.test(xml)) throw problem(502, '文件桶返回了无效目录');
  const rows = [];
  for (const match of xml.matchAll(/<CommonPrefixes>([\s\S]*?)<\/CommonPrefixes>/g)) {
    const path = xmlValue(match[1], 'Prefix');
    if (path && !credentialName(path)) rows.push({name: path, kind: '目录', href: {resource: record.id, prefix: path}});
  }
  for (const match of xml.matchAll(/<Contents>([\s\S]*?)<\/Contents>/g)) {
    const path = xmlValue(match[1], 'Key');
    if (safeFile(path) && !credentialName(path)) rows.push({name: path, bytes: Number(xmlValue(match[1], 'Size')), href: {resource: record.id, object: path}});
  }
  const next = xmlValue(xml, 'NextContinuationToken');
  return {title: record.name, rows, next: next && {resource: record.id, prefix, cursor: next}};
}

function archiveReference(locator) {
  const match = /^([A-Za-z0-9._-]+)\/([A-Za-z0-9._-]+)\/objects\/([a-f0-9]{2})\/([a-f0-9]{64})\.bin$/.exec(locator ?? '');
  if (!match || !match[4].startsWith(match[3])) throw problem(502, '归档登记位置无效');
  return {bucket: bucketReference(match[1] + '/' + match[2]), digest: match[4]};
}

function validateManifest(manifest) {
  if (manifest.format !== 'logistics-experiment-file-v1' || !hash.test(manifest.sha256 ?? '') ||
      !safeFile(typeof manifest.path === 'string' ? manifest.path : '') ||
      !Number.isSafeInteger(manifest.bytes) || manifest.bytes < 0 || !Array.isArray(manifest.chunks)) {
    throw problem(502, '文件归档清单无效');
  }
  let offset = 0;
  for (const part of manifest.chunks) {
    if (!hash.test(part.digest ?? '') || part.offset !== offset || !Number.isSafeInteger(part.bytes) || part.bytes < 0) {
      throw problem(502, '文件分块清单无效');
    }
    offset += part.bytes;
  }
  if (offset !== manifest.bytes) throw problem(502, '文件清单大小不一致');
}

async function readChunk(store, manifest, index) {
  const part = manifest.chunks[index];
  if (!part) throw problem(404, '没有这个分块');
  const object = await store.getContent(part.digest);
  if (!object || object.bytes !== part.bytes) throw problem(502, '归档分块校验失败');
  return object.arrayBuffer();
}

async function assemble(store, manifest) {
  if (manifest.bytes > previewLimit || manifest.chunks.length > 8) throw problem(413, '请按分块读取这个归档');
  const bytes = new Uint8Array(manifest.bytes);
  for (const [i, part] of manifest.chunks.entries()) {
    bytes.set(new Uint8Array(await readChunk(store, manifest, i)), part.offset);
  }
  if (await digest(bytes) !== manifest.sha256) throw problem(502, '原件摘要校验失败');
  return bytes;
}

function paxPath(block) {
  let path;
  let offset = 0;
  while (offset < block.length) {
    const separator = block.indexOf(32, offset);
    const length = Number(utf8.decode(block.subarray(offset, separator)));
    if (separator <= offset || !Number.isSafeInteger(length) || length <= separator - offset || offset + length > block.length) {
      throw problem(502, '归档文件名记录无效');
    }
    const field = utf8.decode(block.subarray(separator + 1, offset + length - 1));
    if (field.startsWith('path=')) path = field.slice(5);
    offset += length;
  }
  return path;
}

function* tarFiles(bytes) {
  let nextPath;
  for (let offset = 0; offset + 512 <= bytes.length;) {
    const header = bytes.subarray(offset, offset + 512);
    if (header[0] === 0 && header.every(value => value === 0)) break;
    const read = (start, end) => utf8.decode(header.subarray(start, end)).split('\0', 1)[0];
    const field = read(124, 136).trim();
    const size = /^[0-7]+$/.test(field) ? parseInt(field, 8) : NaN;
    if (!Number.isSafeInteger(size) || offset + 512 + size > bytes.length) throw problem(502, '归档成员长度无效');
    const type = read(156, 157);
    const contents = bytes.subarray(offset + 512, offset + 512 + size);
    const prefix = read(345, 500);
    if (type === 'x') nextPath = paxPath(contents);
    else if (type === 'L') nextPath = utf8.decode(contents).split('\0', 1)[0];
    else if (type !== 'g') {
      const name = (nextPath ?? (prefix ? prefix + '/' : '') + read(0, 100)).replace(/^(?:\.\/)+/, '');
      nextPath = undefined;
      if ((type === '0' || type === '') && safeFile(name) && !credentialName(name)) yield {name, contents};
    }
    offset += 512 + Math.ceil(size / 512) * 512;
  }
}

export async function readManifest(record, query, env) {
  const reference = archiveReference(record.locator);
  const store = storage(env, reference.bucket);
  const object = await store.getContent(reference.digest);
  if (!object) throw problem(404, '找不到归档清单');
  const manifest = await object.json();
  validateManifest(manifest);
  if (credentialName(manifest.path)) throw problem(404, '原件属于凭据存储');
  if (query.has('chunk')) {
    const index = indexParam(query, 'chunk');
    return fileResponse(await readChunk(store, manifest, index), manifest.path + '.part-' + index, {download: true});
  }
  const original = query.get('original') === '1';
  const member = stringParam(query, 'member');
  if (member && (!safeFile(member) || credentialName(member))) throw problem(404, '找不到归档文件');

  if (manifest.bytes <= previewLimit && manifest.chunks.length <= 8) {
    const tar = /\.(?:tar|tar\.gz|tgz)$/i.test(manifest.path);
    if (original || (!tar && textName(manifest.path))) {
      return fileResponse(await assemble(store, manifest), manifest.path, {download: original,
        extra: {'x-digr-file-sha256': manifest.sha256}});
    }
    if (tar) {
      let bytes = await assemble(store, manifest);
      if (/\.(?:gz|tgz)$/i.test(manifest.path)) {
        bytes = await limitedBytes(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip')), unpackLimit);
      }
      const files = [...tarFiles(bytes)];
      if (member) {
        const suffix = files.filter(entry => entry.name.endsWith('/' + member));
        const file = files.find(entry => entry.name === member) ?? (suffix.length === 1 ? suffix[0] : undefined);
        if (!file) throw problem(404, '找不到归档文件');
        return fileResponse(file.contents, file.name, {extra: {'x-digr-file-sha256': await digest(file.contents)}});
      }
      const rows = files.map(({name, contents}) => ({name, bytes: contents.length, href: {resource: record.id, member: name}}));
      rows.unshift({name: '下载原归档', sha256: manifest.sha256, href: {resource: record.id, original: '1'}});
      return {title: manifest.path, detail: {sha256: manifest.sha256, bytes: manifest.bytes}, rows};
    }
  }
  if (original || member) throw problem(413, '请从清单分块读取这个归档');
  const offset = indexParam(query, 'offset');
  const rows = manifest.chunks.slice(offset, offset + 80).map((part, index) => ({
    name: '分块 ' + (offset + index), bytes: part.bytes, sha256: part.digest, href: {resource: record.id, chunk: String(offset + index)}
  }));
  return {title: manifest.path, detail: {sha256: manifest.sha256, bytes: manifest.bytes, chunks: manifest.chunks.length},
    rows, next: offset + 80 < manifest.chunks.length && {resource: record.id, offset: String(offset + 80)}};
}
