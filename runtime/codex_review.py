"""Generation-3 issue review. Records public judgments; never generates them.

One candidate, one initial investigation, at most one routine supplement, and
at most one routine reconsideration per decision. Decisive new evidence OR a
new inference can reopen an affected issue. Equivalent presentation changes
may be rebound with a public reason. These are source checks, not proof of
the quality, independence or completeness of the host's research.
"""
from __future__ import annotations

from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re
from typing import Mapping

from .codex_modes import continuous_generation, governed_generation
from .codex_decision import serialized
from .codex_session import _session, _read_json, _write_json, task_parameters
from .codex_lifecycle import load_lifecycle, require_active
from .validation import require_nonempty_text as text

FORMAT = 'digr-continuous-review-1'
_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,95}')


def _path(root):
    return root / 'court' / 'review.json'


def _context(root, *, active=False):
    root, metadata = _session(root)
    if not continuous_generation(metadata['P_run']):
        raise ValueError('issue review requires a 3.0+ task; use the frozen court for older pins')
    lifecycle = require_active(root) if active else load_lifecycle(root)
    return root, metadata, lifecycle


def _source(root, supplied):
    from .codex_court import _source as source
    return source(root, supplied)


def _scope(root, lifecycle):
    foundation = _read_json(root / 'foundation.json') if (root / 'foundation.json').is_file() else {}
    task = task_parameters(root)
    return {'input': lifecycle['task_input_ref'], 'foundation_revision': foundation.get('revision'),
            'parameters': task['parameters'], **({'plan_revision': task['plan_revision']}
                                                 if 'plan_revision' in task else {})}


def _binding(root, supplied):
    from .codex_court import return_binding
    path = Path(text('return_input', supplied))
    if not path.is_absolute():
        path = root / path
    return path.as_posix(), return_binding(path.parent, _read_json(path))


def _read(root, metadata):
    state = _read_json(_path(root))
    if (state.get('format') != FORMAT or state.get('P_run') != metadata['P_run']
            or state.get('task_uuid') != metadata['task_uuid']):
        raise ValueError('review belongs to another task or pin')
    return state


def _current(root, state, lifecycle):
    _, binding = _binding(root, state['return_input'])
    if binding != state['binding'] or _scope(root, lifecycle) != state['scope']:
        raise ValueError('review material changed; rebind the actual affected scope before continuing')


def _save(root, state):
    _path(root).parent.mkdir(exist_ok=True)
    _write_json(_path(root), state)


def _participants(supplied, mode):
    formation = supplied.get('formation', 'same-context')
    if formation not in {'same-context', 'independent'}:
        raise ValueError('formation must describe actual same-context or independent research')
    actors = supplied.get('actors', {})
    if set(actors) != {'producer', 'questioner', 'judge'}:
        raise ValueError('identify the actual producer, questioner and judge')
    for role, actor in actors.items():
        text(role + ' actor', actor)
    if formation == 'independent':
        if len(set(actors.values())) != 3:
            raise ValueError('independent review needs three distinct actual actors')
        dispatches = supplied.get('dispatch_refs', {})
        if set(dispatches) != {'questioner', 'judge'}:
            raise ValueError('independent review needs actual questioner/judge dispatch references')
        for role, ref in dispatches.items():
            text(role + ' dispatch', ref)
    elif supplied.get('independent_required') is True:
        raise ValueError('same-context review cannot satisfy explicitly required independence')
    return {'formation': formation, 'actors': dict(actors), 'mode': mode,
            'dispatch_refs': dict(supplied.get('dispatch_refs', {})),
            'independent_required': supplied.get('independent_required') is True}


