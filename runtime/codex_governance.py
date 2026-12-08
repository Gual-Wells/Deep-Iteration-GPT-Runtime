"""Versioned task planning and attributable execution for current DIGR tasks."""
from __future__ import annotations

from collections.abc import Mapping
from hashlib import sha256
from pathlib import Path
import re
from urllib.parse import urlsplit

from . import codex_plan
from .codex_lifecycle import load_lifecycle, require_active
from .codex_modes import governed_generation, hosted_live_generation
from .codex_session import _current_requirements, _governed_f_choice, _parameters, _read_json, _session, _write_json
from .validation import require_nonempty_text as text


FORMAT = 'digr-governed-execution-1'
_UNIT = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,95}\Z')
_KINDS = {'N', 'R', 'D', 'V', 'S.n', 'S.r', 'F'}


def _identifier(name: str, value) -> str:
    if not isinstance(value, str) or not _UNIT.fullmatch(value):
        raise ValueError(f'{name} must be a short literal identifier')
    return value


def _object(value, name: str) -> Mapping:
    if not isinstance(value, Mapping):
        raise ValueError(f'{name} must be an object')
    return value


def _folder(root: Path) -> Path:
    path = root / 'governance'
    if path.is_symlink() or getattr(path, 'is_junction', lambda: False)():
        raise ValueError('governed task state must remain inside its task')
    return path


def _state(root: Path, metadata: Mapping) -> dict | None:
    path = _folder(root) / 'current.json'
    if not path.exists():
        return None
    if path.is_symlink():
        raise ValueError('governed task state must not be redirected')
    state = _read_json(path)
    if (state.get('format') != FORMAT or state.get('P_run') != metadata['P_run']
            or state.get('task_uuid') != metadata['task_uuid']):
        raise ValueError('execution plan belongs to a different task or pin')
    return state


def _selection(root: Path, metadata: Mapping, life: Mapping) -> dict:
    policy = life.get('claude_policy', {})
    f = _read_json(root / 'task-parameters.json')
    return {'input': life['task_input_ref'], 'requirements': _current_requirements(root, metadata),
            'F': _governed_f_choice(f, life).get('value', f.get('explicit_parameters', {}).get('F')),
            'C': life.get('court_parameter_source'), 'U': life.get('u0_parameter_source'),
            'X': life.get('x_parameter_source'), 'delivery': life.get('delivery_policy'),
            'collaboration': {key: policy.get(key) for key in ('mode', 'council_disabled', 'content_model_ceilings_usd')}}


def _evidence(root: Path, path) -> dict:
    candidate = Path(text('actual evidence file', path))
    candidate = candidate if candidate.is_absolute() else root / candidate
    if '..' in candidate.parts or not candidate.is_relative_to(root):
        raise ValueError('Record evidence at a literal path inside this task')
    for part in (candidate, *candidate.parents):
        if part == root:
            break
        if part.is_symlink() or getattr(part, 'is_junction', lambda: False)():
            raise ValueError('Record evidence without redirected paths')
    if not candidate.is_file() or candidate.stat().st_size == 0:
        raise ValueError('Record an existing nonempty evidence file')
    with candidate.open('rb') as stream:
        digest = sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return {'path': candidate.relative_to(root).as_posix(), 'sha256': digest.hexdigest()}


def _project_identity(value) -> str:
    project = text('canonical project identity', value).rstrip('/').casefold()
    url = urlsplit(project)
    if url.netloc in {'github.com', 'www.github.com'}:
        return 'github.com' + url.path.rstrip('/').removesuffix('.git')
    if re.fullmatch(r'[a-z0-9_.-]+/[a-z0-9_.-]+', project):
        return 'github.com/' + project.removesuffix('.git')
    return url.netloc + url.path.rstrip('/') if url.netloc else project


def _routes(supplied, explicit: Mapping) -> dict:
    if not isinstance(supplied, list) or not supplied:
        raise ValueError('Plan one or more complete Main routes')
    if 'M' in explicit and explicit['M'] != len(supplied):
        raise ValueError('The planned Main routes must match the explicit M requirement')
    routes = {}
    for index, item in enumerate(supplied, start=1):
        route = _object(item, 'Main route')
        routes[f'M{index:02}'] = {'actor': text('Main actor', route.get('actor')),
                                  'context': text('Main context', route.get('context')),
                                  'work': text('complete production route', route.get('work'))}
    for key in ('context', 'work'):
        if len({line[key].casefold() for line in routes.values()}) != len(routes):
            raise ValueError(f'Each complete M route needs a distinct {key}')
    return routes


