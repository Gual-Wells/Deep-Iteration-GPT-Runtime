"""Compact task-facing catalog. Reading it never opens a credential or runs a provider."""
import json
from pathlib import Path

ROOT = Path(__file__).absolute().parents[1]


def catalog():
    return json.loads((ROOT / 'addons' / 'index.json').read_text(encoding='utf8'))


def entry(name):
    for row in catalog():
        if row['id'] == name:
            return row
    raise ValueError('Unknown DIGR add-on')


def check(root):
    index = root / 'addons/index.json'
    if not index.is_file():
        raise ValueError('Missing DIGR add-on catalog in the executable distribution')
    rows = json.loads(index.read_text(encoding='utf8'))
    ids = [item['id'] for item in rows]
    if len(set(ids)) != len(rows) or set(ids) != {
            'paper-pool','paper-scout','multi-database','openai-delegate','vultr'}:
        raise ValueError('Unexpected DIGR add-on catalog')
    for row in rows:
        if not row['use'] or not row['example'].startswith('addons ' + row['id'] + ' '):
            raise ValueError('Missing task entry for ' + row['id'])
        if not (root / row['path']).is_file():
            raise ValueError('Missing add-on guide: ' + row['id'])
        if row['id'] == 'paper-pool':
            continue
        project = json.loads((root/'addons'/row['id']/'project.json').read_text(encoding='utf8'))
        if (project['managedBy'], project['id'], project['name'], project['readme']) != (
                'DIGR', row['id'], row['name'], row['path']):
            raise ValueError('Add-on identity mismatch')