@serialized
def operate(root: Path, action: str, supplied: Mapping) -> dict:
    from .codex_council import _writer
    from .codex_court import required
    root, metadata, _ = _context(root, active=True)
    folder = root / 'court'
    with _writer(folder):
        lifecycle = require_active(root)
        if not required(root):
            raise ValueError('issue review requires the current source-bound C=1 choice')
        if action == 'open':
            if _path(root).exists():
                raise ValueError('review already exists; rebind or reopen its actual scope')
            selected, binding = _binding(root, supplied.get('return_input'))
            participants = _participants(supplied, metadata['execution_mode']['L'])
            if (governed_generation(metadata['P_run']) and metadata['execution_mode']['L'] == 4
                    and participants['formation'] != 'independent'):
                raise ValueError('L4 C=1 requires separate questioner and judge contexts')
            from .codex_modes import fifth_generation
            if fifth_generation(metadata['P_run']) and participants['formation'] == 'independent':
                from .codex_workers import receipt
                contexts = supplied.get('contexts', {})
                if not contexts.get('judge') or not contexts.get('questioner') or contexts['judge'] == contexts['questioner']:
                    raise ValueError('Use two distinct verified review contexts')
                participants['contexts'] = contexts
                participants['host_dispatches'] = {role: receipt(root, metadata, participants['dispatch_refs'][role],
                    role, participants['actors'][role], contexts[role]) for role in ('questioner', 'judge')}
            state = {'format': FORMAT, 'P_run': metadata['P_run'], 'task_uuid': metadata['task_uuid'],
                     'scope': _scope(root, lifecycle), 'return_input': selected, 'binding': binding,
                     'participants': participants,
                     'investigation': _source(root, supplied.get('source')),
                     'issues': {}, 'routine_supplements': 0, 'closing': None, 'history': [], 'candidate_revision': 1}
        else:
            state = _read(root, metadata)
            if action != 'rebind':
                _current(root, state, lifecycle)
            source = _source(root, supplied.get('source'))
            actor = text('actual actor', supplied.get('actor'))
            participants = state['participants']['actors']
            roles = {'file': 'questioner', 'answer': 'producer', 'rule': 'judge',
                     'rebind': 'judge', 'reopen': 'questioner'}
            if action not in roles or actor != participants[roles[action]]:
                raise ValueError('use the actual actor assigned to this review responsibility')
            if 'host_dispatches' in state['participants'] and roles[action] != 'producer':
                from .codex_workers import receipt
                proof = state['participants']
                role = roles[action]
                quote = text('actual public review return', supplied.get('worker_result'))
                verified = receipt(root, metadata, proof['dispatch_refs'][role], role, actor, proof['contexts'][role],
                                   result=quote)
                proof.setdefault('returns', []).append({'action': action, 'receipt': verified, 'role': role})
            if action == 'file':
                if state['closing'] and supplied.get('kind') != 'decisive':
                    raise ValueError('closed review needs an actual reopening before more filing')
                kind = supplied.get('kind', 'initial')
                if kind not in {'initial', 'supplement', 'decisive'}:
                    raise ValueError('filing kind must be initial, supplement or decisive')
                if kind == 'initial' and state.get('initial_filed'):
                    raise ValueError('initial filing already recorded; use one consolidated supplement')
                if kind == 'supplement':
                    if not state.get('initial_filed') or state['routine_supplements'] >= 1:
                        raise ValueError('only one routine consolidated supplement per candidate')
                    state['routine_supplements'] += 1
                if kind == 'decisive':
                    text('decisive new evidence or inference and its effect', supplied.get('decisive_basis'))
                    state['closing'] = None
                issues = supplied.get('issues')
                if not isinstance(issues, list):
                    raise ValueError('issues must be a list; a researched empty filing is allowed')
                for issue in issues:
                    identifier = issue.get('id')
                    if not isinstance(identifier, str) or not _ID.fullmatch(identifier) or identifier in state['issues']:
                        raise ValueError('issue id must be new and simple')
                    item = {key: text('issue ' + key, issue.get(key))
                            for key in ('basis', 'location', 'claim', 'impact')}
                    state['issues'][identifier] = {**item, 'source': source, 'answer': None,
                                                  'ruling': None, 'reconsiderations': 0, 'revision': 1}
                state['initial_filed'] = True
            elif action == 'answer':
                issue = state['issues'][supplied['issue_id']]
                if issue['ruling'] is not None:
                    raise ValueError('already ruled issue must first be reopened')
                issue['answer'] = {'source': source, 'response': text('actual response', supplied.get('response'))}
            elif action == 'rule':
                reason = text('judicial reason', supplied.get('reason'))
                identifier = supplied.get('issue_id')
                if identifier is not None:
                    issue = state['issues'][identifier]
                    if issue['answer'] is None or issue['ruling'] is not None:
                        raise ValueError('rule on an answered unresolved issue')
                    outcome = supplied.get('outcome')
                    if outcome not in {'DISMISSED', 'IMMATERIAL', 'FIX_REQUIRED', 'FIXED'}:
                        raise ValueError('unknown issue disposition')
                    if outcome == 'FIXED':
                        text('actual repair and check', supplied.get('repair'))
                    issue['ruling'] = {'outcome': outcome, 'reason': reason, 'source': source,
                                       'repair': supplied.get('repair')}
                else:
                    if not state.get('initial_filed'):
                        raise ValueError('closing needs actual initial investigation and filing')
                    if any(not i['ruling'] or i['ruling']['outcome'] == 'FIX_REQUIRED' for i in state['issues'].values()):
                        raise ValueError('unresolved issues or actual repair remain')
                    outcome = supplied.get('outcome')
                    if outcome not in {'ACQUITTED', 'IMMATERIAL_ERROR'}:
                        raise ValueError('unknown closing outcome')
                    obligations = text('actual responsibility completion or residual effect', supplied.get('obligations'))
                    state['closing'] = {'outcome': outcome, 'reason': reason, 'source': source,
                                        'obligations': obligations}
            elif action == 'reopen':
                issue = state['issues'][supplied['issue_id']]
                if issue['ruling'] is None:
                    raise ValueError('issue is already open')
                decisive = supplied.get('decisive_basis')
                if decisive:
                    text('decisive evidence OR inference', decisive)
                else:
                    if issue['reconsiderations'] >= 1:
                        raise ValueError('only one routine reconsideration per decision')
                    issue['reconsiderations'] += 1
                state['history'].append({'action': action, 'issue_id': supplied['issue_id'],
                                         'prior': deepcopy(issue), 'source': source, 'decisive_basis': decisive})
                issue.update(answer=None, ruling=None, revision=issue['revision'] + 1)
                state['closing'] = None
            elif action == 'rebind':
                selected, binding = _binding(root, supplied.get('return_input', state['return_input']))
                reason = text('actual change and impact', supplied.get('reason'))
                affected = supplied.get('affected_issues', [])
                if not isinstance(affected, list) or set(affected) - set(state['issues']):
                    raise ValueError('affected_issues must select actual issues')
                equivalent = supplied.get('equivalent') is True
                scope_changed = _scope(root, lifecycle) != state['scope']
                if equivalent and (affected or scope_changed):
                    raise ValueError('equivalent presentation cannot waive changed requirements or affected issues')
                state['history'].append({'action': action, 'prior_binding': state['binding'],
                                         'prior_scope': state['scope'], 'source': source, 'reason': reason,
                                         'equivalent': equivalent, 'affected_issues': affected})
                state.update(return_input=selected, binding=binding, scope=_scope(root, lifecycle))
                if not equivalent:
                    state['closing'] = None
                    if scope_changed:
                        state['initial_filed'] = False
                        affected = list(state['issues'])
                    for identifier in affected:
                        issue = state['issues'][identifier]
                        issue.update(answer=None, ruling=None, reconsiderations=0, revision=issue['revision'] + 1)
                    state['candidate_revision'] += 1
                    state['routine_supplements'] = 0
        _save(root, state)
    return status(root)


