"""Task-scoped temporary compute. One durable create intent, one lease per slot."""
from __future__ import annotations

from contextlib import contextmanager
from decimal import Decimal
import json
import math
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time
import uuid

from .client import API, ProviderError, directory, identifier, literal, money, quote

FINAL = ('RELEASED', 'DECLINED', 'NOT_SENT')
MARKER = '.digr-vultr'
CLI = Path(__file__).absolute().parents[2] / 'tools/codex.py'


@contextmanager
def database():
    path = literal(directory() / 'vultr-leases.sqlite3')
    for suffix in ('-journal', '-wal', '-shm'):
        literal(Path(str(path) + suffix))
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    try:
        db.execute("""CREATE TABLE IF NOT EXISTS leases (
            ticket TEXT PRIMARY KEY, task TEXT, slot TEXT, root TEXT, pin TEXT, input_sha TEXT,
            plan TEXT, region TEXT, image INTEGER, rate TEXT, minutes INTEGER, budget TEXT,
            reserved TEXT, phase TEXT, created REAL, deadline REAL, heartbeat REAL,
            stop INTEGER DEFAULT 0, uid TEXT, issue TEXT)""")
        db.execute('BEGIN IMMEDIATE')
        yield db
        db.commit()
    finally:
        db.close()


def read(ticket):
    with database() as db:
        row = db.execute('SELECT * FROM leases WHERE ticket=?', (ticket,)).fetchone()
    if not row:
        raise ValueError('Unknown Vultr lease')
    return dict(row)


def update(ticket, **changes):
    fields = ','.join(k + '=?' for k in changes)
    with database() as db:
        db.execute('UPDATE leases SET ' + fields + ' WHERE ticket=?', (*changes.values(), ticket))
    return read(ticket)


def history(task):
    with database() as db:
        return [dict(r) for r in db.execute('SELECT * FROM leases WHERE task=? ORDER BY created', (task,))]


def report(row):
    return {k: row[k] for k in ('ticket','slot','plan','region','image','rate','minutes','budget',
                               'reserved','phase','deadline','heartbeat','stop','issue')}


def task_info(root, *, active=True):
    from runtime.codex_session import _session
    from runtime.codex_lifecycle import require_active
    from runtime.codex_modes import addon_generation
    root = literal(Path(root).absolute())
    for name in ('session.json', 'REQUEST.txt', 'lifecycle.json'):
        literal(root / name)
    root, meta = _session(root)
    if meta.get('initial_invocation', {}).get('classification') != 'EXECUTING':
        raise ValueError('Create temporary resources only for an executing commission')
    if not addon_generation(meta['P_run']):
        raise ValueError('Use the original executor and resources for this historical task')
    current = require_active(root, projected=False) if active else {}
    return dict(task=meta['task_uuid'], root=str(root), pin=meta['P_run'],
                input_sha=current['task_input_ref']['source_sha256'] if active else None)


def active_slot(root, slot):
    info = task_info(root)
    row = last(info['task'], slot)
    if row['phase'] != 'RUNNING' or row['stop'] or row['deadline'] <= time.time():
        raise ValueError('No usable active lease in this slot')
    if row['root'] != info['root'] or row['pin'] != info['pin']:
        raise ValueError('Task binding changed')
    return row


def last(task, slot):
    for row in reversed(history(task)):
        if row['slot'] == slot:
            return row
    raise ValueError('No lease for this task slot')


def _label(row):
    return 'digr-' + row['ticket']


def owned(row, instance):
    if not (instance['label'] == _label(row) and instance['plan'] == row['plan']
            and instance['region'] == row['region'] and
            (not row['uid'] or row['uid'] == instance['id'])):
        raise ValueError('Instance identity mismatch. No action taken.')
    return identifier(instance['id'])


