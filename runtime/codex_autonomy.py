"""DIGR 6.1. A real execution commission delegates task choices to Main.

The stored user selection is never overwritten by Main's derived settings.
Every consumer sees the same plan while that selection is current.
"""
from __future__ import annotations

from copy import deepcopy
import math
from typing import Mapping

from .codex_collaboration import (CONTENT_MODEL_PARAMETERS, CONTENT_MODEL_DEFAULT_CEILING_USD,
                                  content_model_parameter)
from .codex_plan import AXES, reference, seconds
from .codex_research import PROFILES, PRIORITIES, derive, opening
from .validation import require_nonempty_text as text


def _map(obj, name):
    if not isinstance(obj, Mapping):
        raise ValueError(name + ' must be an object')
    return dict(obj)


def _override(user, values):
    """Merge partial nested declarations without permitting a plan to erase a user field."""
    result = deepcopy(dict(user))
    for key, value in values.items():
        if key == 'S':
            result[key] = _override(user.get(key, {}), _map(value, key))
        elif key in user and (type(user[key]) != type(value) or user[key] != value):
            raise ValueError('Main choice conflicts with the user setting ' + key)
        else:
            result[key] = value
    return result


def _scope_basis(review, assessment, key):
    item = _map(assessment.get('omit', {}).get(key), 'Task-specific omission for ' + key)
    quote = text('actual scope quote', item.get('quote'))
    if not any(quote in entry['text'] for entry in review['inputs']):
        raise ValueError('Ground omission in the actual task: ' + key)
    return {'quote': quote, 'reason': text('why the task does not need ' + key, item.get('reason'))}


def _clock(assessment, declared, values):
    """Main can work from a measured or estimated work schedule, in seconds."""
    timing = _map(assessment.get('timing', {}), 'timing')
    if not timing:
        return
    if set(timing) - {'work', 'source', 'reason'}:
        raise ValueError('Use work, source and reason for the time estimate')
    text('basis for the timing estimate', timing.get('reason'))
    work, source = (timing.get(k, 0) for k in ('work', 'source'))
    if any(type(n) not in (int, float) or n < 0 or not math.isfinite(n) for n in (work, source)):
        raise ValueError('Expected finite nonnegative seconds')
    if 'T' not in declared:
        values.setdefault('T', work + source)
    if source and 't' not in declared.get('S', {}) and declared.get('S', {}).get('n') != 0:
        values.setdefault('S', {}).setdefault('t', source)


