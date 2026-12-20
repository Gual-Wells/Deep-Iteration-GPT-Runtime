"""Run a script with selected inputs in the leased machine's scratch space."""
from __future__ import annotations

from contextlib import ExitStack
import ipaddress
import os
from pathlib import Path
import subprocess
import time
import uuid

from .client import literal, identity, identifier
from .leases import active_slot, owned


def inputs(root, script, uploads, outputs):
    root = literal(Path(root).absolute())
    def source(name):
        f = literal(root / name)
        if not f.is_relative_to(root) or not f.is_file():
            raise ValueError('Use existing files inside this task directory')
        return f
    paths = [source(item) for item in uploads]
    names = [identifier(p.name) for p in paths]
    if len(set(names)) != len(paths):
        raise ValueError('Upload basenames must be distinct')
    for name in outputs:
        identifier(name)
    if len({name.casefold() for name in outputs}) != len(outputs):
        raise ValueError('Use distinct artifact names')
    return source(script), paths, outputs


def _ssh(row, host, path, command):
    ssh = r'C:\Windows\System32\OpenSSH\ssh.exe' if os.name == 'nt' else 'ssh'
    null = os.devnull
    return [ssh, '-F', null, '-i', str(identity()), '-o', 'IdentitiesOnly=yes',
            '-o', 'BatchMode=yes', '-o', 'IdentityAgent=none', '-o', 'ForwardAgent=no',
            '-o', 'ConnectTimeout=8', '-o', 'ServerAliveInterval=12', '-o', 'ServerAliveCountMax=3',
            '-o', 'StrictHostKeyChecking=accept-new', '-o', 'GlobalKnownHostsFile=' + null,
            '-o', 'UserKnownHostsFile="' + literal(path / 'known_hosts').as_posix() + '"',
            'root@' + str(ipaddress.IPv4Address(host)), 'cd /root && ' + command]


def execute(api, row, job):
    script, uploads, outputs = job
    root = Path(row['root'])
    folder = literal(root / 'vultr' / row['ticket'])
    run = folder / uuid.uuid4().hex
    run.mkdir(parents=True)
    artifacts = run / 'outputs'
    artifacts.mkdir()

    def remaining():
        current = active_slot(root, row['slot'])
        if current['ticket'] != row['ticket']:
            raise ValueError('Lease changed during job')
        return max(1, row['deadline'] - time.time())

    # Only retry the readiness probe. Never replay application work on a transport error.
    while remaining():
        instance = api.instance(row['uid'])
        if instance:
            owned(row, instance)
            host = instance.get('main_ip')
            if instance.get('status') == 'active' and host and host != '0.0.0.0':
                ip = ipaddress.IPv4Address(host)
                if not ip.is_global:
                    raise ValueError('No public address for this lease')
                try:
                    test = subprocess.run(_ssh(row, host, folder, 'true'), stdin=subprocess.DEVNULL,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=min(15, remaining()))
                    if test.returncode == 0:
                        break
                except subprocess.TimeoutExpired:
                    pass
        time.sleep(min(5, remaining()))

    def remote(command, incoming=None, dest=None):
        with ExitStack() as files:
            data = files.enter_context(incoming.open('rb')) if incoming else subprocess.DEVNULL
            out = files.enter_context(dest.open('xb')) if dest else subprocess.DEVNULL
            log = files.enter_context((run / 'stderr.log').open('ab'))
            return subprocess.run(_ssh(row, host, folder, command), stdin=data, stdout=out, stderr=log,
                                  timeout=remaining()).returncode

    for path in uploads:
        if remote('cat > ' + identifier(path.name), path):
            raise ValueError('Upload failed. Workload was not submitted.')
    code = remote('bash -s', script, run / 'stdout.log')
    fetched, failed = [], []
    for name in outputs:
        partial = run / (uuid.uuid4().hex + '.partial')
        if remote('cat -- ' + identifier(name), dest=partial):
            failed.append(name)
        else:
            partial.replace(artifacts / name)
            fetched.append(name)
    return dict(exit_code=code, result_directory=str(run), retrieved=fetched, missing=failed)
