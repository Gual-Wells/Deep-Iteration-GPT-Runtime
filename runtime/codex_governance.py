"""Versioned task planning and attributable execution for current DIGR tasks."""
from __future__ import annotations

from .codex_decision import serialized

from collections.abc import Mapping
from hashlib import sha256
from pathlib import Path
import re
from urllib.parse import urlsplit

from . import codex_plan, codex_research
from .codex_modes import sixth_generation, autonomous_generation, addon_generation
from .codex_addons import catalog
from .codex_lifecycle import load_lifecycle, require_active
from .codex_modes import governed_generation, hosted_live_generation, fifth_generation
from .codex_decision import approval, candidates, comparison, basis
from .codex_workers import receipt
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
    if 'plan_revision' in life:
        life = load_lifecycle(root, projected=False)
    policy = life.get('claude_policy', {})
    f = _read_json(root / 'task-parameters.json')
    return {'input': life['task_input_ref'], 'requirements': _current_requirements(root, metadata, life),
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


def _project_identity(value, *, canonical=False) -> str:
    project = text('canonical project identity', value).rstrip('/').casefold()
    if canonical:
        project = re.sub(r'^(?:git@github\.com:|(?:www\.)?github\.com/)', 'https://github.com/', project)
    url = urlsplit(project)
    if canonical and url.hostname in {'github.com', 'www.github.com', 'api.github.com', 'raw.githubusercontent.com'}:
        from urllib.parse import unquote
        parts = unquote(url.path).strip('/').split('/')
        if url.hostname == 'api.github.com' and parts[:1] == ['repos']:
            parts = parts[1:]
        if len(parts) < 2 or any(not re.fullmatch(r'[a-z0-9_.-]+', p) or p in {'.', '..'} for p in parts[:2]):
            raise ValueError('Use an identifiable owner/repository')
        return 'github.com/' + parts[0] + '/' + parts[1].removesuffix('.git')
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


def _collaborations(root, supplied, life: Mapping, metadata: Mapping, routes: Mapping) -> dict:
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
        purpose = item.get('purpose', 'research')
        if sixth_generation(metadata['P_run']):
            if purpose not in ('research', 'editor') or purpose == 'editor' and layer != 'CONTENT':
                raise ValueError('A presentation editor uses a separate authorized content scope')
        if type(required) is not bool:
            raise ValueError('State whether the actual commission depends on this external result')
        jobs[job] = {'layer': layer, 'model': model, 'coordinator': coordinator, 'context': context,
                     'dispatch_ref': text('actual coordinator dispatch', item.get('dispatch_ref')),
                     'scope': text('external work scope', item.get('scope')), 'required': required, 'disposition': None}
        if fifth_generation(metadata['P_run']):
            if sixth_generation(metadata['P_run']):
                jobs[job]['purpose'] = purpose
            if item.get('line') is not None:
                if item['line'] not in routes:
                    raise ValueError('Assign collaboration to an actual line')
                jobs[job]['line'] = item['line']
            if metadata['execution_mode']['L'] == 4:
                if any(coordinator == route['actor'] for route in routes.values()):
                    raise ValueError('Use a separate collaboration coordinator')
                jobs[job]['host_dispatch'] = receipt(root, metadata, jobs[job]['dispatch_ref'],
                                                      'coordinator', coordinator, context, work=job)
    return jobs


@serialized
def configure(root: Path, supplied: Mapping, *, preview_only=False) -> dict:
    """Freeze the task-derived plan. Planning does not start a paid exchange."""
    from .codex_council import _writer
    root, metadata = _session(root)
    if not governed_generation(metadata['P_run']):
        raise ValueError('Execution plans require a 4.0+ pin')
    with _writer(_folder(root)):
        life = require_active(root, projected=False)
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
        adaptive = sixth_generation(metadata['P_run'])
        exclusions = {}
        for key, item in _object(supplied.get('exclusions', {}), 'exclusions').items():
            if key not in codex_plan.AXES:
                raise ValueError('Exclusions apply to N/R/D/V/S/F')
            item = _object(item, 'scope exclusion')
            exclusions[key] = {'reason': text('specific scope limit', item.get('reason')),
                               'evidence': _evidence(root, item.get('evidence'))}
        preference = metadata['parameter_selection']
        if not adaptive and 'source=off' in {token.replace(' ', '').casefold() for token in preference.get('unparsed_tokens', [])}:
            if any(explicit.get('S', {}).get(key, 0) for key in ('n', 'r', 't', 'b')):
                raise ValueError('Explicit source=off conflicts with a positive S requirement')
            explicit['S'] = {'n': 0, 'r': 0, 't': 0, 'b': 0}
        autonomous = autonomous_generation(metadata['P_run'])
        prior = _state(root, metadata)
        if preview_only and not autonomous:
            raise ValueError('Provisional task inference requires 6.1 or later')
        if autonomous:
            from . import codex_autonomy
            if not selection['X']['input_explicit']:
                fixed.pop('X')
            review = codex_plan.opportunities(root, metadata, life)
            review['preset_explicit'] = bool(preference.get('preset_explicit') or life.get('research_preset'))
            plan = codex_autonomy.choose(supplied.get('assessment'), explicit, fixed, review, exclusions, routes)
            codex_autonomy.resources(plan, supplied, life, prior)
            life = codex_autonomy.project(life, plan, (prior or {}).get('revision', 0)+1)
        elif adaptive:
            plan = codex_research.derive(supplied.get('assessment'), explicit, fixed,
                                         codex_plan.opportunities(root, metadata, life), exclusions)
        else:
            plan = codex_plan.derive(preset=preference['preset'], assessment=supplied.get('assessment'), explicit=explicit,
                                 fixed=fixed, exclusions=exclusions,
                                 soft_target=preference.get('soft_time_target'),
                                 review=codex_plan.opportunities(root, metadata, life)
                                 if fifth_generation(metadata['P_run']) else None)
        _parameters(codex_plan.line_parameters(plan), p_run=metadata['P_run'])
        if preview_only:
            return {'plan': plan, 'routes': routes, 'committed': False, 'dispatched': False,
                    **({'addons': catalog()} if addon_generation(metadata['P_run']) else {}),
                    'scope': 'Proposed roles and settings. Actual dispatch and delivery are separate.'}
        jobs = _collaborations(root, supplied.get('collaborations', []), life, metadata, routes)
        plan['collaboration_reason'] = text('collaboration decision', supplied.get('collaboration_reason'))
        if autonomous:
            plan['opening'] = codex_autonomy.choose_opening(plan, jobs, supplied, selection)
        elif adaptive:
            plan['opening'] = codex_research.opening(plan, jobs, supplied, selection)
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
        if autonomous:
            # Preserve the first registered self destination even while X is off.
            frozen = (prior or {}).get('registered_self') or plan['authorization']['delivery']
            if frozen:
                state['registered_self'] = frozen
        if fifth_generation(metadata['P_run']):
            state['starts'] = {}
            if adaptive:
                state['decisions'] = {}
                if prior and prior['selection'] == selection and prior['plan'] == plan and comparable == jobs:
                    state['decisions'] = {k: v for k, v in prior.get('decisions', {}).items() if k in keep}
            if prior:
                if prior['selection']['input'] == selection['input']:
                    state['starts'] = {k: v for k, v in prior.get('starts', {}).items() if v['line'] in keep}
                faces = plan['source_faces']
                state['units'] = {k: u for k, u in units.items() if not u['kind'].startswith('S.')
                                  or u.get('face') in faces}
                for unit in state['units'].values():
                    if (unit['kind'] == 'S.r' and not unit.get('abandoned')
                            and f"{unit['line']}:S.n:{unit['source_id']}" not in state['units']):
                        raise ValueError('Carry the actual source parent with its rework')
        if hosted_live_generation(metadata['P_run']):
            from .codex_live import add_stage
            state['stage_events'] = list(prior.get('stage_events', [])) if prior else []
            effective = '、'.join(f'{key}={plan["parameters"][key]}' for key in ('N', 'R', 'D', 'V', 'F'))
            add_stage(state, kind='INIT', unit='plan', stage='COMPLETE', actor=routes['M01']['actor'],
                      text=codex_research.summary(plan, jobs, selection) if adaptive else f'按当前委托和 {plan["preset"]} 档校准工作。{effective}。{plan["reason"]}',
                      source_ref='governance/current.json', main_action=True)
        _write_json(_folder(root) / 'current.json', state)
        return state


def current(root: Path, metadata: Mapping | None = None, life: Mapping | None = None) -> dict | None:
    if metadata is None:
        root, metadata = _session(root)
    if not governed_generation(metadata['P_run']):
        return None
    state = _state(root, metadata)
    if state is not None and state['selection'] == _selection(root, metadata, life or load_lifecycle(root, projected=False)):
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
                        scope: str | None, model: str | None = None) -> dict | None:
    if not governed_generation(metadata['P_run']):
        return
    state = require_current(root, metadata, life)
    job = state['collaborations'].get(scope)
    if (job is None or job['layer'] != layer or job['disposition'] is not None
            or (model is not None and job['model'] not in (None, model))):
        raise ValueError('Use a current claimed collaboration scope and its authorized role')
    return job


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
    if sixth_generation(state['P_run']) and outcome != 'blocked':
        from .codex_presentation import check
        if outcome == 'adopted' or job['purpose'] != 'editor':
            check(root, state, job, value)
    if job.get('purpose') == 'editor' and 'editor_draft' not in value:
        raise ValueError('This exchange was not prepared as a presentation suggestion')
    if outcome == 'adopted' and actual_layer == 'CONTENT' and job.get('purpose') != 'editor':
        from .codex_host_support import discover
        if discover(root, exchange_id)['jobs']:
            raise ValueError('The collaborator is awaiting actual requested host work and continuation')
    if outcome == 'blocked' and value.get('transport_status') in {None, 'PREPARED', 'ATTEMPTED'}:
        raise ValueError('Read the real refusal, budget disposition or transport outcome before closing the scope')
    return {'outcome': outcome, 'exchange_id': exchange_id, 'public_sha256': value.get('public_sha256'),
            **({'editor_draft': value['editor_draft']} if job.get('purpose') == 'editor' else {}),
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
            elif job.get('purpose') == 'editor':
                next_action = 'MAIN_COMPARES_PUBLIC_WORDING'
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
    fifth = fifth_generation(state['P_run'])
    starts = state.get('starts', {})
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
        if autonomous_generation(state['P_run']) and any(
                item['kind'] in ('D','V') and item['kind'] != kind and item.get('context') == context
                for item in state['units'].values()):
            raise ValueError('Use distinct contexts for D and V')
        claimed = text('actual dispatch reference', supplied.get('dispatch_ref'))
        if any(item.get('dispatch_ref') == claimed for item in state['units'].values()):
            raise ValueError('One actual dispatch cannot be credited to multiple units')
        verified = {}
        if fifth and formation == 'independent':
            if any(actor == r['actor'] or context == r['context'] for r in state['routes'].values()):
                raise ValueError('All Main routes must remain independent of the worker')
            verified['host_dispatch'] = receipt(root, state, claimed, kind, actor, context, work=key)
        elif fifth and (actor != route['actor'] or context != route['context']):
            raise ValueError('Same-context work must identify the assigned Main and context')
        state['units'][key] = {**verified, 'line': line, 'kind': kind, 'id': unit_id, 'actor': actor, 'context': context,
                               'formation': formation, 'dispatch_ref': claimed,
                               'question': text('independent work object', supplied.get('question')),
                               'observations': [], 'effect': None}
        return
    if action == 'abandon':
        if unit is None and key in starts and actor == route['actor']:
            unit = state['units'][key] = {**starts.pop(key), 'observations': [], 'effect': None}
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
        sustained = kind == 'V' and (not sixth_generation(state['P_run']) or state['plan']['minima'].get('V', 0))
        if len(unit['observations']) < (2 if sustained else 1):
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
    if fifth and kind == 'S.n':
        faces = state['plan']['source_faces']
        face = supplied.get('face', faces[0] if len(faces) == 1 else None)
        if face not in faces:
            raise ValueError('Identify one of the planned source faces for this observation')
    if kind == 'S.r':
        question = _identifier('earlier source question', supplied.get('source_id'))
        if f'{line}:S.n:{question}' not in state['units']:
            raise ValueError('A source rework must name the actual earlier source question')
        if fifth:
            parent = state['units'][f'{line}:S.n:{question}']
            if parent.get('abandoned') or supplied.get('face', parent['face']) != parent['face']:
                raise ValueError('Rework must use a live source in its own face')
            face = parent['face']
    result = text('actual research result', supplied.get('result'))
    inline = (sixth_generation(state['P_run']) and kind in {'N', 'R', 'D', 'V'}
              and not state['plan']['minima'].get(kind) and supplied.get('evidence') is None)
    artifact = ({'public_result': True, 'sha256': sha256(result.encode()).hexdigest()} if inline
                else _evidence(root, supplied.get('evidence')))
    if kind == 'F':
        project = _project_identity(supplied.get('project'), canonical=fifth)
        if fifth:
            if sixth_generation(state['P_run']):
                case = supplied.get('case', 'adoption')
                if case not in ('adoption', 'failure', 'rejected', 'prototype', 'debate'):
                    raise ValueError('Unknown project evidence category')
                if case != 'adoption':
                    supplied = {**supplied, 'adoption': text('observed project outcome', supplied.get('outcome')),
                                'adoption_evidence': supplied.get('case_evidence')}
            adoption = text('actual adoption and use', supplied.get('adoption'))
            if re.fullmatch(r'[\s\d.,k万+★⭐]*(?:stars?|星标|收藏|点赞)[\s\d.,k万+★⭐]*', adoption, re.I):
                raise ValueError('Popularity alone does not establish use or adoption')
            adoption_ref = _evidence(root, supplied.get('adoption_evidence'))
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
        if fifth and kind in {'S.n', 'S.r'}:
            unit['face'] = face
        if fifth and kind == 'F':
            unit['adoption_evidence'] = adoption_ref
            if sixth_generation(state['P_run']):
                unit['case'] = case
        if kind == 'F':
            unit.update(project=project, mechanism=text('observed mechanism', supplied.get('mechanism')),
                        adoption=text('observed use or adoption', supplied.get('adoption')))
        state['units'][key] = unit
    elif unit['effect'] is not None or any(v['evidence']['sha256'] == artifact['sha256'] for v in unit['observations']):
        raise ValueError('A worker observation needs a new result for an open unit')
    observation = {'evidence': artifact, 'result': result}
    if fifth and unit.get('formation') == 'independent':
        if any(v['result'] == result for v in unit['observations']):
            raise ValueError('A new worker result is required')
        observation['host_return'] = receipt(root, state, unit['dispatch_ref'], kind, actor, unit['context'],
                                             result=result, work=key, previous=unit['observations'][-1]['host_return']
                                             if unit['observations'] else None)
    unit['observations'].append(observation)
    starts.pop(key, None)


def _record_start(state: dict, supplied: Mapping) -> None:
    line, kind = supplied.get('line'), supplied.get('kind')
    unit_id = _identifier('unit id', supplied.get('id'))
    route = state['routes'].get(line)
    if (route is None or kind not in _KINDS - {'D', 'V'} or supplied.get('actor') != route['actor']
            or f'{line}:{kind}:{unit_id}' in state['units']):
        raise ValueError('Main starts an unfinished planned N/R/S/F unit; D/V use actual dispatch')
    question = text('actual work underway', supplied.get('question'))
    if fifth_generation(state['P_run']):
        if sixth_generation(state['P_run']):
            required = supplied.get('required', False)
            if type(required) is not bool:
                raise ValueError('Set required only for a real delivery dependency')
            key = f'{line}:{kind}:{unit_id}'
            required = required or state['starts'].get(key, {}).get('required', False)
        started = {'line': line, 'kind': kind, 'id': unit_id, 'actor': route['actor'], 'question': question}
        if sixth_generation(state['P_run']):
            started['required'] = required
        state['starts'][f'{line}:{kind}:{unit_id}'] = started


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
            if fifth_generation(state['P_run']):
                message = supplied['effect'] + '\n\n' + message
            else:
                message += '\n\n' + supplied['effect']
    else:
        message = supplied['question'] if action in {'start', 'dispatch'} else supplied['effect']
    if action == 'dispatch' and fifth_generation(state['P_run']):
        actor = state['routes'][line]['actor']
        message = '向 ' + supplied['actor'] + ' 派发任务。' + message
    if action == 'start' and any(item['line'] == line and item['kind'] == kind and item['unit'] == unit
                                 and item['stage'] == 'START' for item in state['stage_events']):
        stage = 'REENTER'
    add_stage(state, kind=kind, unit=unit, stage=stage, actor=actor, text=message, line=line,
              source_ref='governance/current.json', main_action=actor == state['routes'][line]['actor'] and stage != 'RETURN')


@serialized
def operate(root: Path, action: str, supplied: Mapping) -> dict:
    from .codex_council import _writer
    root, metadata = _session(root)
    with _writer(_folder(root)):
        life = require_active(root)
        state = require_current(root, metadata, life)
        records = supplied.get('actions') if action == 'batch' else [{**supplied, 'action': action}]
        if (not isinstance(records, list) or not 1 <= len(records) <= 256
                or (action == 'batch' and not fifth_generation(metadata['P_run']))):
            raise ValueError('Supply one to 256 ordered work actions')
        for item in records:
            _transition(root, metadata, state, _object(item, 'work action'))
        if _selection(root, metadata, require_active(root)) != state['selection']:
            raise ValueError('New input arrived before committing the work')
        _write_json(_folder(root) / 'current.json', state)
        return state


def _transition(root, metadata, state, supplied):
    action = supplied.get('action')
    changed = True
    if action == 'decide' and sixth_generation(metadata['P_run']):
        codex_research.decide(root, state, supplied)
        return
    if action == 'approve' and fifth_generation(metadata['P_run']):
        state['approval'] = approval(root, state, supplied)
        changed = False
    elif action == 'select-main':
        routes = state['routes']
        if len(routes) < 2 or supplied.get('actor') != routes['M01']['actor'] or supplied.get('line') not in routes:
            raise ValueError('The coordinating Main selects among the planned complete M routes')
        choice = {'line': supplied['line'],
                  'reason': text('comparison of complete candidates', supplied.get('effect')),
                  'evidence': _evidence(root, supplied.get('evidence'))}
        if fifth_generation(metadata['P_run']):
            choice['candidates'] = comparison(root, state)
        changed = state['main_selection'] != choice
        state['main_selection'] = choice
    elif action == 'resolve-collaboration':
        key = _identifier('collaboration id', supplied.get('id'))
        job = state['collaborations'].get(key)
        if job is None or supplied.get('actor') not in {route['actor'] for route in state['routes'].values()}:
            raise ValueError('Main must reconcile the current scoped collaborator result')
        decision = _collaboration_result(root, state, key, job, supplied)
        if job['disposition'] not in (None, decision) and not (job.get('purpose') == 'editor' and decision['outcome'] == 'declined'):
            raise ValueError('The collaborator result is already reconciled')
        changed = job['disposition'] != decision
        job['disposition'] = decision
    elif action == 'start' and hosted_live_generation(metadata['P_run']):
        _record_start(state, supplied)
    else:
        _record_unit(root, state, action, supplied)
    if changed and hosted_live_generation(metadata['P_run']):
        _public_operation(state, action, supplied)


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
    adaptive = sixth_generation(metadata['P_run'])
    limits = state['plan']['minima'] if adaptive else parameters
    if autonomous_generation(metadata['P_run']):
        limits = dict(limits, S=dict(limits['S']))
        for duty in state['plan']['duties']:
            if duty == 'S':
                limits['S'].setdefault('n', 1)
            else:
                limits.setdefault(duty, 1)
    fifth = fifth_generation(metadata['P_run'])
    faces = {line: {face: {'S.n': 0, 'S.r': 0} for face in state['plan'].get('source_faces', [])}
             for line in state['routes']}
    for key, started in state.get('starts', {}).items():
        open_units.append(started)
        if not adaptive or started.get('required'):
            issues.append(key + ' started but not completed or retired')
    checks = {}
    def checked(reference):
        if not verify_evidence:
            return True
        if adaptive and reference.get('public_result'):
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
        elif (('adoption_evidence' in unit and not checked(unit['adoption_evidence']))
              or not all(checked(item['evidence']) and
                          (not item['evidence'].get('public_result') or
                           sha256(item['result'].encode()).hexdigest() == item['evidence']['sha256'])
                          for item in unit['observations'])
              or ('evidence' in unit['effect'] and not checked(unit['effect']['evidence']))):
            issues.append(f"{unit['line']} {unit['kind']} {unit['id']} evidence changed since it was recorded")
        elif fifth and unit['kind'] in ('S.n', 'S.r'):
            if unit['kind'] == 'S.r':
                parent = state['units'].get(f"{unit['line']}:S.n:{unit['source_id']}")
                if not parent or parent.get('abandoned') or parent.get('face') != unit['face']:
                    issues.append(f"{unit['id']} lost its source parent, retire or repeat this review")
                    continue
            faces[unit['line']][unit['face']][unit['kind']] += 1
            unit_count[unit['line']][unit['kind']] += 1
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
        elif fifth and package.get('decision_basis') != basis(root, state, line):
            issues.append(f'{line} Main decision changed, apply it to the candidate')
        elif package.get('parameters') != codex_plan.line_parameters(state['plan']):
            issues.append(f'{line} needs the current calibrated parameters')
        if adaptive:
            issues.extend(codex_research.remaining(state, line, package))
        targets = {key: limits.get(key, 0) for key in ('N', 'R', 'D', 'V')}
        if fifth:
            from .codex_session import _artifact_ref
            if package.get('candidate_ref'):
                try:
                    if _artifact_ref(Path(package['candidate'])) != package['candidate_ref']:
                        issues.append(line + ' candidate bytes changed since Main selected it')
                except (OSError, ValueError):
                    issues.append(line + ' candidate is unavailable')
            for face, observed in faces[line].items():
                for name in ('n', 'r'):
                    target = limits['S'].get(name, 0)
                    if observed['S.' + name] < target:
                        issues.append(f"{line} {face} S.{name} {observed['S.' + name]}/{target}")
        else:
            targets.update({'S.n': parameters['S']['n'], 'S.r': parameters['S']['r']})
        issues.extend(f'{line} {key} {unit_count[line][key]}/{target}'
                      for key, target in targets.items() if unit_count[line][key] < target)
    if unit_count['F'] < limits.get('F', 0):
        issues.append(f"F {unit_count['F']}/{limits['F']}")
    if parameters['M'] > 1 and state['main_selection'] is None:
        issues.append('Compare the actual complete Main candidates and record the selection')
    elif state['main_selection'] is not None and not checked(state['main_selection']['evidence']):
        issues.append('The recorded comparison of Main candidates changed')
    if fifth and state['main_selection'] and state['main_selection'].get('candidates') != comparison(root, state):
        issues.append('Compare current route candidates again after their last change')
    for key, limit in state['plan']['exclusions'].items():
        if not checked(limit['evidence']):
            issues.append(f'{key} exclusion evidence changed since calibration')
    issues.extend(f'Collaboration {job} needs a current observed outcome and Main decision'
                  for job, value in state['collaborations'].items() if value['disposition'] is None)
    issues.extend(f'Collaboration {job} outcome evidence changed' for job, value in state['collaborations'].items()
                  if value['disposition'] and 'evidence' in value['disposition']
                  and not checked(value['disposition']['evidence']))
    if adaptive:
        for key, job in state['collaborations'].items():
            disposition = job.get('disposition') or {}
            if job.get('purpose') == 'editor' and disposition.get('outcome') == 'adopted':
                from .codex_presentation import selected_draft
                try:
                    if disposition['editor_draft'] != selected_draft(root, state):
                        issues.append('Reconsider presentation suggestions against the selected draft: ' + key)
                except (ValueError, OSError):
                    issues.append('Select the current draft for presentation review: ' + key)
    if parameters['U']:
        from .codex_foundation import load_foundation
        path = root / 'foundation.json'
        foundation = load_foundation(root) if path.is_file() else {}
        if not foundation.get('intent_review'):
            issues.append('U=1 requires the actual additional intent review')
    issues.extend(_hard_clock(metadata, parameters, state['routes']))
    return {'plan': state['plan'], 'revision': state['revision'], 'routes': state['routes'],
            **({'decisions': state['decisions'], 'next_research': codex_research.next_work(state)} if adaptive else {}),
            'unit_count': unit_count, 'collaborations': state['collaborations'],
            'main_selection': state['main_selection'], 'open_units': open_units, 'closure_issues': issues,
            **({'line_tokens': candidates(root, state), 'source_faces': faces,
                'evidence_basis': 'Host journal receipts and task artifacts, with substantive decisions by Main'}
               if fifth else {'evidence_basis': 'bound work and host declarations; Main still assesses substantive validity'})}


def preview(root: Path) -> dict:
    root, metadata = _session(root)
    if not fifth_generation(metadata['P_run']):
        raise ValueError('A task-derived opportunity review requires DIGR 5')
    life = require_active(root, projected=False)
    plan = codex_plan.opportunities(root, metadata, life)
    if autonomous_generation(metadata['P_run']):
        plan['authority'] = 'EXECUTING'
        plan['role_request'] = 'Use distinct independent workers for selected D, V and C roles'
        plan['preset_explicit'] = bool(metadata['parameter_selection'].get('preset_explicit') or life.get('research_preset'))
    selection = _selection(root, metadata, life)
    plan['source_explicit'] = selection['requirements']
    if selection['F'] is not None:
        plan['source_explicit']['F'] = selection['F']
    if autonomous_generation(metadata['P_run']):
        for name in ('X','C','U'):
            if selection[name].get('input_explicit'):
                plan['source_explicit'][name] = selection[name]['value']
        plan['user_collaboration'] = selection['collaboration']
    if addon_generation(metadata['P_run']):
        plan['addons'] = catalog()
    return plan



def brief(root, supplied):
    """Construct a blind assignment from the open question, without a Main answer."""
    import json
    root, metadata = _session(root)
    state = require_current(root, metadata, require_active(root))
    line, kind = supplied.get('line'), supplied.get('kind')
    if not sixth_generation(metadata['P_run']) or line not in state['routes'] or kind not in ('D', 'V'):
        raise ValueError('Select a current L4 research line and D or V')
    if state['plan']['parameters'][kind] == 0:
        raise ValueError('Choose an active research responsibility')
    unit = _identifier('unit id', supplied.get('id'))
    actor = _identifier('worker', supplied.get('actor'))
    ref = _identifier('dispatch id', supplied.get('dispatch_ref'))
    if actor in {r['actor'] for r in state['routes'].values()}:
        raise ValueError('The independent worker needs its own identity')
    assignment = dict(task_uuid=metadata['task_uuid'], P_run=metadata['P_run'], role=kind,
                      dispatch_ref=ref, work=f'{line}:{kind}:{unit}')
    task = text('independently answerable question', supplied.get('question'))
    message = 'DIGR-WORK ' + json.dumps(assignment, separators=(',', ':')) + '\n' + task + '\n'
    message += codex_research.PROMPTS[kind] + ' 先形成自己的解释。报告依据、条件和可能改变的决定。'
    return {'task_name': actor, 'fork_turns': 'none', 'message': message, 'dispatched': False,
            'dispatch': dict(line=line, kind=kind, id=unit, actor=actor, context='/root/' + actor,
                             formation='independent', dispatch_ref=ref, question=task)}
