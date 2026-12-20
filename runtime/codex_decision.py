"""Serialize DIGR 5 decisions and bind only the inputs consumed by each Main."""
from __future__ import annotations

from functools import wraps
from hashlib import sha256
import json
from pathlib import Path
from threading import local

from .codex_modes import fifth_generation

_local = local()


def serialized(fn):
    """Nested Main calls share one OS lock. Never hold it for a model or network call."""
    @wraps(fn)
    def guarded(root, *args, **kwargs):
        from .codex_session import _session
        from .codex_council import _writer
        root, meta = _session(root)
        if not fifth_generation(meta['P_run']) or getattr(_local, 'task', None) == root:
            return fn(root, *args, **kwargs)
        prior = getattr(_local, 'task', None)
        with _writer(root / 'main/decision'):
            _local.task = root
            try:
                return fn(root, *args, **kwargs)
            finally:
                _local.task = prior
    return guarded


def digest(value):
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def stamp(state, line):
    """Exclude offers, clocks, observer and other routes' unrelated decisions."""
    from .codex_modes import sixth_generation
    if sixth_generation(state['P_run']):
        from .codex_research import _dependencies
        return digest([state['task_uuid'], state['P_run'], line, state['routes'][line],
                       state['selection'], state['plan']['parameters'], state['plan']['decision'],
                       _dependencies(state, line), state['decisions'].get(line),
                       *([state['plan']] if 'authorization' in state['plan'] else [])])
    return digest({'task': state['task_uuid'], 'pin': state['P_run'], 'line': line,
                   'route': state['routes'][line], 'plan': state['plan'], 'selection': state['selection'],
                   'work': {k: v for k, v in state['units'].items() if v['line'] == line},
                   'starts': {k: v for k, v in state.get('starts', {}).items() if v['line'] == line},
                   'collaboration': {k: v for k, v in state['collaborations'].items()
                                     if v.get('line') in (None, line)}})


def basis(root, state, line):
    from .codex_session import _read_json
    foundation = root / 'foundation.json'
    ctrl = root / 'main/control.json'
    return digest([stamp(state, line), _read_json(ctrl)['epoch'] if ctrl.exists() else None,
                   _read_json(foundation).get('revision') if foundation.exists() else None])


def snapshot(root, state, line):
    from .codex_session import _read_json
    path = root / 'lines' / line / 'line.json'
    package = _read_json(path) if path.exists() else {}
    candidate = package.get('candidate')
    actual = None
    if candidate:
        from .codex_session import _artifact_ref
        try:
            actual = _artifact_ref(Path(candidate))
        except (OSError, ValueError):
            actual = 'UNAVAILABLE'
    return digest([basis(root, state, line), package, actual])


def ticket(root, state, line):
    # A later Main approval or comparison also defeats a previously issued write ticket.
    approval = state.get('approval') or {}
    return digest([snapshot(root, state, line), state.get('main_selection'),
                   approval if approval.get('line') == line else None])


def comparison(root, state):
    return {line: snapshot(root, state, line) for line in state['routes']}


def selected(root, state):
    from .codex_session import _read_json, _artifact_ref
    selection = state['main_selection']
    if len(state['routes']) > 1 and (not selection or selection.get('candidates') != comparison(root, state)):
        raise ValueError('Select the current Main candidates after their last change')
    line = selection['line'] if selection else 'M01'
    package = _read_json(root / 'lines' / line / 'line.json')
    ref = package.get('candidate_ref')
    if (not ref or package.get('decision_basis') != basis(root, state, line)
            or _artifact_ref(Path(ref['path'])) != ref):
        raise ValueError('Apply current decisions to the actual candidate before approving the result')
    return line, ref


def candidates(root, state):
    return {line: ticket(root, state, line) for line in state['routes']}


def approval(root, state, supplied):
    """Main selects the exact schema-4 submission, including optional presentation edits."""
    from .codex_session import _artifact_ref
    from .codex_governance import _evidence
    from .codex_return import _input
    from .validation import require_nonempty_text as text
    line, candidate = selected(root, state)
    if (supplied.get('actor') != state['routes'][line]['actor']
            or supplied.get('decision_token') != ticket(root, state, line)):
        raise ValueError('Only the selected Main can approve a current submission')
    input_ref = _evidence(root, supplied.get('return_input'))
    if supplied.get('sha256') != input_ref['sha256']:
        raise ValueError('Check the exact submission bytes before approving')
    path = root / input_ref['path']
    _, paths, raw = _input(root, path, verify_delivery=False)
    if sha256(raw).hexdigest() != input_ref['sha256']:
        raise ValueError('Submission changed during approval')
    return {'line': line, 'candidate': candidate, 'token': snapshot(root, state, line),
            'choice': digest(state['main_selection']),
            'reason': text('Main decision on result and wording', supplied.get('effect')),
            'submission': input_ref, 'files': [_artifact_ref(p) for p in sorted(paths)]}


def check_submission(root, meta, path, raw, paths):
    if not fifth_generation(meta['P_run']):
        return
    from .codex_governance import require_current
    from .codex_lifecycle import require_active
    from .codex_session import _artifact_ref
    state = require_current(root, meta, require_active(root))
    line, ref = selected(root, state)
    selection = state.get('approval') or {}
    # Exact text-only bodies need no extra round trip. Everything else is explicitly frozen.
    body = json.loads(raw.decode('utf-8-sig'))
    if (selection.get('token') != snapshot(root, state, line) and set(body) <= {'schema_version', 'result', 'artifacts'} and not body.get('artifacts')
            and ref.get('sha256') == sha256(body['result'].encode()).hexdigest()):
        return
    if (selection.get('line') != line or selection.get('token') != snapshot(root, state, line)
            or selection.get('choice') != digest(state['main_selection'])
            or selection.get('candidate') != ref
            or selection.get('submission', {}).get('sha256') != sha256(raw).hexdigest()
            or selection.get('files') != [_artifact_ref(p) for p in sorted(paths)]):
        raise ValueError('Use governance approve to bind Main to this exact formal submission and candidate')