def _collaborations(supplied, life: Mapping, metadata: Mapping, routes: Mapping) -> dict:
    from .codex_collaboration import require_claude_permission, require_council_permission
    if not isinstance(supplied, list):
        raise ValueError('External scopes must be a list')
    jobs = {}
    main_contexts = {line['context'] for line in routes.values()}
    for item in supplied:
        item = _object(item, 'external collaboration scope')
        job = _identifier('collaboration id', item.get('id'))
        if job in jobs or item.get('layer') not in ('COUNCIL', 'CONTENT'):
            raise ValueError('External scopes need distinct ids and an actual collaboration layer')
        layer = item['layer']
        model = item.get('model')
        if layer == 'COUNCIL':
            require_council_permission(life)
            if model is not None:
                require_claude_permission(metadata['P_run'], model, life, participation_role='council_member')
        else:
            require_claude_permission(metadata['P_run'], text('selected content author', model), life)
        coordinator = text('collaboration coordinator', item.get('coordinator'))
        context = text('collaboration context', item.get('context'))
        if metadata['execution_mode']['L'] == 4 and context in main_contexts:
            raise ValueError('L4 collaboration coordination has its own host context')
        required = item.get('required', False)
        if type(required) is not bool:
            raise ValueError('State whether the actual commission depends on this external result')
        jobs[job] = {'layer': layer, 'model': model, 'coordinator': coordinator, 'context': context,
                     'dispatch_ref': text('actual coordinator dispatch', item.get('dispatch_ref')),
                     'scope': text('external work scope', item.get('scope')), 'required': required, 'disposition': None}
    return jobs


def configure(root: Path, supplied: Mapping) -> dict:
    """Freeze the task-derived plan. Planning does not start a paid exchange."""
    from .codex_council import _writer
    root, metadata = _session(root)
    if not governed_generation(metadata['P_run']):
        raise ValueError('Execution plans require a 4.0+ pin')
    with _writer(_folder(root)):
        life = require_active(root)
        selection = _selection(root, metadata, life)
        explicit = dict(selection['requirements'])
        if selection['F'] is not None:
            explicit['F'] = selection['F']
        routes = _routes(supplied.get('routes'), explicit)
        fixed = {'M': len(routes), 'L': metadata['execution_mode']['L'],
                 'X': int(life['delivery_policy']['mode'] == 'external')}
        for key in ('C', 'U'):
            choice = selection[key] or {}
            if choice.get('input_explicit'):
                fixed[key] = choice['value']
        exclusions = {}
        for key, item in _object(supplied.get('exclusions', {}), 'exclusions').items():
            if key not in codex_plan.AXES:
                raise ValueError('Exclusions apply to N/R/D/V/S/F')
            item = _object(item, 'scope exclusion')
            exclusions[key] = {'reason': text('specific scope limit', item.get('reason')),
                               'evidence': _evidence(root, item.get('evidence'))}
        preference = metadata['parameter_selection']
        if 'source=off' in {token.replace(' ', '').casefold() for token in preference.get('unparsed_tokens', [])}:
            if any(explicit.get('S', {}).get(key, 0) for key in ('n', 'r', 't', 'b')):
                raise ValueError('Explicit source=off conflicts with a positive S requirement')
            explicit['S'] = {'n': 0, 'r': 0, 't': 0, 'b': 0}
        plan = codex_plan.derive(preset=preference['preset'], assessment=supplied.get('assessment'), explicit=explicit,
                                 fixed=fixed, exclusions=exclusions,
                                 soft_target=preference.get('soft_time_target'))
        _parameters(codex_plan.line_parameters(plan), p_run=metadata['P_run'])
        jobs = _collaborations(supplied.get('collaborations', []), life, metadata, routes)
        plan['collaboration_reason'] = text('collaboration decision', supplied.get('collaboration_reason'))
        prior = _state(root, metadata)
        units = {}
        if prior is not None:
            comparable = {key: {**value, 'disposition': None} for key, value in prior['collaborations'].items()}
            if prior['selection'] == selection and prior['routes'] == routes and prior['plan'] == plan and comparable == jobs:
                return prior
            revised = {'reason': text('actual plan revision reason', supplied.get('revision_reason')),
                       'evidence': _evidence(root, supplied.get('revision_evidence'))}
            archive = _folder(root) / f"revision-{prior['revision']}.json"
            if not archive.is_file():
                _write_json(archive, prior, new=True)
            keep = {line for line, route in routes.items() if prior['routes'].get(line) == route}
            if prior['selection']['input'] == selection['input']:
                units = {key: unit for key, unit in prior['units'].items() if unit['line'] in keep}
                for key, job in jobs.items():
                    if comparable.get(key) == job:
                        job['disposition'] = prior['collaborations'][key]['disposition']
            else:
                for key, reason in _object(supplied.get('carry_units', {}), 'retained work').items():
                    unit = prior['units'].get(key)
                    if (unit is None or unit['line'] not in keep or unit['effect'] is None or unit.get('abandoned')):
                        raise ValueError('Retain only completed work that still fits the same Main route')
                    units[key] = {**unit, 'retained': text('why this work survives the changed input', reason)}
        else:
            revised = None
        state = {'format': FORMAT, 'P_run': metadata['P_run'], 'task_uuid': metadata['task_uuid'],
                 'revision': prior['revision'] + 1 if prior else 1, 'selection': selection,
                 'plan': plan, 'routes': routes, 'collaborations': jobs, 'units': units,
                 'main_selection': None, 'revision_basis': revised}
        if hosted_live_generation(metadata['P_run']):
            from .codex_live import add_stage
            state['stage_events'] = list(prior.get('stage_events', [])) if prior else []
            effective = '、'.join(f'{key}={plan["parameters"][key]}' for key in ('N', 'R', 'D', 'V', 'F'))
            add_stage(state, kind='INIT', unit='plan', stage='COMPLETE', actor=routes['M01']['actor'],
                      text=f'按当前委托和 {plan["preset"]} 档校准工作。{effective}。{plan["reason"]}',
                      source_ref='governance/current.json', main_action=True)
        _write_json(_folder(root) / 'current.json', state)
        return state


