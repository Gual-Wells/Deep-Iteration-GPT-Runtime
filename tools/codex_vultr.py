"""Vultr compute for DIGR. Price checks and status never allocate resources."""
from __future__ import annotations

import argparse
from decimal import InvalidOperation
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

from addons.vultr import client, jobs, leases


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    subs = p.add_subparsers(dest='action', required=True)
    for action in ('status','regions','images','plans','quote','run','start','exec','release','_watch'):
        q = subs.add_parser(action)
        if action in ('status','run','start','exec','release'):
            q.add_argument('--root', type=Path, required=action != 'status', help='Active DIGR task directory')
        if action in ('run','start','exec','release'):
            q.add_argument('--slot', default='main')
        if action in ('plans','quote','run','start'):
            q.add_argument('--region', required=True)
            q.add_argument('--plan')
            q.add_argument('--minutes', type=int, default=50 if action in ('quote','plans') else None,
                           required=action in ('run','start'))
            q.add_argument('--cpu', type=int, default=1, help='Minimum vCPUs')
            q.add_argument('--ram', type=int, default=1, help='Minimum RAM in MiB')
            q.add_argument('--gpu', action='store_true')
            q.add_argument('--vram', type=int, default=0, help='Minimum provider-listed GPU memory in GB')
        if action in ('run','start'):
            q.add_argument('--max-usd', required=True, help='Cumulative task compute budget, set by Main within authority')
            q.add_argument('--image', type=int, default=2284, help='Default Ubuntu 24.04 LTS x64')
        if action in ('run','exec'):
            q.add_argument('--script', required=True, help='UTF-8 bash script in the task directory')
            q.add_argument('--upload', action='append', default=[], help='One task file, repeatable')
            q.add_argument('--collect', action='append', default=[], help='One remote result filename, repeatable')
        if action == '_watch':
            q.add_argument('--ticket', required=True)
            q.add_argument('--cleanup', action='store_true')
    return p


def command(a, api):
    if a.action == '_watch':
        return leases.watch(a.ticket, api, cleanup_only=a.cleanup)
    if a.action == 'status':
        if a.root:
            info = leases.task_info(a.root, active=False)
            return {'leases': [leases.report(r) for r in leases.history(info['task'])]}
        return api.status()
    if a.action in ('regions', 'images'):
        endpoint = 'regions' if a.action == 'regions' else 'os'
        return [{key: row.get(key) for key in ('id','city','country','name','arch') if key in row}
                for row in api.rows(endpoint, endpoint, public=True)]
    if a.action == 'release':
        info = leases.task_info(a.root, active=False)
        row = leases.last(info['task'], a.slot)
        if row['pin'] != info['pin'] or row['root'] != info['root']:
            raise ValueError('Wrong lease owner')
        return {'lease':leases.report(leases.release(row['ticket']))}
    if a.action in ('run','exec'):
        job = jobs.inputs(a.root, a.script, a.upload, a.collect)
    if a.action == 'exec':
        return jobs.execute(api, leases.active_slot(a.root, a.slot), job)
    spec = {k:getattr(a,k) for k in ('region','plan','cpu','ram','gpu','vram','minutes')}
    if a.action == 'plans':
        return client.offers(api, **spec)
    if a.action == 'quote':
        return {'offer':client.quote(api, **spec), 'created':False}
    row = leases.start(api, a.root, a.slot, spec, a.image, a.max_usd)
    if a.action == 'start':
        return {'lease':leases.report(row)}
    try:
        result = jobs.execute(api, row, job)
    finally:
        after = leases.release(row['ticket'])
        if after['phase'] not in leases.FINAL:
            print('Release pending. Check vultr status --root and retry release.', file=sys.stderr)
    return {**result, 'lease':leases.report(after)}


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        result = command(args, client.API())
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if isinstance(result, dict):
            if result.get('exit_code') or result.get('missing'):
                return 1
            if args.action in ('run','release') and result['lease']['phase'] not in leases.FINAL:
                return 3
        return 0
    except (client.ProviderError, ValueError) as exc:
        msg = str(exc) if type(exc) in (client.ProviderError, ValueError) else type(exc).__name__
    except (OSError, KeyError, TypeError, InvalidOperation, sqlite3.Error, subprocess.SubprocessError) as exc:
        msg = type(exc).__name__
    print(json.dumps({'error':msg, 'action':args.action}, ensure_ascii=False), file=sys.stderr)
    return 2