def choose(assessment, explicit, fixed, review, exclusions, routes):
    """Infer demand before considering staff, connectivity, or wallet capacity."""
    a = deepcopy(_map(assessment, 'assessment'))
    review = deepcopy(review)
    tier = a.get('preset', review['preset'])
    if tier != review['preset']:
        if review.get('preset_explicit'):
            raise ValueError('Do not replace the selected user tier')
        review.update(preset=tier, reference=reference(tier))
    scope = a.get('scope', 'research')
    settings = deepcopy(_map(a.get('parameters', {}), 'Main parameters'))
    if set(settings) - set('NRTBSDVLMXFCU'):
        raise ValueError('Unknown Main parameter')
    if 'S' in settings:
        sub = _map(settings['S'], 'S')
        if set(sub) - set('ntrb'):
            raise ValueError('Unexpected S field')
    _clock(a, explicit, settings)
    requested = dict(explicit)
    requested.update({k: fixed[k] for k in ('C', 'U', 'X') if k in fixed})
    settings = _override(requested, settings)
    if settings.get('L', 4) != 4 or type(settings.get('L', 4)) is not int:
        raise ValueError('Only L4 is available')
    if type(settings.get('M', 1)) is not int or settings.get('M', len(routes)) != len(routes):
        raise ValueError('M requires one actual complete production route per candidate')
    for k in ('X', 'C', 'U', 'B'):
        if k in settings and (type(settings[k]) is not int or settings[k] not in (0, 1)):
            raise ValueError(k + ' must be binary')
    for k in ('N','R','D','V','F'):
        if k in settings and (type(settings[k]) is not int or settings[k] < 0):
            raise ValueError(k + ' must be a nonnegative integer')
    for k in ('n','r','b'):
        n = settings.get('S', {}).get(k, 0)
        if type(n) is not int or n < 0 or (k == 'b' and n > 1):
            raise ValueError('Invalid S.' + k)
    axes = _map(a.get('axes', {}), 'axes')
    profiles = a.get('profiles', [])
    if not isinstance(profiles, list) or any(p not in PROFILES for p in profiles):
        raise ValueError('Use actual research profiles')
    profiles = list(dict.fromkeys([a.get('profile', 'discovery'), *profiles]))
    if profiles[0] not in PROFILES:
        raise ValueError('Unknown research profile')
    if scope != 'direct':
        for i, key in enumerate(AXES):
            entry = _map(axes.get(key, {}), key)
            level = max(PROFILES[profile][i] for profile in profiles)
            if scope == 'research' and key in ('D', 'V'):
                level = max(level, 2)
            if scope == 'focused':
                level = max(1, level - 1)
            entry.setdefault('priority', PRIORITIES[level])
            axes[key] = entry
    a['axes'] = axes
    controls = dict(fixed, M=len(routes), X=settings.get('X', int(bool(a.get('delivery_need')))))
    for k, field, default in (('C', 'review_risk', '核对最强替代及结论能否支持实际决策'),
                              ('U', 'intent_ambiguity', '核对用户目的、主线假设与实际交付边界')):
        if k in settings:
            controls[k] = settings[k]
        if controls.get(k) == 0:
            a.pop(field, None)
        elif (scope == 'research' or controls.get(k)) and not a.get(field):
            a[field] = default
    counts = {k: v for k, v in settings.items() if k not in {'X','C','U'}}
    plan = derive(a, counts, controls, review, exclusions)
    p = plan['parameters']
    omitted = {}
    if not isinstance(a.get('omit', {}), Mapping):
        raise ValueError('Use an omission basis per parameter')
    if scope != 'direct':
        for key in (*AXES, 'C', 'U'):
            if key in requested and (key != 'S' or 'n' in requested['S']):
                continue
            off = p[key] == 0 if key != 'S' else not plan['source_faces']
            if off and (key in AXES or scope == 'research'):
                omitted[key] = _scope_basis(review, a, key)
    for key in ('C','U'):
        if key in settings and key not in requested and not p[key]:
            plan['assessment'][key]['reason'] = omitted.get(key, {}).get('reason', plan['reason'])
    if (p['B'] and seconds(p['T']) <= 0) or (p['S']['b'] and seconds(p['S']['t']) <= 0):
        raise ValueError('A hard clock needs a positive duration')
    if p['X'] and 'X' not in requested:
        text('need for delivery to the registered self mailbox', a.get('delivery_need'))
    minima = {k: explicit[k] for k in ('N','R','D','V','F') if k in explicit}
    minima['S'] = dict(explicit.get('S', {}))
    # A substantive, independent answer on EACH selected axis. The number of
    # estimated investigations never becomes an invented user quota.
    duties = [k for k in ('D','V') if p[k] > 0]
    if scope == 'research':
        duties += [k for k in ('N','R','F') if p[k] > 0]
        if plan['source_faces']:
            duties.append('S')
    origins = {k: 'user' if k in requested else 'Main' for k in p if k != 'S'}
    origins.update({'S.'+k: 'user' if k in requested.get('S', {}) else 'Main' for k in p['S']})
    plan.update(profiles=profiles, origins=origins, omissions=omitted, duties=duties,
                explicit=sorted(k for k, v in origins.items() if v == 'user'),
                minima=minima, timing=a.get('timing', {}), time_basis='TASK_PLAN',
                recommendations={}, authorized_by='EXECUTING', schedule_reason=a.get('delivery_need'))
    return plan


