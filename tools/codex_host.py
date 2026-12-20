"""Select a verified executor before any version-specific CLI code runs."""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys


_PIN = re.compile(r'(\d+\.\d+\.\d+)@([0-9a-f]{40})\Z')


def _literal(path: Path) -> Path:
    path = path.absolute()
    if '..' in path.parts or any(part.is_symlink() or getattr(part, 'is_junction', lambda: False)()
                                  for part in reversed((path, *path.parents))):
        raise ValueError(f'Use a literal local path for {path.name}')
    return path


def _json(path: Path) -> dict:
    value = json.loads(_literal(path).read_text(encoding='utf-8-sig'))
    if not isinstance(value, dict):
        raise ValueError(f'Invalid object in {path.name}')
    return value


def _inventory(index: dict) -> dict:
    """The earlier host recorded rows, later releases used a path-keyed map."""
    entries = index.get('files')
    if isinstance(entries, dict):
        pairs = entries.items()
    elif isinstance(entries, list) and all(isinstance(item, dict) for item in entries):
        pairs = ((item.get('path'), item) for item in entries)
    else:
        raise ValueError('Unreadable executor inventory')
    files = {}
    for path, item in pairs:
        if (not isinstance(path, str) or not path or not isinstance(item, dict)
                or not isinstance(item.get('sha256'), str) or not re.fullmatch(r'[0-9a-f]{64}', item['sha256'])):
            raise ValueError('Invalid executor inventory entry')
        rel = PurePosixPath(path)
        if (not rel.parts or rel.is_absolute() or '..' in rel.parts or '\\' in path or ':' in path
                or rel.as_posix() != path or item.get('path', path) != path):
            raise ValueError('Unsafe executor inventory path')
        if path in files:
            raise ValueError('Duplicate executor inventory entry')
        files[path] = item
    return files


def select_executor(registry: Path, pin: str) -> dict:
    match = _PIN.fullmatch(pin)
    if match is None:
        raise ValueError('An acquired version@full-commit-SHA is required')
    version, commit = match.groups()
    locator = _json(registry)
    entry = locator.get('installed_distributions', {}).get(pin)
    if entry is None and (locator.get('version'), locator.get('source_commit')) == (version, commit):
        entry = locator
    if not entry or (entry.get('version'), entry.get('source_commit')) != (version, commit):
        raise ValueError(f'No verified exact executor for {pin}; install or open the acquired distribution')
    root = _literal(Path(entry['root']))
    cli = _literal(Path(entry['cli']))
    index_path = _literal(Path(entry['file_manifest']))
    if cli != root / 'tools/codex.py' or index_path.parent != root:
        raise ValueError('Executor and inventory must belong to the registered distribution')
    index_bytes = index_path.read_bytes()
    if sha256(index_bytes).hexdigest() != entry.get('file_manifest_sha256'):
        raise ValueError('The registered executor inventory changed')
    index = json.loads(index_bytes)
    if not isinstance(index, dict):
        raise ValueError('Invalid executor inventory')
    if (index['source_commit'], index['source_tree']) != (commit, entry.get('source_tree')):
        raise ValueError('The executor inventory belongs to another commit or tree')
    files = _inventory(index)
    code = {'runtime', 'tools', 'codex'}
    if tuple(map(int, version.split('.'))) >= (6,2,0):
        code.add('addons')
        if not {'addons/index.json','addons/vultr/client.py','tools/codex_vultr.py'} <= files.keys():
            raise ValueError('Missing add-on files in executor inventory')
    for path, expected in files.items():
        rel = PurePosixPath(path)
        if rel.parts[0] in code:
            actual = _literal(root.joinpath(*rel.parts)).read_bytes()
            if sha256(actual).hexdigest() != expected['sha256']:
                raise ValueError(f'Executor bytes changed: {path}')
    for directory in code - {'codex'}:
        for folder, directories, names in os.walk(_literal(root / directory), followlinks=False):
            for child in directories:
                _literal(Path(folder) / child)
            for name in names:
                if name.endswith('.py') and _literal(Path(folder) / name).relative_to(root).as_posix() not in files:
                    raise ValueError('Unregistered Python source in the selected executor')
    if not {'codex/VERSION', 'codex/manifest.json', 'tools/codex.py'} <= files.keys():
        raise ValueError('The selected inventory does not cover the Codex entry points')
    if ((root / 'codex/VERSION').read_text(encoding='utf-8').strip() != version
            or _json(root / 'codex/manifest.json')['version'] != version):
        raise ValueError('The selected executor declares a different protocol version')
    return {'P_run': pin, 'cli': str(cli), 'root': str(root), 'source_tree': index['source_tree']}


def _arguments_pin(args: list[str], pin: str) -> None:
    checked = set()
    for index, word in enumerate(args):
        option, separator, supplied = word.partition('=')
        if option not in {'--p-run', '--root'}:
            if len(option) > 2 and option.startswith('--') and any(target.startswith(option) for target in ('--p-run', '--root')):
                raise ValueError('Use the full --p-run and --root options with the exact-pin dispatcher')
            continue
        checked.add(option)
        if not separator:
            if index + 1 == len(args):
                raise ValueError(f'A value is required for {option}')
            supplied = args[index + 1]
        if option == '--p-run' and supplied != pin:
            raise ValueError('The requested task pin differs from the selected executor')
        if option == '--root':
            metadata = Path(supplied) / 'session.json'
            if metadata.is_file() and _json(metadata)['P_run'] != pin:
                raise ValueError('The existing task belongs to a different executable pin')
    if args[:2] == ['task', 'create'] and '--p-run' not in checked:
        raise ValueError('Task creation must explicitly declare the acquired --p-run')


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    for action in ('select', 'run'):
        command = sub.add_parser(action)
        command.add_argument('--registry', type=Path, required=True)
        command.add_argument('--pin', required=True)
        if action == 'run':
            command.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    try:
        executor = select_executor(args.registry, args.pin)
        if args.action == 'select':
            print(json.dumps(executor, ensure_ascii=False))
            return 0
        arguments = args.command[1:] if args.command[:1] == ['--'] else args.command
        if not arguments:
            raise ValueError('An actual DIGR CLI command is required after --')
        if arguments[0] == 'host':
            raise ValueError('Run the exact-pin dispatcher once for each command')
        _arguments_pin(arguments, args.pin)
        env = {**os.environ, 'DIGR_SELECTED_EXECUTOR_PIN': args.pin, 'PYTHONIOENCODING': 'utf-8'}
        return subprocess.call([sys.executable, '-I', '-B', '-X', 'utf8', executor['cli'], *arguments], env=env)
    except (OSError, TypeError, ValueError, KeyError) as error:
        print('DIGR host: ' + str(error), file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
