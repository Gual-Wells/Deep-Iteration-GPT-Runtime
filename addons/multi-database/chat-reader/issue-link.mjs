import {readFile} from 'node:fs/promises';
import {windowsProtect} from '../ops/onedrive-quota.mjs';
import {issue,expiresAt} from './auth.mjs';

const role = process.argv[2];
if (!['A','B','C'].includes(role) || process.argv.length!==3) {
  console.error('Specify exactly one delivery slot: A, B or C. URL credentials are disabled.');
  process.exit(2);
}
const local='D:/CodexStorage/private/digr-chat-reader/';
const seed=(await windowsProtect(await readFile(local+'daily-secret.dpapi'),true)).toString('utf8');
const now=Date.now();
const end=expiresAt(now);
const date=t=>new Date(t+28800000).toISOString().slice(0,10);
console.log(JSON.stringify({week:date(end-604800000),expires:date(end),role,part:await issue(seed,role,now)}));
