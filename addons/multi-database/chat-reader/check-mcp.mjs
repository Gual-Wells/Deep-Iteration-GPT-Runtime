import assert from 'node:assert/strict';
import {issue} from './auth.mjs';
import {serveMcp} from './mcp.mjs';
import app from './entry.mjs';

const endpoint = 'https://digr.example/mcp';
const headers = {'content-type': 'application/json', accept: 'application/json, text/event-stream'};
const payload = (method, params, id = 7) => ({jsonrpc: '2.0', id, method, params});
const request = (message, extra = {}, url = endpoint) => new Request(url, {
  method: 'POST', headers: {...headers, ...extra}, body: JSON.stringify(message)
});
const puzzle = '纸'.repeat(31_999) + '📄是同一条文本的后半部分';
const read = async query => {
  if (query.get('q')) return {title: '结果', rows: [{name: '工程实验', href: {resource: 'test'}}]};
  if (!query.has('member')) return {title: '结果', rows: [{name: '训练源码', href: {resource: 'test', member: 'training.py'}}]};
  return new Response(puzzle, {headers: {'content-type': 'text/plain', 'x-digr-file-sha256': 'abcdef'}});
};
const run = async (method, params, extra) => (await serveMcp(request(payload(method, params), extra), read)).json();

const initialize = await run('initialize', {protocolVersion: '2025-03-26'});
assert.equal(initialize.result.protocolVersion, '2025-03-26');
const discover = await run('server/discover', {}, {'mcp-protocol-version': '2026-07-28'});
assert.ok(discover.result.supportedVersions.includes('2026-07-28'));
assert.equal(discover.result._meta['io.modelcontextprotocol/serverInfo'].name, 'digr-multi-database');
const tools = await run('tools/list', {});
assert.deepEqual(tools.result.tools.map(tool => tool.name), ['search', 'fetch']);
assert.ok(tools.result.tools.every(tool => tool.annotations.readOnlyHint));
const listed = await run('tools/call', {name: 'search', arguments: {query: '工程'}});
const id = listed.result.structuredContent.results[0].id;
assert.equal(id, 'resource=test');
const directory = await run('tools/call', {name: 'fetch', arguments: {id}});
const item = JSON.parse(directory.result.structuredContent.text).items[0];
const first = (await run('tools/call', {name: 'fetch', arguments: {id: item.id}})).result.structuredContent;
const tail = (await run('tools/call', {name: 'fetch', arguments: {id: first.metadata.next_id}})).result.structuredContent;
assert.equal(first.text + tail.text, puzzle);
assert.equal(tail.metadata.sha256, 'abcdef');
assert.ok((await run('tools/call', {name: 'fetch', arguments: {id: 'https://example.org/private'}})).result.isError);

const env = {CHAT_KEY_SECRET: 'ab'.repeat(32)};
const now = Date.now();
const key = (await Promise.all(['A','B','C'].map(r=>issue(env.CHAT_KEY_SECRET,r,now)))).join('.');
const auth = {authorization:'Bearer '+key};
assert.equal((await app.fetch(request(payload('tools/list',{}),{},endpoint+'/'+key),env)).status,404);
assert.equal((await app.fetch(request(payload('tools/list',{})),env)).status,401);
assert.equal((await app.fetch(request(payload('tools/list',{}),{...auth,origin:'https://untrusted.example'}),env)).status,403);
const current = await app.fetch(request(payload('tools/list',{}),auth),env);
assert.equal(current.status,200);
assert.ok(!(await current.text()).includes(key));
console.log('MCP, pagination, Origin and three-part authentication passed.');