def status(root: Path, *, expected_return=None) -> dict:
    from .codex_court import required as review_required
    root, metadata, lifecycle = _context(root)
    required = review_required(root)
    result = {'format': FORMAT, 'required': required, 'can_close': not required,
              'status': 'NOT_REQUIRED' if not required else 'MISSING', 'issues': [],
              'semantic_certification': False}
    if not _path(root).is_file():
        return result
    state = _read(root, metadata)
    result.update(participants=state['participants'], candidate_revision=state['candidate_revision'],
                  issue_ids=list(state['issues']), closing=state['closing'])
    try:
        _current(root, state, lifecycle)
        if expected_return is not None and dict(expected_return) != state['binding']:
            raise ValueError('selected return differs from the reviewed result/files')
        result['status'] = 'CLOSED' if state['closing'] else 'OPEN'
        result['can_close'] = not required or bool(state['closing'])
    except (OSError, ValueError, KeyError, TypeError) as error:
        result.update(status='STALE', issues=[str(error)], can_close=not required)
    return result


def require_delivery(root: Path, files):
    current = status(root)
    if not current['required']:
        return
    if not current['can_close']:
        raise ValueError('C=1 needs a current issue-review judgment before sending final files')
    root, metadata, _ = _context(root)
    state = _read(root, metadata)
    from .codex_court import _ref
    for item in files:
        path = Path(item).absolute()
        if state['binding']['files'].get(str(path)) != _ref(path):
            raise ValueError('send file is outside the current reviewed final products')
