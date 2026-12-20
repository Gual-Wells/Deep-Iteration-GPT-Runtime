"""Compile source-bound DIGR task estimates into execution requirements."""
from __future__ import annotations

from collections.abc import Mapping
from copy import deepcopy
from hashlib import sha256
import re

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


# These are signals from the commission, not evidence that any work was done.
_SIGNALS = {
    'D': r'强替代|竞争路线|反例|另.{0,3}方案|对照方案|备选路线|比较方案|挑战主线|alternatives?|counterexample|competing',
    'V': r'跨[领学]域|跨学科|异质|迁移机制|旁域|跨界|cross[- ]domain|interdisciplinary|heterogeneous',
    'S': r'核查|查证|溯源|来源|原始材料|史料|原件证据|一手|考证|verify|primary sources?|audit',
    'F': r'社区项目|开源|社区采用|落地项目|实际采用|同类项目|github|open[- ]source|community projects?',
    'R': r'独立复核|复盘|重研|推翻|多轮|重新评估|重新独立|reassess|revisit|re-evaluate|postmortem',
}
_RESEARCH = r'研究|大规模|调研|重构|全面复核|深入分析|research|systematic review'
_LIMITED = r'只(?:需|做|给|改|翻译|调整|校对)|仅(?:做|改|翻译|调整|校对)|翻译以下|translate only|typos? only'


def opportunities(root, metadata, life):
    """Review the original commission and substantive correction independently of the proposed plan."""
    from .codex_lifecycle import content_message
    from .codex_profile import classify_invocation
    from .codex_modes import sixth_generation
    if sixth_generation(metadata['P_run']):
        from .codex_research import opportunities as commission
        return commission(metadata, life)
    original = (root / 'REQUEST.txt').read_bytes().decode('utf-8-sig')
    sources = [('commission', original)]
    message = content_message(life)
    if message['id']:
        sources.append(('correction', message['source']['text']))
    findings, inputs = {}, []
    broad = False
    for origin, raw in sources:
        body = classify_invocation(raw, p_run=metadata['P_run']).get('task') or raw
        inputs.append({'origin': origin, 'sha256': sha256(raw.encode()).hexdigest()})
        if re.search(_LIMITED, body[:36], re.I) and not re.search(r'深入研究|系统研究|调研|大规模', body[:36]):
            continue
        broad |= bool(re.search(_RESEARCH, body, re.I))
        for axis, pattern in _SIGNALS.items():
            if match := re.search(pattern, body, re.I):
                findings[axis] = {'origin': origin, 'quote': match[0], 'offset': match.start()}
    scope = 'research' if broad or len(findings) >= 3 else 'focused' if findings else 'direct'
    expected = list(AXES) if scope == 'research' else ['N', *findings]
    return {'scope': scope, 'inputs': inputs, 'signals': findings, 'review': expected,
            'reference': reference(metadata['parameter_selection']['preset']),
            'source_explicit': metadata['parameter_selection'].get('explicit_parameters', {}),
            'basis': 'Lexical opportunity review. Main supplies actual work or source-specific exceptions.'}


def derive(*, preset: str, assessment: Mapping, explicit: Mapping, fixed: Mapping,
           exclusions: Mapping, soft_target=None, review=None) -> dict:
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
    if review is not None:
        scope = max((scope, review['scope']), key=SCOPES.index)
        required = AXES if scope == 'research' else review['review']
        missing = [k for k in required if not axes[k]['work'] and k not in exclusions and
                   (k not in explicit if k != 'S' else 'n' not in explicit.get('S', {}))]
        if missing:
            raise ValueError('Review opportunities in the actual task or supply source-bound exclusions: '
                             + ', '.join(missing))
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
    if review is not None and reviewed_source:
        s_count = {'direct': 1, 'focused': (baseline['S']['n'] + 1) // 2,
                   'research': baseline['S']['n']}[scope]
    s_rework = (min(s_count, baseline['S']['r']) if scope == 'research' else 0)
    source = {'n': s_count, 'r': s_rework, 't': 0, 'b': 0}
    source.update(s_explicit)
    if review is not None and not source['n'] and 'r' not in s_explicit:
        source['r'] = 0
    if review is not None and source['r'] and not source['n']:
        raise ValueError('A source rework needs a positive S.n target on the same face')
    if scope == 'research' and not source['n'] and 'n' not in s_explicit and 'S' not in exclusions:
        raise ValueError('research needs substantive S work or a source-bound exclusion')
    if (source['n'] or source['r']) and not reviewed_source:
        raise ValueError('Plan the actual source questions behind positive S')
    parameters['S'] = source

    mode = fixed['L']
    codex_estimate = 60 * (parameters['N'] * 2 + parameters['R'] * 4 + source['n'] * 3 * (len(reviewed_source) if review else 1) + parameters['F'] * 3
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
    roles = ROLES.copy()
    if review is not None:
        if mode == '1.4':
            roles.update(D='challenge (same-context unless verified)', V='research (same-context unless verified)',
                         C='review (same-context unless verified)')
        roles.update(T='visit recorder', X='delivery operator', L='bound host', observer='public Main actions only')
    return {'preset': preset, 'scope': scope, 'assessed_scope': suggested_scope,
            'reason': rationale, 'reference': baseline,
            'parameters': parameters, 'assessment': axes, 'exclusions': dict(exclusions),
            'explicit': explicit_fields, 'roles': roles,
            **({'opportunities': review, 'source_faces': reviewed_source} if review is not None else {}),
            'time_basis': ('HARD_MINIMA_ONLY' if mode == '1.4' else 'TASK_WORK_ESTIMATE_AND_EXPLICIT_MINIMA')}


def line_parameters(plan: Mapping) -> dict:
    return {key: value for key, value in plan['parameters'].items() if key in _LINE_FIELDS}
