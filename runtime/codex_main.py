"""Portable Main handoff and artifact-application bridge.

Chat/API hosts read a packet, do their actual intellectual work, then submit
public decisions and real artifact references. This bridge makes no model
requests and grants no spending, messaging or deployment permission. Network
tools still use their owning permission and reservation mechanisms.
"""
from __future__ import annotations

from .codex_decision import serialized

from hashlib import sha256
import json
from pathlib import Path
import re
from .codex_session import _session, _read_json, _write_json, update_line
from .codex_lifecycle import load_lifecycle, require_active
from .codex_modes import continuous_generation
from .validation import require_nonempty_text as text

HOSTS = {'codex', 'chat', 'claude-api', 'other-api'}


def _context(root):
    root, metadata = _session(root)
    if not continuous_generation(metadata['P_run']):
        raise ValueError('portable Main requires a 3.0+ task')
    return root, metadata


def _token(root, metadata, state, lifecycle):
    foundation = _read_json(root / 'foundation.json') if (root / 'foundation.json').is_file() else {}
    value = {'task_uuid': metadata['task_uuid'], 'P_run': metadata['P_run'], 'epoch': state['epoch'],
             'input': lifecycle['task_input_ref'], 'foundation_revision': foundation.get('revision'),
             'authorization': {k: lifecycle.get(k) for k in ('claude_policy', 'delivery_policy',
                                                            'court_parameter_source', 'u0_parameter_source')},
             'task_parameters': _read_json(root / 'task-parameters.json'),
             'work': {p.as_posix(): sha256(p.read_bytes()).hexdigest()
                      for p in [*sorted((root / 'lines').glob('*/line.json')),
                                *([root / 'continuity' / 'current.json'] if (root / 'continuity' / 'current.json').exists() else [])]},
             'materials': {}}
    from .codex_modes import fifth_generation
    if fifth_generation(metadata['P_run']):
        from .codex_governance import current
        from .codex_decision import candidates
        plan = current(root, metadata, lifecycle)
        value['decisions'] = [candidates(root, plan), plan['main_selection']] if plan else None
    paths = []
    for line in (root / 'lines').glob('*/line.json'):
        candidate = _read_json(line).get('candidate')
        if candidate:
            paths.append(candidate)
    checkpoint = root / 'continuity' / 'current.json'
    if checkpoint.exists():
        paths.extend(ref['path'] for ref in _read_json(checkpoint).get('references', []))
    for supplied in paths:
        path = Path(supplied)
        value['materials'][path.as_posix()] = sha256(path.read_bytes()).hexdigest() if path.is_file() else None
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _state(root, metadata):
    path = root / 'main' / 'control.json'
    state = _read_json(path)
    if state.get('task_uuid') != metadata['task_uuid'] or state.get('P_run') != metadata['P_run']:
        raise ValueError('Main control belongs to another task')
    return state


@serialized
def claim(root: Path, supplied: dict) -> dict:
    root, metadata = _context(root)
    from .codex_council import _writer
    with _writer(root / 'main'):
        lifecycle = require_active(root)
        host = supplied.get('host')
        if host not in HOSTS:
            raise ValueError('host must identify actual codex/chat/claude-api/other-api')
        quote = text('actual user selection excerpt', supplied.get('selection_quote'))
        source_ref = text('actual user source reference', supplied.get('source_ref'))
        current = lifecycle['current_message']['source']
        original = (root / 'REQUEST.txt').read_text(encoding='utf-8-sig')
        if source_ref == current['source_ref']:
            source = current['text']
        elif source_ref == metadata['request_origin']:
            source = original
        else:
            raise ValueError('Main selection must bind original or current handled user source')
        if quote not in source:
            raise ValueError('Main selection quote is absent from the actual user source')
        path = root / 'main' / 'control.json'
        prior = _state(root, metadata) if path.exists() else None
        state = {'format': 'digr-main-control-1', 'task_uuid': metadata['task_uuid'], 'P_run': metadata['P_run'],
                 'host': host, 'actor': text('actual Main actor', supplied.get('actor')),
                 'epoch': prior['epoch'] + 1 if prior else 1,
                 'selection': {'source_ref': source_ref, 'quote': quote},
                 'operations': prior.get('operations', {}) if prior else {},
                 'history': [*(prior.get('history', []) if prior else []),
                                              *([{'host': prior['host'], 'actor': prior['actor'], 'epoch': prior['epoch']}] if prior else [])]}
        _write_json(path, state)
    return packet(root)


def packet(root: Path) -> dict:
    root, metadata = _context(root)
    state = _state(root, metadata)
    lifecycle = load_lifecycle(root)
    from .codex_continuity import packet as recovery
    from .codex_governance import current
    from .codex_decision import candidates
    from .codex_modes import fifth_generation
    plan = current(root, metadata, lifecycle) if fifth_generation(metadata['P_run']) else None
    return {'format': 'digr-main-packet-1', 'host': state['host'], 'actor': state['actor'],
            'epoch': state['epoch'], 'line_tokens': candidates(root, plan) if plan else {}, 'decision_token': _token(root, metadata, state, lifecycle),
            'operations': {key: {'status': item['status'], 'epoch': item['epoch']}
                           for key, item in state['operations'].items()},
            'research': recovery(root),
            'authority': 'Only current authorized task actions; paid calls and external effects use their existing guarded entrances.',
            'next_submission': 'main apply with actor, epoch, decision_token, operation_id, decision, line_id and candidate'}


