import {credentialName, fileResponse, followDownload, indexParam, problem, safeFile, stringParam} from './common.mjs';

function requestedRange(request) {
  const range = request.headers.get('range');
  return range && /^bytes=(?:\d{1,13}-\d{0,13}|-\d{1,13})$/.test(range) ? {range} : {};
}

export async function readDrive(record, query, env, request) {
  const item = stringParam(query, 'item', 256);
  if (item && !/^[A-Za-z0-9!._-]+$/.test(item)) throw problem(400, 'OneDrive 文件编号无效');
  const safeItem = item ? '/items/' + encodeURIComponent(item) : '/special/approot';
  if (query.get('file') === '1' && item) {
    const metadata = await env.DIGR_ONEDRIVE.onedrive('/me/drive' + safeItem + '?$select=name,file');
    const info = await metadata.json();
    if (!info.file || credentialName(info.name ?? '')) throw problem(404, '找不到可读取的文件');
    const response = await env.DIGR_ONEDRIVE.onedrive('/me/drive' + safeItem + '/content', {headers: requestedRange(request)});
    return fileResponse(response.body, info.name, {status: response.status, range: response.headers.get('content-range'),
      type: info.file.mimeType, download: query.get('download') === '1'});
  }

  const params = new URLSearchParams({'$select': 'id,name,size,file,folder,lastModifiedDateTime', '$top': '80'});
  const cursor = stringParam(query, 'cursor', 4096);
  if (cursor) params.set('$skiptoken', cursor);
  const response = await env.DIGR_ONEDRIVE.onedrive('/me/drive' + safeItem + '/children?' + params);
  const result = await response.json();
  if (!Array.isArray(result.value)) throw problem(502, 'OneDrive 目录响应无效');
  const rows = result.value.filter(entry => entry?.id && entry.name && (entry.file || entry.folder) && !credentialName(entry.name))
    .map(entry => ({name: entry.name, kind: entry.folder ? '目录' : '文件', bytes: entry.size, updated: entry.lastModifiedDateTime,
      href: {resource: record.id, item: entry.id, ...(entry.file && {file: '1'})}}));
  const nextLink = result['@odata.nextLink'];
  const next = nextLink && new URL(nextLink).searchParams.get('$skiptoken');
  return {title: record.name, rows, next: next && {resource: record.id, item, cursor: next}};
}

function kaggleHeaders(env) {
  if (!env.KAGGLE_API_TOKEN) throw problem(503, 'Kaggle 的 DIGR 连接未配置');
  return {authorization: 'Bearer ' + env.KAGGLE_API_TOKEN};
}

export async function readKaggle(record, query, env, request) {
  const [owner, dataset, ...rest] = (record.locator ?? '').split('/');
  if (rest.length || !/^[a-z0-9-]+$/i.test(owner) || !/^[a-z0-9-]+$/i.test(dataset)) {
    throw problem(502, 'Kaggle 登记位置无效');
  }
  const version = indexParam(query, 'version');
  const file = stringParam(query, 'name');
  if (file) {
    if (!safeFile(file) || credentialName(file)) throw problem(404, '找不到可读取的归档文件');
    const url = new URL('https://www.kaggle.com/api/v1/datasets/download/' + owner + '/' + dataset + '/' + encodeURIComponent(file));
    url.searchParams.set('raw', 'true');
    if (version) url.searchParams.set('datasetVersionNumber', String(version));
    const upstream = await fetch(url, {headers: kaggleHeaders(env), redirect: 'manual', signal: AbortSignal.timeout(45_000)});
    const response = await followDownload(upstream, host => host === 'storage.googleapis.com' ||
      host === 'storage-download.googleapis.com' || host.endsWith('.storage.googleapis.com'), requestedRange(request));
    if (!response.ok) throw problem(response.status === 404 ? 404 : 502, 'Kaggle 文件读取失败');
    return fileResponse(response.body, file, {status: response.status, range: response.headers.get('content-range'),
      type: response.headers.get('content-type'), download: query.get('download') === '1'});
  }
  const pageToken = stringParam(query, 'cursor', 4096);
  const listing = new URL('https://www.kaggle.com/api/v1/datasets/list/' + owner + '/' + dataset);
  listing.searchParams.set('pageSize', '80');
  if (version) listing.searchParams.set('datasetVersionNumber', String(version));
  if (pageToken) listing.searchParams.set('pageToken', pageToken);
  const response = await fetch(listing, {headers: {...kaggleHeaders(env), accept: 'application/json'}, redirect: 'manual',
    signal: AbortSignal.timeout(30_000)});
  if (response.status === 404) return {title: record.name, detail: {status: '供应商暂无此归档'}, rows: []};
  if (!response.ok) throw problem(502, 'Kaggle 目录读取失败');
  const data = await response.json().catch(() => { throw problem(502, 'Kaggle 目录返回了非 JSON 响应'); });
  if (data.errorMessage) throw problem(502, 'Kaggle 目录读取失败');
  const rows = (data.datasetFiles ?? []).filter(item => item?.name && !credentialName(item.name))
    .map(item => ({name: item.name, bytes: item.totalBytes, href: {resource: record.id, name: item.name, version: String(version || '')}}));
  return {title: record.name, detail: {version: version || '最新版本'}, rows,
    next: data.nextPageToken && {resource: record.id, version: String(version || ''), cursor: data.nextPageToken}};
}
