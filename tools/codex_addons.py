"""Discover and use the installed distribution's add-ons. No network for list or detail."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from runtime.codex_addons import ROOT, catalog, entry


def private_path(name):
    from addons.vultr.client import directory, literal
    cfg = literal(directory() / 'addon-bindings.json')
    path = json.loads(cfg.read_text(encoding='utf-8-sig')).get(name) if cfg.is_file() else None
    if not path:
        raise ValueError('Missing private host binding for ' + name)
    return str(literal(Path(path)))


def database(folder, argv):
    env = os.environ.copy()
    if not env.get('CLOUDFLARE_API_TOKEN'):
        from addons.vultr.client import directory, literal
        tool = private_path('multi-database')
        temp = literal(directory() / 'storage-runtime')
        temp.mkdir(exist_ok=True)
        env.update(TEMP=str(temp), TMP=str(temp), WRANGLER_LOG_PATH=str(temp/'wrangler.log'),
                   WRANGLER_SEND_METRICS='false')
        auth = subprocess.run(['node', tool, 'auth','token','--json'], env=env,
             stdin=subprocess.DEVNULL, capture_output=True, timeout=45)
        if auth.returncode:
            raise ValueError('Current storage login unavailable')
        token = json.loads(auth.stdout).get('token')
        if not token:
            raise ValueError('No current storage credential')
        env['CLOUDFLARE_API_TOKEN'] = token
    return subprocess.call(['node',str(folder/'ops/ownership-registry.mjs'),*argv], env=env)


def delegate(folder, argv):
    p = argparse.ArgumentParser(description='Use stdin for text. Only ask sends a request.')
    p.add_argument('action',choices=('estimate','usage','ask'))
    for key in ('model','effort','max-output','max-usd'):
        p.add_argument('--' + key)
    a = p.parse_args(argv)
    options = {k:v for k,v in (('Model',a.model),('Effort',a.effort),
               ('MaxOutput',a.max_output),('MaxUsd',a.max_usd)) if v is not None}
    if a.action != 'ask':
        options[a.action.capitalize()] = True
    if a.action != 'estimate':
        options['BindingPath'] = private_path('openai-delegate')
    # Only non-secret options and a path enter this process. Prompt stays on stdin.
    env = dict(os.environ, DIGR_DELEGATE_OPTIONS=json.dumps(options), DIGR_ASK=str(folder/'ask.ps1'))
    code = """$ErrorActionPreference='Stop'
    $opts = $env:DIGR_DELEGATE_OPTIONS | ConvertFrom-Json -AsHashtable
    if ($opts.Usage) { & $env:DIGR_ASK @opts }
    else { & $env:DIGR_ASK -Text ([Console]::In.ReadToEnd()) @opts }"""
    return subprocess.call(['pwsh','-NoProfile','-NonInteractive','-Command',code],env=env)


def main(argv=None):
    argv = list(argv or [])
    try:
        if not argv or argv[0] in ('list','-h','--help'):
            print(json.dumps(catalog(),ensure_ascii=False,indent=2))
            return 0
        name = argv.pop(0)
        row = entry(name)
        folder = ROOT / 'addons' / name
        if not argv:
            print(json.dumps(dict(row,guide=str(ROOT/row['path'])),ensure_ascii=False,indent=2))
            return 0
        if name == 'vultr':
            from tools.codex_vultr import main as cloud
            return cloud(argv)
        if name == 'paper-pool':
            from tools.codex_paper_pool import main as papers
            return papers(argv)
        if name == 'paper-scout':
            return subprocess.call([sys.executable,'-I','-B','-X','utf8',str(folder/'scout.py'),*argv])
        if name == 'multi-database':
            return database(folder,argv)
        if name == 'openai-delegate':
            return delegate(folder,argv)
        raise ValueError('Missing add-on entry point')
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        print(str(exc) if type(exc) is ValueError else type(exc).__name__,file=sys.stderr)
        return 2