def reserve(info, slot, offer, image, cap, headroom):
    cost = money(offer['compute_estimate_usd'], positive=True)
    cap = money(cap, positive=True)
    if image <= 0:
        raise ValueError('Use an available OS image')
    ticket = uuid.uuid4().hex
    now = time.time()
    with database() as db:
        active = [r for r in db.execute('SELECT * FROM leases') if r['phase'] not in FINAL]
        if any(r['task'] == info['task'] and r['slot'] == slot for r in active):
            raise ValueError('Existing lease in this slot. Use status or release.')
        prior = sum(money(r[0]) for r in db.execute('SELECT reserved FROM leases WHERE task=?', (info['task'],)))
        if prior + cost > cap:
            raise ValueError('Estimated cumulative compute exceeds this task budget')
        if sum(money(r['reserved']) for r in active) + cost > headroom:
            raise ValueError('Insufficient prepaid funds after pending charges and active reservations')
        db.execute("""INSERT INTO leases(ticket,task,slot,root,pin,input_sha,plan,region,image,rate,
                    minutes,budget,reserved,phase,created,deadline,heartbeat)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                   (ticket, info['task'], identifier(slot), info['root'], info['pin'], info['input_sha'],
                    offer['plan'], offer['region'], image, offer['hourly_usd'], offer['minutes'],
                    str(cap), str(cost), 'RESERVED', now, now + 60 * offer['minutes'], now))
    return ticket


def claim(ticket):
    # A restarted watcher reconciles only. No repeated POST after a crash.
    with database() as db:
        result = db.execute("UPDATE leases SET phase='PREPARING' WHERE ticket=? AND phase='RESERVED'", (ticket,))
        return result.rowcount == 1


def create(api, ticket):
    if not claim(ticket):
        return
    row = read(ticket)
    try:
        key = api.ssh_key()
        live = quote(api, region=row['region'], minutes=row['minutes'], plan=row['plan'], account=True)
        if money(live['hourly_usd']) != money(row['rate']):
            raise ValueError('Price changed')
        funds = api.headroom()
        info = task_info(row['root'])
        if any(info[k] != row[k] for k in info):
            raise ValueError('Task changed during preparation')
        payload = dict(label=_label(row), hostname='digr-compute', plan=row['plan'], region=row['region'],
                       os_id=row['image'], sshkey_id=[key], backups='disabled', enable_ipv6=False,
                       ddos_protection=False, activation_email=False)
        with database() as db:
            total = sum(money(r['reserved']) for r in db.execute('SELECT reserved,phase FROM leases')
                        if r['phase'] not in FINAL)
            if total > funds:
                raise ValueError('Prepaid balance changed')
            if not db.execute("""UPDATE leases SET phase='POSTING', heartbeat=?
                               WHERE ticket=? AND phase='PREPARING' AND stop=0 AND deadline>?""",
                              (time.time(), ticket, time.time())).rowcount:
                raise ValueError('Lease ended before dispatch')
    except Exception as exc:
        update(ticket, phase='NOT_SENT', reserved='0', issue=str(exc) if type(exc) in (ValueError,ProviderError) else type(exc).__name__)
        return
    try:
        result = api.call('instances', method='POST', payload=payload)['instance']
        uid = identifier(result['id'])
        update(ticket, phase='RUNNING', uid=uid, heartbeat=time.time())
    except Exception as exc:
        # A dropped reply does not tell us whether the provider created a machine.
        if isinstance(exc, ProviderError) and exc.code in (400,401,402,403,404,422,429):
            update(ticket, phase='DECLINED', reserved='0', issue=str(exc))
        else:
            update(ticket, phase='UNKNOWN', stop=1, issue=type(exc).__name__)


def reconcile(api, ticket):
    row = read(ticket)
    if row['phase'] in FINAL:
        return row
    if row['phase'] in ('PREPARING', 'RESERVED'):
        with database() as db:
            db.execute("""UPDATE leases SET phase='NOT_SENT', reserved='0', stop=1
                        WHERE ticket=? AND phase IN ('PREPARING','RESERVED')""", (ticket,))
        return read(ticket)
    if not row['uid']:
        matches = [i for i in api.rows('instances','instances') if i.get('label') == _label(row)]
        if len(matches) != 1:
            return update(ticket, phase='UNKNOWN', stop=1, issue='No unique confirmation of the create outcome')
        row = update(ticket, uid=owned(row, matches[0]), phase='RELEASING', stop=1)
    server = api.instance(row['uid'])
    if server is None:
        # A newly accepted create may not yet be visible. Confirm absence after a delete or prior sighting.
        if row['phase'] != 'RELEASING' or any(
                i['id'] == row['uid'] or i.get('label') == _label(row)
                for i in api.rows('instances','instances')):
            return update(ticket, stop=1, issue='Awaiting provider confirmation')
        hours = max(1, math.ceil((time.time() - row['created']) / 3600))
        return update(ticket, phase='RELEASED', stop=1, reserved=str(money(row['rate']) * hours),
                      heartbeat=time.time(), issue=None)
    uid = owned(row, server)
    update(ticket, phase='RELEASING', stop=1)
    if server.get('status') != 'deleting':
        api.call('instances/' + uid, method='DELETE')
    return read(ticket)


def watch(ticket, api=None, *, cleanup_only=False):
    api = api or API()
    if not cleanup_only:
        create(api, ticket)
    delay = 3
    while True:
        row = read(ticket)
        if row['phase'] in FINAL:
            return report(row)
        update(ticket, heartbeat=time.time())
        try:
            life = json.loads(literal(Path(row['root']) / 'lifecycle.json').read_bytes())
            ended = life['status'] != 'ACTIVE' or life['P_run'] != row['pin']
        except (OSError, KeyError, ValueError):
            ended = True
        if cleanup_only or ended or row['stop'] or time.time() >= row['deadline']:
            try:
                after = reconcile(api, ticket)
                if after['phase'] in FINAL:
                    return report(after)
                delay = min(delay * 2, 180) if after['phase'] == 'UNKNOWN' else 4
            except (ProviderError, OSError, ValueError, KeyError) as exc:
                update(ticket, stop=1, issue=str(exc) if isinstance(exc, ProviderError) else type(exc).__name__)
                delay = min(180, delay * 2)
            time.sleep(delay)
        else:
            time.sleep(min(6, max(0, row['deadline'] - time.time())))


def spawn(ticket, *, cleanup=False):
    # Separate from the launching CLI so cancellation and SSH failure do not strand a lease.
    options = dict(creationflags=0x08000000 | subprocess.CREATE_NEW_PROCESS_GROUP) if os.name == 'nt' else dict(start_new_session=True)
    command = [sys.executable, '-I', '-B', '-X', 'utf8', str(CLI), 'vultr', '_watch', '--ticket', ticket]
    if cleanup:
        command.append('--cleanup')
    return subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, cwd=CLI.parents[1], **options)


def start(api, root, slot, spec, image, cap):
    info = task_info(root)
    offer = quote(api, **spec)
    ticket = reserve(info, slot, offer, image, cap, api.headroom())
    try:
        marker = literal(Path(info['root']) / MARKER)
        marker.touch(exist_ok=True)
        try:
            process = spawn(ticket)
        except OSError:
            update(ticket, phase='NOT_SENT', reserved='0', issue='Could not start the lease watcher')
            raise
        while True:
            row = read(ticket)
            if row['phase'] == 'RUNNING':
                return row
            if row['phase'] in FINAL or row['phase'] == 'UNKNOWN' or process.poll() is not None:
                raise ValueError('Vultr launch did not complete. Read task lease status.')
            if time.time() - row['created'] > 150:
                raise ValueError('Creation result pending. Check status before any new work.')
            time.sleep(1)
    except BaseException:
        release(ticket, wait=0)
        raise


def release(ticket, wait=80):
    row = read(ticket)
    if row['phase'] in FINAL:
        return row
    update(ticket, stop=1)
    if row['phase'] in ('RESERVED', 'PREPARING'):
        return reconcile(API(), ticket)
    restarted = False
    until = time.monotonic() + wait
    while True:
        row = read(ticket)
        if row['phase'] in FINAL:
            return row
        if not restarted and time.time() - row['heartbeat'] > 50:
            spawn(ticket, cleanup=True)
            restarted = True
        if time.monotonic() >= until:
            break
        time.sleep(2)
    return read(ticket)


def closure(task):
    rows = history(task)
    if not rows:
        return ['Vultr task ledger missing. Restore the original host binding.']
    return ['Vultr ' + row['slot'] + ' ' + row['phase'] + ' requires verified release'
            for row in rows if row['phase'] not in FINAL]
