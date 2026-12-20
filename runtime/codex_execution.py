"""Read existing working state, not a second research ledger or quality judge."""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
from .codex_modes import execution_generation, governed_generation
from .codex_session import _session, _read_json, _current_requirements, task_parameters
from .codex_lifecycle import load_lifecycle


def _pending(value, origin):
    if not isinstance(value, list) or any(not isinstance(i, str) or not i.strip() for i in value):
        raise ValueError('unreadable pending work: ' + origin)
    return [{'origin': origin, 'work': item} for item in value]


def _bytes(path):
    path = Path(path)
    if path.is_symlink() or getattr(path, 'is_junction', lambda: False)():
        raise ValueError('working references must not be links')
    if not path.is_file():
        return None
    digest = sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def packet(root: Path, *, observe_progress: bool = False, verify_evidence: bool = False) -> dict:
    root, metadata = _session(root)
    if not execution_generation(metadata['P_run']):
        raise ValueError('execution work packets require a 3.1+ task; use the original pinned workflow')
    life = load_lifecycle(root)
    pending, lines, observed, stale = [], [], {}, []
    governed = None
    if governed_generation(metadata['P_run']):
        from .codex_governance import status as governed_status
        governed = governed_status(root, verify_evidence=verify_evidence)
    current_lines = (governed['routes'] if governed is not None and governed['plan'] is not None else None)
    path = root / 'continuity/current.json'
    saved = _read_json(path) if path.exists() else None
    if saved is not None:
        if (saved.get('format') != 'digr-continuity-1' or saved.get('task_uuid') != metadata['task_uuid']
                or saved.get('P_run') != metadata['P_run']):
            raise ValueError('working checkpoint belongs to another task')
        pending.extend(_pending(saved.get('pending'), 'continuity/current.json'))
        if saved.get('input_ref') != life['task_input_ref']:
            stale.append('checkpoint predates the current task input; reconcile affected understanding and pending work')
        for item in saved.get('references', []):
            if not isinstance(item, dict) or not isinstance(item.get('path'), str):
                raise ValueError('unreadable checkpoint reference')
    for path in sorted((root / 'lines').glob('*/line.json')):
        line = _read_json(path)
        if line.get('line_id') != path.parent.name:
            raise ValueError('working line identity mismatch')
        if current_lines is not None and line['line_id'] not in current_lines:
            continue  # The preserved package belongs to a superseded scope.
        pending.extend(_pending(line.get('unhandled'), path.relative_to(root).as_posix()))
        lines.append({key: line.get(key) for key in ('line_id', 'owner', 'candidate', 'content_status',
                                                   'responsibility_status', 'next_action', 'unhandled', 'work')})
        for key in ('candidate', 'work'):
            if observe_progress and line.get(key):
                observed[line[key]] = _bytes(line[key])
    governed_gaps = governed['closure_issues'] if governed is not None else []
    fingerprint = (sha256(json.dumps({'input': life['task_input_ref'], 'observed': observed, 'governed': governed,
                                     'public_understanding': saved.get('understanding') if saved else None},
                                    sort_keys=True, ensure_ascii=False).encode()).hexdigest()
                   if observe_progress else None)
    input_pending = life['message_id'] != life['handled_message_id']
    if life['status'] != 'ACTIVE':
        action = 'HONOR_LIFECYCLE'
    elif input_pending:
        action = 'HANDLE_CURRENT_INPUT'
    elif governed is not None and governed['plan'] is None:
        action = 'CALIBRATE_CURRENT_TASK'
    elif stale:
        action = 'RECONCILE_CURRENT_WORK'
    elif pending or governed_gaps:
        action = 'CONTINUE_ACTUAL_WORK'
    else:
        action = 'MAIN_JUDGES_RESULT_AND_REQUIREMENTS'
    return {'format': 'digr-execution-packet-1', 'P_run': metadata['P_run'],
            'task_uuid': metadata['task_uuid'], 'lifecycle': life['status'],
            'input_ref': life['task_input_ref'], 'pending_input': input_pending,
            'request': (root / 'REQUEST.txt').as_posix(),
            'current_user_source': life['current_message']['source'],
            'explicit_line_requirements': _current_requirements(root, metadata),
            'task_parameters': task_parameters(root), 'lines': lines,
            'checkpoint': saved, 'known_pending': pending, 'recovery_issues': stale,
            **({'governed_work': governed} if governed is not None else {}),
            'closure_issues': [*stale, *governed_gaps, *(item['origin'] + ': ' + item['work'] for item in pending)],
            'recommended_action': action, 'progress_fingerprint': fingerprint,
            'progress_scope': ('observed work/candidate bytes, public understanding and current input; not substantive research progress'
                               if observe_progress else 'NOT_REQUESTED; ordinary work status does not rehash source materials'),
            'status_basis': 'working declarations; not independent completion evidence',
            'semantic_completion': False}


def status(root: Path, *, verify_evidence: bool = False) -> dict:
    """Embed only a compact view when the caller already carries the materials."""
    value = packet(root, verify_evidence=verify_evidence)
    fields = ('P_run', 'task_uuid', 'lifecycle', 'input_ref', 'pending_input',
              'known_pending', 'recovery_issues', 'closure_issues', 'recommended_action',
              'status_basis', 'semantic_completion')
    from .codex_modes import fifth_generation
    compact = {}
    if fifth_generation(value['P_run']) and value.get('governed_work'):
        work = value['governed_work']
        compact['governed_work'] = {key: work.get(key) for key in
                                    ('revision', 'unit_count', 'source_faces', 'line_tokens', 'open_units', 'next_research')}
    return {'format': 'digr-execution-status-1', **compact, **{key: value[key] for key in fields},
            'next_actions': [{'line_id': line['line_id'], 'next_action': line['next_action']}
                             for line in value['lines'] if line['unhandled']],
            'checkpoint_next_action': (value['checkpoint'] or {}).get('next_action')}
