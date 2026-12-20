"""L4 investment and decision support. Only user counts are quotas."""
from __future__ import annotations

from collections.abc import Mapping
from hashlib import sha256

from .codex_plan import AXES, ROLES, SCOPES, reference
from .validation import require_nonempty_text as text

# Profiles describe different opportunities, not labels inferred from words.
# 3 leads, 2 develops, 1 scouts. Main can choose any priority on any axis.
PROFILES = {
    #              N  R  D  V  S  F
    'discovery': (2, 2, 3, 3, 3, 2),
    'diagnosis': (2, 3, 3, 1, 3, 2),
    'construction': (3, 2, 2, 1, 2, 3),
    'argument': (2, 3, 3, 2, 3, 1),
    'creation': (3, 2, 2, 3, 1, 2),
}
PRIORITIES = ('off', 'scout', 'develop', 'lead')
PROMPTS = dict(N='哪项推进会改变交付物？', R='哪条前提变化会推翻整个方案？',
               D='另一个问题表述能否消掉最困难的一步？', V='让陌生领域自行提出问题，保留意外发现。',
               S='哪一项原件或冲突证据会改变决定？', F='寻找可借用的构造、失败案例、弃案和新实现。')


def opportunities(metadata, life):
    from .codex_lifecycle import content_message
    msg = content_message(life)
    history = life.get('work_inputs') or [msg]
    prefs = metadata['parameter_selection']
    tier = life.get('research_preset', prefs['preset'])
    return {'method': 'commission-and-decisions', 'preset': tier, 'reference': reference(tier),
            'inputs': [{'id': m['id'], 'text': m['source']['text'],
                        'sha256': sha256(m['source']['text'].encode()).hexdigest()} for m in history],
            'current': msg['id'], 'questions': PROMPTS.copy(),
            'soft_target': life.get('research_target', prefs.get('soft_time_target')),
            'source_policy': life.get('source_policy', 'auto'),
            'profiles': {p: dict(zip(AXES, map(PRIORITIES.__getitem__, weights))) for p, weights in PROFILES.items()},
            'independent_opening': 'native' if life.get('claude_policy', {}).get('council_disabled')
                                   else 'council-or-native',
            'source_explicit': prefs['explicit_overrides']}