def resources(plan, supplied, life, previous):
    """Only use actual scopes, the selected wallet and the registered self mailbox."""
    from .codex_delivery import resolve_policy
    from .codex_session import read_delivery_registry
    from .codex_collaboration import COUNCIL_ONLY
    old = life['claude_policy']
    choices = dict(old['content_model_ceilings_usd'])
    requested = _map(supplied.get('content_model_ceilings_usd', {}), 'content model limits')
    jobs = supplied.get('collaborations', [])
    if not isinstance(jobs, list) or not all(isinstance(job, Mapping) for job in jobs):
        raise ValueError('Declare actual collaboration scopes')
    content = set()
    for job in jobs:
        if job.get('layer') == 'CONTENT':
            name = content_model_parameter(text('actual content model', job.get('model')))
            if not name:
                raise ValueError('Unrecognized content model')
            content.add(name)
            if name not in choices:
                requested.setdefault(name, CONTENT_MODEL_DEFAULT_CEILING_USD)
    if requested and old['basis'] != 'INVOCATION_HEADER':
        raise ValueError('A user revocation takes priority over the plan')
    for name, cap in requested.items():
        if name not in CONTENT_MODEL_PARAMETERS or type(cap) not in (int, float) or not math.isfinite(cap) or cap < 0:
            raise ValueError('Unknown model or invalid resource ceiling')
        if name in choices and choices[name] != cap:
            raise ValueError('Respect the current model limit from the user')
        choices[name] = float(cap)
    council = supplied.get('council', not old['council_disabled'])
    if type(council) is not bool or council and old['council_disabled']:
        raise ValueError('An explicit 0 disables the first layer')
    if old.get('mode') == 'DENY' and (council or requested):
        if requested or supplied.get('council'):
            raise ValueError('The current user has withdrawn external collaboration')
        council = False
    if any(choices.get(name, 0) <= 0 for name in content):
        raise ValueError('A disabled model cannot take a content job')
    if not council and any(job.get('layer') == 'COUNCIL' for job in jobs):
        raise ValueError('The council is disabled for this plan')
    model = dict(mode='ALLOW' if any(choices.values()) else COUNCIL_ONLY,
                 council_disabled=not council, content_model_ceilings_usd=choices)
    if not requested:
        model['mode'] = old['mode']
    auth = {'collaboration': model, 'user_models': sorted(old['content_model_ceilings_usd']),
            'model_origins': {k: ('user' if k in old['content_model_ceilings_usd'] else 'Main')
                              for k in CONTENT_MODEL_PARAMETERS},
            'council_origin': 'user' if old['council_disabled'] else 'Main',
            'delegation': 'REQUESTED_FOR_SELECTED_ROLES', 'delivery': None}
    if plan['parameters']['X'] and not life['x_parameter_source']['input_explicit']:
        frozen = (previous or {}).get('registered_self')
        if frozen:
            auth['delivery'] = frozen
        else:
            registry, origin = read_delivery_registry()
            policy = resolve_policy({'mode':'external', 'target':'gmail', 'explicit':True}, registry)
            if policy['target_kind'] != 'self_mailbox':
                raise ValueError('Main may select only the registered self mailbox')
            auth['delivery'] = {'policy': policy, 'origin': origin}
    plan['authorization'] = auth


def project(value, plan, revision):
    """Transient view only. The original header and its limits remain on disk."""
    a = plan['authorization']
    result = dict(value, plan_revision=revision)
    result['claude_policy'] = dict(value['claude_policy'], **a['collaboration'],
                                   scope='Current task plan with explicit user limits. Check wallet and roles before sending.',
                                   model_origins=a['model_origins'], council_origin=a['council_origin'])
    for key, field in (('C','court_parameter_source'), ('U','u0_parameter_source'), ('X','x_parameter_source')):
        if not value[field]['input_explicit']:
            result[field] = dict(value[field], value=plan['parameters'][key], basis='CURRENT_TASK_PLAN')
    result['court_required'] = bool(plan['parameters']['C'])
    if a['delivery']:
        result.update(delivery_policy=a['delivery']['policy'], delivery_registry_origin=a['delivery']['origin'],
                      delivery_selection={'mode':'external', 'target':'gmail', 'explicit':True})
    return result


def choose_opening(plan, jobs, supplied, selection):
    if supplied.get('independence_limit') is not None:
        # Capture a resource problem without letting it erase a research role.
        opening(plan, {}, supplied, selection)
    if not plan['challenge']:
        return 'optional'
    if any(job['purpose']=='research' for job in jobs.values()):
        return 'external'
    if all(plan['minima'].get(k) == 0 for k in ('D','V')):
        return 'local-counterexample'
    if not any(k in plan['duties'] for k in ('D','V')):
        raise ValueError('Open research still needs a genuine challenge. Select D, V or an external researcher.')
    return 'independent'
