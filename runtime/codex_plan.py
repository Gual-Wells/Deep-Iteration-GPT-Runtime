"""Compile source-bound DIGR task estimates into execution requirements."""
from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy

from .duration import parse_canonical_duration_seconds
from .validation import require_nonempty_text as text


AXES = ('N', 'R', 'D', 'V', 'S', 'F')
SCOPES = ('direct', 'focused', 'research')
ROLES = {'N': 'Main', 'R': 'Main', 'S': 'Main', 'F': 'Main', 'U': 'Main', 'M': 'Main',
         'D': 'independent challenger', 'V': 'independent research worker',
         'external': 'collaboration coordinator', 'T': 'visit recorder',
         'C': 'independent review', 'X': 'delivery operator', 'L': 'host dispatcher'}
_LINE_FIELDS = {'N', 'R', 'D', 'V', 'T', 'B', 'S', 'L'}


def reference(preset: str) -> dict:
    from .codex_presets import PRESETS
    baseline = deepcopy(PRESETS[preset])
    index = tuple(PRESETS).index(preset)
    baseline.update(L=4, U=0, C=0, B=0, T=0)
    baseline['D'] = max(1, index + 1, baseline['D'])
    baseline['V'] = max(1, index + 1, baseline['V'])
    baseline['F'] = max(1, baseline['F'])
    baseline['S'] = {'n': (1, 2, 3, 4, 6)[index], 'r': (0, 1, 1, 2, 3)[index], 'b': 0, 't': 0}
    return baseline


def seconds(value: object) -> float:
    return float(value) if type(value) in (int, float) else parse_canonical_duration_seconds(value)


def check_chat_time(parameters: Mapping, soft_target=None) -> None:
    if parameters.get('L') != '1.4':
        return
    source = parameters.get('S', {})
    if (soft_target is not None or (seconds(parameters.get('T', 0)) > 0 and parameters.get('B', 0) != 1)
            or (seconds(source.get('t', 0)) > 0 and source.get('b', 0) != 1)):
        raise ValueError('L1.4 has no soft time target; use an explicit hard minimum (min, B=1, or S.b=1)')


def _basis(assessed: Mapping, key: str) -> dict:
    item = assessed.get(key)
    if not isinstance(item, Mapping) or not isinstance(item.get('work'), list):
        raise ValueError(f'{key} needs an assessment with a real reason and a list of concrete work')
    work = [text(key + ' work', value) for value in item['work']]
    if len({value.casefold() for value in work}) != len(work):
        raise ValueError(f'{key} assessment repeats the same work')
    return {'reason': text(key + ' reason', item.get('reason')), 'work': work}


def derive(*, preset: str, assessment: Mapping, explicit: Mapping, fixed: Mapping,
           exclusions: Mapping, soft_target=None) -> dict:
    """Use real work opportunities and tier references, keeping authority upstream.

    `fixed` contains source-bound mode, delivery, Main count, and any actual
    C/U choice. Exclusions already carry evidence checked by the caller.
    """
    if not isinstance(assessment, Mapping) or not isinstance(assessment.get('axes'), Mapping):
        raise ValueError('Supply the task assessment and axis-specific work')
    scope = assessment.get('scope')
    if scope not in SCOPES:
        raise ValueError('Task scope must be direct, focused or research')
    rationale = text('scope rationale', assessment.get('reason'))
    baseline = reference(preset)
    axes = {key: _basis(assessment['axes'], key) for key in AXES}
    suggested_scope = scope
    if all(axes[key]['work'] for key in ('D', 'V', 'S', 'F')):
        scope = 'research'
    parameters = {}
    # A list names actual work families. The tier determines the depth pursued
    # within those families. Direct tasks use the observed scope itself.
    def count(key, ref):
        work = axes[key]['work']
        if not work:
            return 0
        depth = ref if scope == 'research' else (ref + 1) // 2 if scope == 'focused' else 0
        return max(len(work), depth)

    for key in ('N', 'R', 'D', 'V', 'F'):
        selected = explicit.get(key)
        parameters[key] = selected if key in explicit else count(key, baseline[key])
        if not parameters[key] and key not in explicit and key not in exclusions and (
                key == 'N' or scope == 'research' and key in {'D', 'V', 'F'}):
            raise ValueError(f'{scope} needs substantive {key} work or a source-bound exclusion')
        if parameters[key] and not axes[key]['work']:
            raise ValueError(f'Plan the concrete work behind positive {key}')

    s_explicit = explicit.get('S', {})
    reviewed_source = axes['S']['work']
    s_count = count('S', baseline['S']['n'])
    s_rework = (min(s_count, baseline['S']['r']) if scope == 'research' else 0)
    source = {'n': s_count, 'r': s_rework, 't': 0, 'b': 0}
    source.update(s_explicit)
    if scope == 'research' and not source['n'] and 'n' not in s_explicit and 'S' not in exclusions:
        raise ValueError('research needs substantive S work or a source-bound exclusion')
    if (source['n'] or source['r']) and not reviewed_source:
        raise ValueError('Plan the actual source questions behind positive S')
    parameters['S'] = source

    mode = fixed['L']
    codex_estimate = 60 * (parameters['N'] * 2 + parameters['R'] * 4 + source['n'] * 3 + parameters['F'] * 3
                           + max(parameters['D'], parameters['V']) * 5)
    parameters.update(T=explicit.get('T', soft_target if soft_target is not None else (0 if mode == '1.4' else codex_estimate)),
                      B=explicit.get('B', 0), L=mode, M=fixed['M'], X=fixed['X'])
    for key, purpose in (('U', 'intent_ambiguity'), ('C', 'review_risk')):
        finding = assessment.get(purpose)
        if finding is not None:
            finding = text(purpose, finding)
        parameters[key] = fixed[key] if key in fixed else int(finding is not None)
        axes[key] = {'reason': finding or ('Source-bound user choice' if key in fixed else 'No material issue recorded'),
                     'work': [finding] if finding else []}
    check_chat_time(parameters, soft_target)
    explicit_fields = sorted(set(explicit) | (set(fixed) & {'C', 'U'}))
    return {'preset': preset, 'scope': scope, 'assessed_scope': suggested_scope,
            'reason': rationale, 'reference': baseline,
            'parameters': parameters, 'assessment': axes, 'exclusions': dict(exclusions),
            'explicit': explicit_fields, 'roles': ROLES.copy(),
            'time_basis': ('HARD_MINIMA_ONLY' if mode == '1.4' else 'TASK_WORK_ESTIMATE_AND_EXPLICIT_MINIMA')}


def line_parameters(plan: Mapping) -> dict:
    return {key: value for key, value in plan['parameters'].items() if key in _LINE_FIELDS}