@serialized
def apply(root: Path, supplied: dict) -> dict:
    root, metadata = _context(root)
    from .codex_council import _writer
    from .codex_foundation import require_foundation_ready
    with _writer(root / 'main'):
        lifecycle = require_active(root)
        require_foundation_ready(root)
        state = _state(root, metadata)
        identifier = supplied.get('operation_id')
        if not isinstance(identifier, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,95}', identifier):
            raise ValueError('operation_id must be a stable simple identity')
        digest = sha256(json.dumps(supplied, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        if supplied.get('epoch') != state['epoch'] or supplied.get('actor') != state['actor']:
            raise ValueError('stale or unassigned Main cannot apply a decision')
        if identifier in state['operations']:
            previous = state['operations'][identifier]
            if previous['digest'] != digest:
                raise ValueError('operation identity was already used for another decision')
            if previous['status'] != 'APPLIED':
                raise ValueError('operation result is uncertain; inspect actual line/artifact before reconciliation')
            return previous
        from .codex_modes import fifth_generation
        from .codex_decision import ticket
        from .codex_governance import require_current
        line_ticket = None
        if fifth_generation(metadata['P_run']):
            plan = require_current(root, metadata, lifecycle)
            line = supplied['line_id']
            if line not in plan['routes'] or state['actor'] != plan['routes'][line]['actor']:
                raise ValueError('Main may only update its own current route')
            line_ticket = ticket(root, plan, line)
        if (supplied.get('decision_token') != _token(root, metadata, state, lifecycle)
                and (not line_ticket or supplied.get('decision_token') != line_ticket)):
            raise ValueError('task, requirements or authorization changed; read a fresh packet')
        decision = text('actual public Main decision', supplied.get('decision'))
        candidate = Path(text('actual candidate path', supplied.get('candidate')))
        if not candidate.is_absolute():
            candidate = root / candidate
        candidate = candidate.resolve()
        ref = sha256(candidate.read_bytes()).hexdigest()
        expected = supplied.get('candidate_sha256')
        if ref != expected:
            raise ValueError('candidate bytes differ from the Main decision')
        line_state = {
            'candidate': candidate.as_posix(),
            'candidate_ref': {'path': candidate.as_posix(), 'kind': 'file', 'sha256': ref},
            'content_status': text('content_status', supplied.get('content_status', 'IN_PROGRESS')),
            'responsibility_status': text('responsibility_status', supplied.get('responsibility_status', 'UNVERIFIED')),
            'next_action': text('actual next action', supplied.get('next_action')),
            'unhandled': supplied.get('unhandled', []), 'owner': state['actor']}
        if not isinstance(line_state['unhandled'], (list, tuple)):
            raise TypeError('unhandled must be a list or tuple of public pending matters')
        line_state['unhandled'] = [text('unhandled item', item) for item in line_state['unhandled']]
        # Save the intent before modifying a line. A crash never auto-resends.
        operation = {'digest': digest, 'status': 'RESERVED_UNCERTAIN', 'decision': decision,
                     'candidate': candidate.as_posix(), 'candidate_sha256': ref,
                     'line_id': supplied['line_id'], 'epoch': state['epoch'], 'expected_line_state': line_state}
        state['operations'][identifier] = operation
        _write_json(root / 'main' / 'control.json', state)
        require_active(root)
        update_line(root, supplied['line_id'], candidate=candidate,
                    content_status=line_state['content_status'],
                    responsibility_status=line_state['responsibility_status'],
                    next_action=line_state['next_action'],
                    unhandled=line_state['unhandled'], owner=line_state['owner'], decision_token=line_ticket)
        operation['status'] = 'APPLIED'
        _write_json(root / 'main' / 'control.json', state)
        return operation


@serialized
def reconcile(root: Path, supplied: dict) -> dict:
    """Read actual line and artifact after uncertain application; never retry it."""
    root, metadata = _context(root)
    from .codex_council import _writer
    with _writer(root / 'main'):
        require_active(root)
        state = _state(root, metadata)
        if supplied.get('actor') != state['actor'] or supplied.get('epoch') != state['epoch']:
            raise ValueError('only the current actual Main may reconcile a historical application')
        operation = state['operations'][supplied['operation_id']]
        if operation['status'] != 'RESERVED_UNCERTAIN':
            return operation
        line = _read_json(root / 'lines' / operation['line_id'] / 'line.json')
        candidate = Path(operation['candidate'])
        observed = sha256(candidate.read_bytes()).hexdigest() if candidate.is_file() else None
        expected = operation.get('expected_line_state')
        matches = (isinstance(expected, dict) and bool(expected)
                   and all(line.get(key) == value for key, value in expected.items())
                   and observed == operation['candidate_sha256'])
        operation['reconciliation'] = {
            'reason': text('actual recovery basis', supplied.get('reason')),
            'observed_line': {key: line.get(key) for key in expected} if isinstance(expected, dict) else line.get('candidate_ref'),
            'observed_sha256': observed,
            'epoch': state['epoch'], 'matches_applied_candidate': matches}
        # A mismatch may be an unapplied operation OR a later changed result.
        # Preserve that distinction rather than declare a safe resend.
        operation['status'] = 'APPLIED' if matches else 'UNRESOLVED_CHANGED_OR_NOT_APPLIED'
        _write_json(root / 'main' / 'control.json', state)
        return operation