def current(root: Path, metadata: Mapping | None = None, life: Mapping | None = None) -> dict | None:
    if metadata is None:
        root, metadata = _session(root)
    if not governed_generation(metadata['P_run']):
        return None
    state = _state(root, metadata)
    if state is not None and state['selection'] == _selection(root, metadata, life or load_lifecycle(root)):
        return state
    return None


def effective(root: Path, key: str, fallback):
    state = current(root)
    return state['plan']['parameters'][key] if state is not None else fallback


def require_current(root: Path, metadata: Mapping, life: Mapping) -> dict:
    state = current(root, metadata, life)
    if state is None:
        raise ValueError('Calibrate the execution plan for the current task input and authorization')
    return state


def return_dependency(root: Path, metadata: Mapping) -> Path | None:
    if not governed_generation(metadata['P_run']):
        return None
    path = _folder(root) / 'current.json'
    return path if path.is_file() else None


def admit_collaboration(root: Path, metadata: Mapping, life: Mapping, *, layer: str,
                        scope: str | None, model: str | None = None) -> None:
    if not governed_generation(metadata['P_run']):
        return
    state = require_current(root, metadata, life)
    job = state['collaborations'].get(scope)
    if (job is None or job['layer'] != layer or job['disposition'] is not None
            or (model is not None and job['model'] not in (None, model))):
        raise ValueError('Use a current claimed collaboration scope and its authorized role')