def _amount(level, base, work):
    if level == 0:
        return 0
    amount = (0, max(1, (base + 2) // 3), base, (3 * base + 1) // 2)[level]
    return max(len(work), amount)


def derive(assessment, explicit, fixed, review, exclusions):
    if not isinstance(assessment, Mapping):
        raise ValueError('Explain the actual deliverable and the decision at stake')
    scope = assessment.get('scope', 'research')
    if scope not in SCOPES:
        raise ValueError('Choose direct, focused or research')
    reason = text('basis for the scope', assessment.get('reason'))
    profile = assessment.get('profile', 'discovery')
    if profile not in PROFILES:
        raise ValueError('Unknown research profile')
    boundary = assessment.get('boundary')
    question = {}
    if scope == 'direct':
        # Direct is an opt-in for a bounded change, including in Max. No lexical
        # classifier can establish that a quote actually limits a commission.
        if not isinstance(boundary, Mapping):
            raise ValueError('A direct edit needs its actual boundary quote and observable result')
        quote = text('scope quote', boundary.get('quote'))
        if quote not in review['inputs'][-1]['text']:
            raise ValueError('Use the current user wording for the boundary quote')
        question = {'quote': quote, 'result': text('observable result', boundary.get('result'))}
    else:
        for key in ('question', 'alternative', 'discriminator'):
            question[key] = text(key, assessment.get(key))
        if len(set(question.values())) != len(question):
            raise ValueError('Distinguish the open question, competing answer and discriminating evidence')
    tier = review['preset']
    base = review['reference']
    supplied = assessment.get('axes', {})
    if not isinstance(supplied, Mapping) or set(supplied) - set(AXES):
        raise ValueError('Use N/R/D/V/S/F for work priorities')
    levels = dict(zip(AXES, PROFILES[profile]))
    axes, amounts, hard = {}, {}, {}
    for k in AXES:
        entry = supplied.get(k, {})
        if not isinstance(entry, Mapping) or not isinstance(entry.get('work', []), list):
            raise ValueError('Supply a question list for ' + k)
        work = [text(k, w) for w in entry.get('work', [])]
        if len(set(w.casefold() for w in work)) != len(work):
            raise ValueError('Repeated work on ' + k)
        level = levels[k]
        if scope == 'direct':
            level = int(bool(work) or k == 'N')
        if scope == 'focused':
            level = max(1, level - 1)
        if 'priority' in entry:
            level = PRIORITIES.index(entry['priority'])
        if k in exclusions:
            level = 0
        forced = explicit.get(k) if k != 'S' else explicit.get('S', {}).get('n')
        if k == 'S' and (explicit.get('S', {}).get('r') or explicit.get('S', {}).get('t')):
            level = max(1, level)
        if not level and scope != 'direct' and forced is None and k not in exclusions:
            text('why the question does not arise for ' + k, entry.get('reason'))
        if forced is not None and forced > 0:
            level = max(1, level)
        if forced == 0:
            level = 0
        if level and not work and k == 'S':
            work = [question.get('question', question.get('result'))]
        axes[k] = {'priority': PRIORITIES[level], 'work': work if level else [],
                   'reason': entry.get('reason') or (reason if scope == 'direct' else PROMPTS[k])}
        if k == 'S':
            continue
        if forced is not None:
            hard[k] = forced
        amounts[k] = forced if forced is not None else (
            max(1, len(work)) if level and scope == 'direct' else _amount(level, base[k], work))
    spec = explicit.get('S', {})
    faces = axes['S']['work']
    if len(faces) != len(set(faces)):
        raise ValueError('Use distinct source questions')
    if not faces and (spec.get('r') or spec.get('n') or spec.get('t')):
        raise ValueError('Source rework requires an active source question')
    # Minimum n/r per source only when explicitly supplied. Unequal attention
    # within a single task is intentional.
    priorities = supplied.get('S', {}).get('priorities', {})
    if not isinstance(priorities, Mapping) or set(priorities) - set(faces):
        raise ValueError('Source priority must name a planned question')
    by_face = {}
    for face in faces:
        weight = PRIORITIES.index(priorities.get(face, axes['S']['priority']))
        if not weight:
            raise ValueError('Remove inactive source questions from the work list')
        by_face[face] = {'n': spec.get('n', _amount(weight, base['S']['n'], [])),
                         'r': spec.get('r', base['S']['r'] if weight > 1 else 0)}
    source = {k: max((f[k] for f in by_face.values()), default=0) for k in ('n', 'r')}
    source.update(t=0, b=0)
    source.update(spec)
    hard['S'] = dict(spec)
    amounts.update(S=source, T=explicit.get('T', 0), B=explicit.get('B', 0),
                   L=4, X=fixed['X'], M=fixed['M'])
    if amounts['B'] and 'T' not in explicit or source['b'] and 't' not in spec:
        raise ValueError('Hard clocks need an explicit duration')
    for key, name in (('C', 'review_risk'), ('U', 'intent_ambiguity')):
        finding = assessment.get(name)
        if finding is not None:
            text(name, finding)
        amounts[key] = fixed.get(key, int(bool(finding)))
        axes[key] = {'reason': finding or ('用户指定' if key in fixed else '未提出额外复审问题'),
                     'work': [finding] if finding else []}
    if scope == 'research' and not any(amounts[k] for k in ('D', 'V', 'F')) and not faces:
        if not all(k in hard for k in ('D', 'V', 'F')) or 'n' not in spec:
            raise ValueError('Name an actual avenue of inquiry or establish a bounded task')
    return {'preset': tier, 'scope': scope, 'profile': profile, 'reason': reason,
            'decision': question, 'parameters': amounts, 'reference': base, 'assessment': axes,
            'source_faces': faces, 'source_targets': by_face, 'minima': hard,
            'explicit': sorted(set(explicit) | (set(fixed) & {'C', 'U'})),
            'recommendations': {
                'M': 2 if scope == 'research' and profile in ('creation','discovery') and tier in ('More','Max') else 1,
                'U': int(scope == 'research' or bool(amounts['U'])),
                'C': int((scope == 'research' and tier in ('More','Max')) or bool(amounts['C']))},
            'time_basis': 'EXPLICIT_ONLY', 'soft_target': review.get('soft_target'), 'roles': dict(ROLES, editor='presentation suggestions only'),
            'exclusions': exclusions, 'opportunities': review,
            'challenge': scope == 'research', 'comparison': scope != 'direct'}


def summary(plan, jobs, selection):
    p = plan['parameters']
    def show(k):
        estimated = k in AXES and k not in plan['explicit']
        return k + ('≈' if estimated else '=') + str(p[k])
    labels = {'direct': '明确交付', 'focused': '聚焦比较', 'research': '开放研究'}
    src = '、'.join(f"{k} {v['n']}/{v['r']}" for k, v in plan['source_targets'].items()) or '无'
    policy = plan.get('authorization', selection)['collaboration']
    models = policy.get('content_model_ceilings_usd') or {}
    first = '关闭' if policy.get('council_disabled') else '可用，上限 $0.25'
    start = plan['decision'].get('question', plan['decision'].get('result'))
    scope = '、'.join(jobs) or '未派外部协作'
    recommendations = '、'.join(k + str(v) for k,v in plan['recommendations'].items()
                                if p[k] < v and k not in plan['explicit'])
    notice = (' 另建议考虑 ' + recommendations + '，尚未启用。') if recommendations else ''
    if plan.get('soft_target') and p['B']:
        notice += f" 另有软目标 {plan['soft_target']}。"
    if 'origins' in plan:
        actors = '、'.join(plan['duties']) or '按本次交付范围组织'
        explicit = '、'.join(plan['explicit']) or '无'
        clock = f"T={p['T']} B={p['B']} t={p['S']['t']} b={p['S']['b']}"
        limit = plan.get('independence_limit', {}).get('reason')
        details = '；'.join(k + ' ' + v['reason'] for k, v in plan['omissions'].items())
        return (f"当前委托 {plan['preset']} · {labels[plan['scope']]}。{start}\n{plan['reason']}\n"
                + '  '.join(show(k) for k in ('N','R','D','V','F','M','U','C','X','L'))
                + f"\nS {src}。{clock}。用户指定 {explicit}，其余由 Main 推导。实际需处理 {actors}。"
                + f"\n第一层{first}，第二层额度 {models or '未启用'}。当前安排 {scope}。{plan['collaboration_reason']}"
                + (' 当前受限 ' + limit if limit else '') + (' 省略依据 ' + details if details else ''))
    return (f"当前委托 {plan['preset']} · {labels[plan['scope']]}。{start}\n{plan['reason']}\n"
            + '  '.join(show(k) for k in ('N','R','D','V','F','M','U','C','X','L'))
            + f"\nS 各问题的推进/重研估计为 {src}。T={p['T']} B={p['B']} t={p['S']['t']} b={p['S']['b']}。"
            + f"硬参数 {plan['explicit']}。其余数量可随发现调整。\n第一层{first}，第二层额度 {models or '未授权'}。"
            + f"当前安排 {scope}。独立意见 {plan['opening']}。{plan.get('independence_limit', {}).get('reason','')}{plan['collaboration_reason']}{notice}")

def opening(plan, jobs, supplied, selection):
    """Present an uncommitted question to a fresh worker or the authorized council."""
    if not plan['challenge']:
        return 'optional'
    if any(j['purpose'] == 'research' for j in jobs.values()):
        return 'external'
    if supplied.get('independence_limit') is not None:
        limit = supplied['independence_limit']
        if not isinstance(limit, Mapping) or limit.get('source') not in ('host', 'user', 'unavailable'):
            raise ValueError('Identify the actual host restriction, user boundary or unavailable channel')
        plan['independence_limit'] = {'source': limit['source'], 'reason': text('actual constraint', limit.get('reason'))}
        return 'local-counterexample'
    if not plan['parameters']['D'] and not plan['parameters']['V']:
        return 'local-counterexample'
    return 'independent'


def _dependencies(state, line):
    """Include substantive decisions. Merely starting work and pending returns do not replace a draft."""
    return {k: v for k, v in state['units'].items()
            if v['line'] == line and v.get('effect') and not v.get('abandoned')}, {
        k: v['disposition'] for k, v in state['collaborations'].items()
        if v.get('line') in (None, line) and v['purpose'] != 'editor' and v['disposition']}


def challengers(state, line):
    units, opinions = _dependencies(state, line)
    return [k for k, u in units.items() if u['kind'] in ('D', 'V') and u.get('host_dispatch')
            and u['observations'] and all(o.get('host_return') for o in u['observations'])] + [
        'external/' + k for k, v in opinions.items() if v['outcome'] in ('adopted', 'declined')]


def decide(root, state, supplied):
    from .codex_decision import digest
    from .codex_live import add_stage
    line = supplied.get('line')
    if line not in state['routes'] or supplied.get('actor') != state['routes'][line]['actor']:
        raise ValueError('Only the assigned Main can integrate a result')
    outcome = {k: text(k, supplied.get(k)) for k in ('finding', 'effect')}
    if outcome['finding'] == outcome['effect']:
        raise ValueError('Separate the finding from the resulting decision')
    sources = challengers(state, line)
    if state['plan']['challenge']:
        if not sources and state['plan']['opening'] != 'local-counterexample':
            raise ValueError('Obtain and address the independent challenge before deciding')
        outcome['challenge'] = text('strongest counterargument', supplied.get('challenge'))
        if len(set(outcome.values())) < 3:
            raise ValueError('Explain how the counterargument bears on this result')
    outcome['sources'] = sources
    outcome['basis'] = digest(_dependencies(state, line))
    outcome['revision'] = state['decisions'].get(line, {}).get('revision', 0) + 1
    state['decisions'][line] = outcome
    add_stage(state, kind='ARBITRATION', unit=line, stage='HANDLED', actor=supplied['actor'],
              text=outcome['finding'] + '\n' + outcome.get('challenge', '') + '\n' + outcome['effect'],
              source_ref='governance/current.json', main_action=True, line=line)


def remaining(state, line, package):
    from .codex_decision import digest
    issues = []
    if not state['plan']['comparison']:
        return issues
    decision = state['decisions'].get(line)
    if not decision or decision['basis'] != digest(_dependencies(state, line)):
        issues.append(line + ' compare the actual alternatives and apply the current finding via governance decide')
    if state['plan']['challenge'] and not challengers(state, line) and state['plan']['opening'] != 'local-counterexample':
        issues.append(line + ' needs a real independent return and Main response')
    return issues


def next_work(state):
    plan = state['plan']
    result = {}
    for line in state['routes']:
        todo = remaining(state, line, {})
        work = [k for k, v in state['units'].items() if v['line'] == line and
                v['effect'] is None and not v.get('abandoned')]
        result[line] = {'question': plan['decision'], 'opening': plan['opening'],
                        'open_returns': work, 'available': challengers(state, line),
                        'next': ('handle-return' if work else 'independent-challenge' if len(todo) > 1
                                 else 'compare' if todo else 'apply-to-candidate')}
    return result
