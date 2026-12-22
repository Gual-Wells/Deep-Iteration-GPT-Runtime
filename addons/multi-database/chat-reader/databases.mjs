import {credentialName, fileResponse, indexParam, problem, stringParam} from './common.mjs';

const bindings = {
  'd1-digr-control': 'SERIES_DB',
  'd1-algorithm': 'D1_ALGORITHM',
  'd1-language': 'D1_LANGUAGE',
  'd1-language-lab': 'D1_LANGUAGE_LAB',
  'd1-language-practice': 'D1_LANGUAGE_PRACTICE',
  'd1-ledger': 'D1_LEDGER',
  'd1-schedule': 'D1_SCHEDULE',
  'kv-language-chapters': 'KV_LANGUAGE_CHAPTERS',
  'kv-language-practice': 'KV_LANGUAGE_PRACTICE'
};

const visibleTable = name => !/^(?:sqlite_|_cf_|d1_|reader_indexes$)/i.test(name) && !credentialName(name);
const quote = name => '"' + name.replace(/"/g, '""') + '"';

export async function readD1(record, query, env) {
  const db = env[bindings[record.id]];
  if (!db || !Object.hasOwn(bindings, record.id)) throw problem(503, '这座登记库尚未绑定到读取服务');
  const table = stringParam(query, 'table', 256);
  if (!table) {
    const {results} = await db.prepare("SELECT name, type FROM sqlite_schema WHERE type='table' OR type='view' ORDER BY name").all();
    return {title: record.name, rows: results.filter(row => visibleTable(row.name))
      .map(row => ({...row, href: {resource: record.id, table: row.name}}))};
  }
  const info = await db.prepare("SELECT name FROM sqlite_schema WHERE name=? AND type IN ('table','view')").bind(table).first();
  if (!info || !visibleTable(table)) throw problem(404, '找不到可读取的表');
  const {results} = await db.prepare('SELECT name, type, pk FROM pragma_table_info(?)').bind(table).all();
  const columns = results.filter(column => !credentialName(column.name));
  if (!columns.length) throw problem(404, '表中没有可供读取的字段');
  const selected = stringParam(query, 'column', 256);
  if (selected && !columns.some(column => column.name === selected)) throw problem(404, '找不到字段');
  const offset = indexParam(query, 'offset');
  const start = indexParam(query, 'start', 1);
  if (start < 1) throw problem(400, '字段起点无效');
  const take = selected ? 1 : 12;
  const projected = (selected ? columns.filter(column => column.name === selected) : columns).map(({name}) => {
    const field = quote(name);
    return "CASE typeof(" + field + ") WHEN 'blob' THEN hex(substr(" + field + ", " + start + ", 8192)) " +
      "WHEN 'text' THEN substr(" + field + ", " + start + ", 8192) ELSE " + field + " END AS " + field;
  });
  const order = columns.filter(column => column.pk).sort((a, b) => a.pk - b.pk).map(column => quote(column.name));
  const select = 'SELECT ' + projected.join(', ') + ' FROM ' + quote(table) + (order.length ? ' ORDER BY ' + order.join(', ') : '') + ' LIMIT ? OFFSET ?';
  const {results: data} = await db.prepare(select).bind(take + 1, offset).all();
  return {title: record.name + ' / ' + table, detail: {table, columns, offset, start}, rows: data.slice(0, take).map(record=>({record})),
    next: data.length > take && {resource: record.id, table, column: selected, offset: String(offset + take), start: String(start)}};
}

export async function readKV(record, query, env) {
  const kv = env[bindings[record.id]];
  if (!kv || !Object.hasOwn(bindings, record.id)) throw problem(503, '这个登记命名空间尚未绑定到读取服务');
  const key = stringParam(query, 'key', 512);
  if (key) {
    if (credentialName(key)) throw problem(404, '找不到可读取的键');
    const body = await kv.get(key, {type: 'stream'});
    if (!body) throw problem(404, '找不到该键');
    return fileResponse(body, key, {type: 'text/plain', download: query.get('download') === '1'});
  }
  const prefix = stringParam(query, 'prefix', 512);
  const cursor = stringParam(query, 'cursor', 4096);
  const result = await kv.list({limit: 80, ...(prefix && {prefix}), ...(cursor && {cursor})});
  return {title: record.name, rows: result.keys.filter(item => !credentialName(item.name))
    .map(item => ({name: item.name, href: {resource: record.id, key: item.name}})),
    next: !result.list_complete && {resource: record.id, prefix, cursor: result.cursor}};
}