def _collaboration_result(root: Path, state: Mapping, job_id: str, job: Mapping, supplied: Mapping) -> dict:
    from .codex_consult import _load
    outcome = supplied.get('outcome')
    if outcome not in {'adopted', 'declined', 'blocked'}:
        raise ValueError('State the actual collaboration outcome')
    effect = text('Main decision and its actual consequence', supplied.get('effect'))
    if job['required'] and outcome == 'blocked':
        raise ValueError('The current commission depends on this result; retain the actual blocker and current scope')
    if outcome == 'blocked' and supplied.get('exchange_id') is None:
        return {'outcome': outcome, 'exchange_id': None, 'effect': effect,
                'evidence': _evidence(root, supplied.get('evidence'))}
    exchange_id = _identifier('actual exchange id', supplied.get('exchange_id'))
    _, value, request = _load(root, exchange_id)
    actual_layer = 'COUNCIL' if value.get('participation_role') == 'council_member' else 'CONTENT'
    selected_input = state['selection']['input']
    reference = {key: selected_input[key] for key in ('message_id', 'source_ref')}
    reference['sha256'] = selected_input['source_sha256']
    if (value.get('governance_scope') != job_id or value['input_ref'] != reference
            or actual_layer != job['layer'] or job['model'] not in (None, request['model'])):
        raise ValueError('The exchange belongs to a different collaboration scope')
    if outcome != 'blocked' and value.get('public_status') != 'COMPLETE':
        raise ValueError('An incomplete collaborator reply cannot close finished content work')
    if outcome == 'adopted' and actual_layer == 'CONTENT':
        from .codex_host_support import discover
        if discover(root, exchange_id)['jobs']:
            raise ValueError('The collaborator is awaiting actual requested host work and continuation')
    if outcome == 'blocked' and value.get('transport_status') in {None, 'PREPARED', 'ATTEMPTED'}:
        raise ValueError('Read the real refusal, budget disposition or transport outcome before closing the scope')
    return {'outcome': outcome, 'exchange_id': exchange_id, 'public_sha256': value.get('public_sha256'),
            'effect': effect}


def collaboration_status(root: Path) -> dict:
    """Recover the working handoff from actual existing attempt records."""
    from .codex_consult import _all_attempts, _input_ref
    from .codex_host_support import discover
    root, metadata = _session(root)
    life = load_lifecycle(root)
    state = current(root, metadata, life)
    if state is None:
        return {'decision': 'CALIBRATE_CURRENT_TASK', 'scopes': {}}
    input_ref = _input_ref(life)
    attempts = [item for item in _all_attempts(root) if item['input_ref'] == input_ref]
    scopes = {}
    for key, job in state['collaborations'].items():
        exchanges = sorted((item for item in attempts if item.get('governance_scope') == key),
                           key=lambda item: item['created_at'])
        public = [{name: attempt.get(name) for name in ('exchange_id', 'parent_exchange', 'transport_status',
                                                       'public_status', 'billing_status', 'public_sha256')}
                  for attempt in exchanges]
        pending_support = {}
        if job['disposition']:
            next_action = 'RECONCILED'
        elif life['status'] != 'ACTIVE' or life['handled_message_id'] != life['message_id']:
            next_action = 'HONOR_CURRENT_INPUT_OR_STOP'
        elif not exchanges:
            next_action = 'PREPARE_SCOPED_EXCHANGE'
        else:
            last = exchanges[-1]
            transport = last['transport_status']
            if transport == 'PREPARED':
                next_action = 'READ_PREPARED_EXCHANGE_AND_CURRENT_ADMISSION'
            elif transport == 'ATTEMPTED':
                next_action = 'INSPECT_IN_FLIGHT_EXCHANGE'
            elif transport != 'RESPONDED' or last['public_status'] != 'COMPLETE':
                next_action = 'RECONCILE_OBSERVED_OUTCOME'
            elif job['layer'] == 'CONTENT':
                pending_support = discover(root, last['exchange_id'])['jobs']
                next_action = 'RETURN_ACTUAL_HOST_WORK' if pending_support else 'MAIN_REVIEWS_PUBLIC_RETURN'
            else:
                next_action = 'READ_COUNCIL_BARRIER_AND_NATIVE_WORK'
        scopes[key] = {**job, 'exchanges': public, 'pending_support': pending_support, 'next_action': next_action}
    return {'decision': 'READ_SCOPED_WORK', 'scopes': scopes}


