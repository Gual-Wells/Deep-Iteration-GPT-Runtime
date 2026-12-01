"""A small recoverable public research checkpoint, not hidden model memory."""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from .codex_modes import continuous_generation
from .codex_session import _session, _read_json, _write_json
from .codex_lifecycle import load_lifecycle, require_active
from .validation import require_nonempty_text as text


def _ref(path, base):
    path = Path(path)
    if not path.is_absolute():
        path = base / path
    if path.is_symlink() or getattr(path, 'is_junction', lambda: False)():
        raise ValueError('checkpoint references must not traverse links')
    return {'path': path.absolute().as_posix(), 'sha256': sha256(path.read_bytes()).hexdigest()}


def checkpoint(root: Path, supplied: dict) -> dict:
    root, metadata = _session(root)
    if not continuous_generation(metadata['P_run']):
        raise ValueError('continuous checkpoints require a 3.0+ pin')
    from .codex_council import _writer
    with _writer(root / 'continuity'):
        lifecycle = require_active(root)
        understanding = text('public understanding, conditions and decision reasons', supplied.get('understanding'))
        pending = supplied.get('pending', [])
        if not isinstance(pending, list) or any(not isinstance(i, str) or not i.strip() for i in pending):
            raise ValueError('pending must describe actual unresolved work')
        refs = supplied.get('references', [])
        if not isinstance(refs, list):
            raise ValueError('references must select actual local materials or artifacts')
        value = {'format': 'digr-continuity-1', 'P_run': metadata['P_run'], 'task_uuid': metadata['task_uuid'],
                 'input_ref': lifecycle['task_input_ref'], 'understanding': understanding,
                 'pending': pending, 'references': [_ref(i, root) for i in refs],
                 'source_ref': text('actual public work reference', supplied.get('source_ref')),
                 'formation': 'PUBLIC_WORKING_KNOWLEDGE_NOT_MODEL_WEIGHTS'}
        if 'next_action' in supplied:
            value['next_action'] = text('actual next action', supplied['next_action'])
        _write_json(root / 'continuity' / 'current.json', value)
    return packet(root)


def packet(root: Path) -> dict:
    root, metadata = _session(root)
    if not continuous_generation(metadata['P_run']):
        raise ValueError('continuous recovery requires a 3.0+ pin')
    lifecycle = load_lifecycle(root)
    path = root / 'continuity' / 'current.json'
    saved = _read_json(path) if path.exists() else None
    if saved:
        if saved.get('task_uuid') != metadata['task_uuid'] or saved.get('P_run') != metadata['P_run']:
            raise ValueError('checkpoint belongs to another task')
        saved['current_input_matches'] = saved['input_ref'] == lifecycle['task_input_ref']
        for ref in saved['references']:
            try:
                ref['current'] = _ref(ref['path'], root)['sha256'] == ref['sha256']
            except (OSError, ValueError):
                ref['current'] = False
    # Keep actual notes as read-back references. No full-history replication.
    result = {'format': 'digr-continuity-packet-1', 'P_run': metadata['P_run'],
            'task_uuid': metadata['task_uuid'], 'mode': metadata['execution_mode'],
            'lifecycle': lifecycle['status'], 'latest_user_source': lifecycle['current_message']['source'],
            'current_task_input': lifecycle['task_input_ref'],
            'pending_input': lifecycle['message_id'] != lifecycle['handled_message_id'],
            'request': (root / 'REQUEST.txt').as_posix(), 'checkpoint': saved,
            'lines': [{**_read_json(path), 'record': path.as_posix()}
                      for path in sorted((root / 'lines').glob('*/line.json'))],
            'recovery': 'Review changed requirements/materials; retain supported judgments and reconsider stalled assumptions.',
            'semantic_completion': False}
    from .codex_modes import execution_generation
    if execution_generation(metadata['P_run']):
        from .codex_execution import status as execution_status
        result['execution'] = execution_status(root)
    return result