def _record_unit(root: Path, state: dict, action: str, supplied: Mapping) -> None:
    line = supplied.get('line')
    route = state['routes'].get(line)
    if route is None:
        raise ValueError('Use a planned Main line')
    kind, unit_id = supplied.get('kind'), _identifier('unit id', supplied.get('id'))
    if kind not in _KINDS:
        raise ValueError('Unrecognized substantive research responsibility')
    actor = text('actual actor', supplied.get('actor'))
    key = f'{line}:{kind}:{unit_id}'
    unit = state['units'].get(key)
    separate = kind in {'D', 'V'} and state['plan']['parameters']['L'] == 4
    if action == 'dispatch':
        if kind not in {'D', 'V'} or unit is not None:
            raise ValueError('Dispatch an unused D/V work unit')
        context = text('actual worker context', supplied.get('context'))
        formation = supplied.get('formation')
        if formation not in {'independent', 'same-context'}:
            raise ValueError('Record the actual worker formation')
        if separate or formation == 'independent':
            if formation != 'independent' or actor == route['actor'] or context == route['context']:
                raise ValueError('Use a real worker with an independent context for this D/V responsibility')
        claimed = text('actual dispatch reference', supplied.get('dispatch_ref'))
        if any(item.get('dispatch_ref') == claimed for item in state['units'].values()):
            raise ValueError('One actual dispatch cannot be credited to multiple units')
        state['units'][key] = {'line': line, 'kind': kind, 'id': unit_id, 'actor': actor, 'context': context,
                               'formation': formation, 'dispatch_ref': claimed,
                               'question': text('independent work object', supplied.get('question')),
                               'observations': [], 'effect': None}
        return
    if action == 'abandon':
        if unit is None or actor != route['actor'] or unit.get('abandoned'):
            raise ValueError('Main can retire a failed or invalidated unit while retaining the record')
        unit['abandoned'] = {'reason': text('observed worker stop or failure', supplied.get('effect')),
                             'evidence': _evidence(root, supplied.get('evidence'))}
        return
    if unit is not None and unit.get('abandoned'):
        raise ValueError('That assignment ended without credit; use a fresh actual assignment')
    if action == 'apply':
        if kind not in {'D', 'V'} or unit is None or actor != route['actor']:
            raise ValueError('Main applies returned D/V work in the assigned line')
        if len(unit['observations']) < (2 if kind == 'V' else 1):
            raise ValueError('Receive the actual D/V work and a second observation for sustained V')
        unit['effect'] = {'direction': text('Main adoption or rejection', supplied.get('effect')),
                          'evidence': _evidence(root, supplied.get('evidence'))}
        return
    if action != 'record':
        raise ValueError('Unknown work action')
    if kind in {'D', 'V'} and (unit is None or actor != unit['actor']):
        raise ValueError('Use the actual assigned D/V worker')
    if kind not in {'D', 'V'} and (actor != route['actor'] or unit is not None):
        raise ValueError('Use Main to record a new Main responsibility')
    if kind == 'S.r':
        question = _identifier('earlier source question', supplied.get('source_id'))
        if f'{line}:S.n:{question}' not in state['units']:
            raise ValueError('A source rework must name the actual earlier source question')
    artifact = _evidence(root, supplied.get('evidence'))
    result = text('actual research result', supplied.get('result'))
    if kind == 'F':
        project = _project_identity(supplied.get('project'))
        if any(item.get('project') == project and not item.get('abandoned') for item in state['units'].values()):
            raise ValueError('F counts distinct public projects across Main routes')
    for other in state['units'].values():
        if other is not unit and not other.get('abandoned') and other['line'] == line and other['kind'] == kind and any(
                v['evidence']['sha256'] == artifact['sha256'] and v['result'] == result for v in other['observations']):
            raise ValueError('One work result cannot count as a new unit by changing its label')
    if unit is None:
        unit = {'line': line, 'kind': kind, 'id': unit_id, 'actor': actor, 'observations': [],
                'effect': {'direction': text('actual effect on task work', supplied.get('effect'))}}
        if kind == 'S.r':
            unit['source_id'] = question
        if kind == 'F':
            unit.update(project=project, mechanism=text('observed mechanism', supplied.get('mechanism')),
                        adoption=text('observed use or adoption', supplied.get('adoption')))
        state['units'][key] = unit
    elif unit['effect'] is not None or any(v['evidence']['sha256'] == artifact['sha256'] for v in unit['observations']):
        raise ValueError('A worker observation needs a new result for an open unit')
    unit['observations'].append({'evidence': artifact, 'result': result})


def _record_start(state: dict, supplied: Mapping) -> None:
    line, kind = supplied.get('line'), supplied.get('kind')
    unit_id = _identifier('unit id', supplied.get('id'))
    route = state['routes'].get(line)
    if (route is None or kind not in _KINDS - {'D', 'V'} or supplied.get('actor') != route['actor']
            or f'{line}:{kind}:{unit_id}' in state['units']):
        raise ValueError('Main starts an unfinished planned N/R/S/F unit; D/V use actual dispatch')
    text('actual work underway', supplied.get('question'))


def _public_operation(state: dict, action: str, supplied: Mapping) -> None:
    from .codex_live import add_stage
    line, actor = supplied.get('line', ''), supplied['actor']
    if action == 'select-main':
        add_stage(state, kind='ARBITRATION', unit=line, stage='HANDLED', actor=actor,
                  text=state['main_selection']['reason'], source_ref='governance/current.json', main_action=True)
        return
    if action == 'resolve-collaboration':
        decision = state['collaborations'][supplied['id']]['disposition']
        add_stage(state, kind='SIDECAR', unit=supplied['id'],
                  stage='BLOCKED' if decision['outcome'] == 'blocked' else 'HANDLED', actor=actor,
                  text=decision['effect'], source_ref='governance/current.json', main_action=True)
        return
    kind, unit = supplied['kind'], supplied['id']
    if kind.startswith('S.'):
        unit, kind = kind + '-' + unit, 'S'
    stage = {'start': 'START', 'dispatch': 'START', 'apply': 'HANDLED', 'abandon': 'BLOCKED'}.get(action)
    if action == 'record':
        stage = 'RETURN' if kind in {'D', 'V'} else 'COMPLETE'
        message = supplied['result']
        if stage == 'COMPLETE':
            message += '\n\n' + supplied['effect']
    else:
        message = supplied['question'] if action in {'start', 'dispatch'} else supplied['effect']
    if action == 'start' and any(item['line'] == line and item['kind'] == kind and item['unit'] == unit
                                 and item['stage'] == 'START' for item in state['stage_events']):
        stage = 'REENTER'
    add_stage(state, kind=kind, unit=unit, stage=stage, actor=actor, text=message, line=line,
              source_ref='governance/current.json', main_action=actor == state['routes'][line]['actor'])


def operate(root: Path, action: str, supplied: Mapping) -> dict:
    from .codex_council import _writer
    root, metadata = _session(root)
    with _writer(_folder(root)):
        life = require_active(root)
        state = require_current(root, metadata, life)
        changed = True
        if action == 'select-main':
            routes = state['routes']
            if len(routes) < 2 or supplied.get('actor') != routes['M01']['actor'] or supplied.get('line') not in routes:
                raise ValueError('The coordinating Main selects among the planned complete M routes')
            choice = {'line': supplied['line'],
                      'reason': text('comparison of complete candidates', supplied.get('effect')),
                      'evidence': _evidence(root, supplied.get('evidence'))}
            changed = state['main_selection'] != choice
            state['main_selection'] = choice
        elif action == 'resolve-collaboration':
            key = _identifier('collaboration id', supplied.get('id'))
            job = state['collaborations'].get(key)
            if job is None or supplied.get('actor') not in {route['actor'] for route in state['routes'].values()}:
                raise ValueError('Main must reconcile the current scoped collaborator result')
            decision = _collaboration_result(root, state, key, job, supplied)
            if job['disposition'] not in (None, decision):
                raise ValueError('The collaborator result is already reconciled')
            changed = job['disposition'] != decision
            job['disposition'] = decision
        elif action == 'start' and hosted_live_generation(metadata['P_run']):
            _record_start(state, supplied)
        else:
            _record_unit(root, state, action, supplied)
        if _selection(root, metadata, require_active(root)) != state['selection']:
            raise ValueError('New task input arrived before applying this work')
        if changed and hosted_live_generation(metadata['P_run']):
            _public_operation(state, action, supplied)
        _write_json(_folder(root) / 'current.json', state)
        return state


def _hard_clock(metadata: Mapping, parameters: Mapping, routes: Mapping) -> list[str]:
    from .codex_visits import read_visits, summarize_visits
    hard = [(key, codex_plan.seconds(value)) for key, value, required in (
        ('T', parameters['T'], parameters['B']), ('t', parameters['S']['t'], parameters['S']['b'])) if required]
    if not hard:
        return []
    clock = metadata['visit_clock']
    visits = read_visits(Path(clock['path']), run_id=clock['run_id'])
    timing = summarize_visits(visits, run_id=clock['run_id'])
    measured = {'task': timing} if len(routes) == 1 else {
        line: timing['by_line'].get(line, {}) for line in routes}
    return [f'{line} hard {key} needs {target:g}s of closed recorded work (observed {observed:g}s)'
            for line, item in measured.items() for key, target in hard
            if (observed := item.get(key + '_closed_seconds', 0)) < target]


def status(root: Path, *, verify_evidence: bool = False) -> dict:
    root, metadata = _session(root)
    life = load_lifecycle(root)
    state = current(root, metadata, life)
    if state is None:
        return {'plan': None, 'closure_issues': ['Calibrate an execution plan for the current input']}
    parameters = state['plan']['parameters']
    unit_count = {'F': 0}
    for line in state['routes']:
        unit_count[line] = dict.fromkeys(('N', 'R', 'D', 'V', 'S.n', 'S.r'), 0)
    issues = []
    open_units = []
    checks = {}
    def checked(reference):
        if not verify_evidence:
            return True
        path = reference['path']
        if path not in checks:
            try:
                checks[path] = _evidence(root, path)
            except (OSError, ValueError):
                checks[path] = None
        return checks[path] == reference

    for unit in state['units'].values():
        if unit.get('abandoned'):
            continue
        if unit['effect'] is None:
            open_units.append({'line': unit['line'], 'kind': unit['kind'], 'id': unit['id'],
                               'observations': len(unit['observations']), 'actor': unit['actor']})
            issues.append(f"{unit['line']} {unit['kind']} {unit['id']} awaits an actual return or Main decision")
        elif (not all(checked(item['evidence']) for item in unit['observations'])
              or ('evidence' in unit['effect'] and not checked(unit['effect']['evidence']))):
            issues.append(f"{unit['line']} {unit['kind']} {unit['id']} evidence changed since it was recorded")
        elif unit['kind'] == 'F':
            unit_count['F'] += 1
        else:
            unit_count[unit['line']][unit['kind']] += 1
    for line, route in state['routes'].items():
        path = root / 'lines' / line / 'line.json'
        package = _read_json(path) if path.is_file() else {}
        if (package.get('owner') != route['actor'] or not package.get('candidate_ref')
                or package.get('work_input_ref') != state['selection']['input']):
            issues.append(f'{line} needs its own current Main candidate')
        elif package.get('parameters') != codex_plan.line_parameters(state['plan']):
            issues.append(f'{line} needs the current calibrated parameters')
        targets = {key: parameters[key] for key in ('N', 'R', 'D', 'V')}
        targets.update({'S.n': parameters['S']['n'], 'S.r': parameters['S']['r']})
        issues.extend(f'{line} {key} {unit_count[line][key]}/{target}'
                      for key, target in targets.items() if unit_count[line][key] < target)
    if unit_count['F'] < parameters['F']:
        issues.append(f"F {unit_count['F']}/{parameters['F']}")
    if parameters['M'] > 1 and state['main_selection'] is None:
        issues.append('Compare the actual complete Main candidates and record the selection')
    elif state['main_selection'] is not None and not checked(state['main_selection']['evidence']):
        issues.append('The recorded comparison of Main candidates changed')
    for key, limit in state['plan']['exclusions'].items():
        if not checked(limit['evidence']):
            issues.append(f'{key} exclusion evidence changed since calibration')
    issues.extend(f'Collaboration {job} needs a current observed outcome and Main decision'
                  for job, value in state['collaborations'].items() if value['disposition'] is None)
    issues.extend(f'Collaboration {job} outcome evidence changed' for job, value in state['collaborations'].items()
                  if value['disposition'] and 'evidence' in value['disposition']
                  and not checked(value['disposition']['evidence']))
    if parameters['U']:
        from .codex_foundation import load_foundation
        path = root / 'foundation.json'
        foundation = load_foundation(root) if path.is_file() else {}
        if not foundation.get('intent_review'):
            issues.append('U=1 requires the actual additional intent review')
    issues.extend(_hard_clock(metadata, parameters, state['routes']))
    return {'plan': state['plan'], 'revision': state['revision'], 'routes': state['routes'],
            'unit_count': unit_count, 'collaborations': state['collaborations'],
            'main_selection': state['main_selection'], 'open_units': open_units, 'closure_issues': issues,
            'evidence_basis': 'bound work and host declarations; Main still assesses substantive validity'}
