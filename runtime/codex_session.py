"""Resumable Codex work lines and explicitly bounded activity facts.

This is a file utility, not an agent executor, scheduler, semantic approval gate
or attestation service. Each line owns its work and candidate. New sessions
only locate a shared, run-scoped Begin/End journal; no live timer is carried.
The model initializes complete parameters and judges N/R/D/V responsibilities;
the helper preserves those declarations and merges observed clock intervals.

A legacy Windows live-process anchor establishes a common monotonic clock domain. It
does not establish continuous task activity. Only an explicit end/checkpoint
with caller-declared continuity closes an activity interval. Recovery discards
the open tail, preserving earlier closed intervals and the gap itself.
"""
from __future__ import annotations

from .codex_decision import serialized

from collections import defaultdict
import ctypes
from ctypes import wintypes
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
import socket
import sys
import time
from typing import Any, Iterable, Mapping
import uuid

from .codex_workbench import context_packet, create_workbench
from .codex_presets import merge_explicit_parameters
from .codex_modes import sixth_generation
from .duration import parse_canonical_duration_seconds
from .validation import require_binary, require_nonempty_text, require_nonnegative_int
from .codex_modes import continuous_generation, execution_mode, governed_generation, mode_contract

FORMAT = 'digr-codex-session-1'
MANAGED_FORMAT = 'digr-codex-session-2'
VISIT_FORMAT = 'digr-codex-session-3'
ACTIVITY_STATES = frozenset({'MAIN', 'SOURCE', 'D_EXCLUSIVE', 'V_EXCLUSIVE', 'META', 'IDLE'})
_LINE_ID = re.compile(r'M[0-9]{2,}')
_PROCESS_SESSION = uuid.uuid4().hex
_PARAMETER_KEYS = frozenset({'N', 'T', 'R', 'B', 'S', 'D', 'V', 'L'})
TASK_PARAMETERS_FORMAT = 'digr-codex-task-parameters-1'


def formal_task_parameters(p_run: str) -> bool:
    version = re.fullmatch(r'(\d+)\.(\d+)\.(\d+)@[0-9a-f]{40}', p_run)
    return bool(version and tuple(map(int, version.groups())) >= (1, 5, 0))


def court_mode_parameter(p_run: str) -> bool:
    """Binary task-scoped C is new in 1.6; never reinterpret an older pin."""
    version = re.fullmatch(r'(\d+)\.(\d+)\.(\d+)@[0-9a-f]{40}', p_run)
    return bool(version and tuple(map(int, version.groups())) >= (1, 6, 0))


def _read_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(value, dict):
        raise ValueError(f'expected a JSON object: {path}')
    return value


def _write_json(path: Path, value: Mapping[str, Any], *, new: bool = False) -> None:
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + '\n'
    if new:
        with path.open('x', encoding='utf-8', newline='\n') as stream:
            stream.write(raw)
    else:
        # One owner per file. Replacement prevents readers from seeing a
        # half-written status; this is not a multi-writer compare-and-swap.
        replacement = path.with_name(path.name + '.new-' + uuid.uuid4().hex)
        with replacement.open('x', encoding='utf-8', newline='\n') as stream:
            stream.write(raw)
        replacement.replace(path)


def _session(root: Path) -> tuple[Path, dict[str, Any]]:
    root = Path(root).resolve()
    metadata = _read_json(root / 'session.json')
    if metadata.get('format') not in {FORMAT, MANAGED_FORMAT, VISIT_FORMAT}:
        raise ValueError('unsupported Codex session format')
    from .codex_modes import validate_executor
    validate_executor(metadata['P_run'])
    from .codex_lifecycle import requires_lifecycle
    if requires_lifecycle(metadata) and metadata.get('format') not in {MANAGED_FORMAT, VISIT_FORMAT}:
        raise ValueError('0.8+ managed session requires format-2; legacy writers cannot bypass lifecycle')
    raw = (root / 'REQUEST.txt').read_bytes()
    if sha256(raw).hexdigest() != metadata.get('request_sha256'):
        raise ValueError('frozen original request changed')
    return root, metadata


def _line_dir(root: Path, line_id: str) -> Path:
    if not isinstance(line_id, str) or not _LINE_ID.fullmatch(line_id):
        raise ValueError('line id must be M01, M02, ...')
    root = Path(root).resolve()
    path = (root / 'lines' / line_id).resolve()
    if not path.is_relative_to(root / 'lines'):
        raise ValueError('line path escapes the session')
    return path


def _duration(value: object, name: str) -> None:
    # Numeric API values have the explicit unit seconds. This is not parsing a
    # bare-number DIGR invocation; strings must carry duration semantics.
    if type(value) in (int, float):
        if not math.isfinite(value) or value < 0:
            raise ValueError(f'{name} seconds must be finite and non-negative')
    else:
        seconds = parse_canonical_duration_seconds(value)
        if not math.isfinite(seconds):
            raise ValueError(f'{name} duration must be finite')


def _parameters(parameters: Mapping[str, Any], *, p_run: str = '2.4.2@' + '0' * 40) -> dict[str, Any]:
    if not isinstance(parameters, Mapping) or set(parameters) != _PARAMETER_KEYS:
        raise ValueError('provide complete N/T/R/B/S(n,t,r,b)/D/V/L for this line')
    nested = parameters['S']
    if not isinstance(nested, Mapping) or set(nested) != {'n', 't', 'r', 'b'}:
        raise ValueError('S must contain exactly n/t/r/b')
    for key in ('N', 'R', 'D', 'V'):
        require_nonnegative_int(key, parameters[key])
    for key in ('n', 'r'):
        require_nonnegative_int('S.' + key, nested[key])
    require_binary('B', parameters['B'])
    require_binary('S.b', nested['b'])
    _duration(parameters['T'], 'T')
    _duration(nested['t'], 'S.t')
    execution_mode(parameters['L'], continuous=continuous_generation(p_run), l4_only=sixth_generation(p_run))
    return json.loads(json.dumps(parameters, ensure_ascii=False, allow_nan=False))


def _line_explicit_parameters(session: Mapping[str, Any]) -> Mapping[str, Any]:
    explicit = session['explicit_parameters']
    baseline = (session.get('parameter_selection') or {}).get('preference_baseline', {})
    if formal_task_parameters(session['P_run']):
        from .codex_collaboration import u0_council_parameter
        task_keys = {'X', 'F', 'C'} if court_mode_parameter(session['P_run']) else {'X', 'F'}
        if u0_council_parameter(session['P_run']):
            task_keys.add('U')
        return {key: value for key, value in explicit.items() if key not in task_keys}
    if 'F' in baseline:
        return {key: value for key, value in explicit.items() if key != 'F'}
    return explicit


def _current_requirements(root: Path, session: Mapping[str, Any], lifecycle=None) -> dict:
    explicit = dict(_line_explicit_parameters(session))
    if continuous_generation(session['P_run']):
        from .codex_lifecycle import load_lifecycle
        if lifecycle is None:
            lifecycle = load_lifecycle(root, projected=False)
        for revision in lifecycle.get('line_parameter_revisions', []):
            if lifecycle['seen_source_refs'].get(revision['source_ref']) != {
                    'message_id': revision['message_id'], 'sha256': revision['sha256']}:
                raise ValueError('parameter revision lacks its actual handled user source')
            for key, value in revision['parameters'].items():
                explicit[key] = {**explicit.get('S', {}), **value} if key == 'S' else value
        if sixth_generation(session['P_run']) and lifecycle.get('source_policy') == 'off':
            explicit['S'] = {'n': 0, 'r': 0, 't': 0, 'b': 0}
    return explicit


def _requirement_differences(root: Path, session: Mapping[str, Any], values: Mapping[str, Any], reasons) -> list:
    differences = _differences(_current_requirements(root, session), values, reasons)
    def seconds(value):
        return float(value) if type(value) in (int, float) else parse_canonical_duration_seconds(value)
    result = []
    for item in differences:
        if item['parameter'] in {'T', 'S.t'}:
            try:
                if seconds(item['explicit']) == seconds(item['effective']):
                    continue
            except (ValueError, TypeError, OverflowError):
                pass
        result.append(item)
    return result


def _differences(explicit: Mapping[str, Any], actual: Mapping[str, Any],
                 reasons: Mapping[str, str] | None = None) -> list[dict[str, Any]]:
    reasons = dict(reasons or {})
    result = []
    for key, expected in explicit.items():
        if key == 'M':
            continue
        supplied = actual.get(key)
        if key == 'S' and isinstance(expected, Mapping):
            for nested, value in expected.items():
                current = supplied.get(nested) if isinstance(supplied, Mapping) else None
                if current != value:
                    name = 'S.' + nested
                    result.append({'parameter': name, 'explicit': value, 'effective': current,
                                   'reason': reasons.get(name)})
        elif supplied != expected:
            result.append({'parameter': key, 'explicit': expected, 'effective': supplied,
                           'reason': reasons.get(key)})
    # Preserve explicit values and expose differences. Their permissibility is
    # determined by P_run and the user's actual steering, not by this record.
    return result


def windows_process_anchor(pid: int) -> dict[str, Any]:
    """Verify one explicit live PID and creation identity; never scan for hosts."""
    if sys.platform != 'win32':
        raise OSError('Windows process anchors are unavailable on this platform')
    require_nonnegative_int('anchor_pid', pid)
    if pid == 0:
        raise ValueError('anchor_pid must be positive')
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
    kernel.OpenProcess.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel.GetProcessTimes.argtypes = (wintypes.HANDLE,) + (ctypes.POINTER(wintypes.FILETIME),) * 4
    kernel.GetProcessTimes.restype = wintypes.BOOL
    kernel.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
    kernel.WaitForSingleObject.restype = wintypes.DWORD
    handle = kernel.OpenProcess(0x1000 | 0x100000, False, pid)
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        if kernel.WaitForSingleObject(handle, 0) != 0x102:
            raise OSError('anchor process is no longer alive')
        created, exited, kernel_time, user_time = (wintypes.FILETIME() for _ in range(4))
        if not kernel.GetProcessTimes(handle, ctypes.byref(created), ctypes.byref(exited),
                                      ctypes.byref(kernel_time), ctypes.byref(user_time)):
            raise ctypes.WinError(ctypes.get_last_error())
        return {'kind': 'windows-live-process', 'host': socket.gethostname(), 'pid': pid,
                'creation_100ns': (created.dwHighDateTime << 32) | created.dwLowDateTime,
                'selection_basis': 'explicit-pid; caller identifies the appropriate host'}
    finally:
        kernel.CloseHandle(handle)


def capture_clock(anchor: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Read real boundaries; missing clock identity stays unknown and nonfatal."""
    wall = time.time_ns()
    try:
        if sys.platform == 'win32' and anchor is not None:
            identity = windows_process_anchor(anchor['pid'])
            if identity != dict(anchor):
                raise OSError('live host anchor identity changed')
        elif sys.platform.startswith('linux'):
            boot_id = Path('/proc/sys/kernel/random/boot_id').read_text(encoding='utf-8').strip()
            if not boot_id:
                raise OSError('Linux boot identity is empty')
            identity = {'kind': 'linux-boot', 'host': socket.gethostname(), 'boot_id': boot_id}
        else:
            identity = {'kind': 'same-process-only', 'session': _PROCESS_SESSION}
        domain = sha256(json.dumps({'provider': 'python-monotonic-ns', 'identity': identity},
                                  sort_keys=True).encode('utf-8')).hexdigest()
        return {'provider': 'python-monotonic-ns', 'domain': domain, 'identity': identity,
                'monotonic_ns': time.monotonic_ns(), 'wall_ns': time.time_ns(),
                'clock_basis': 'tool-observed/' + identity['kind']}
    except (KeyError, TypeError, ValueError, OSError) as exc:
        return {'provider': 'python-monotonic-ns', 'domain': None, 'monotonic_ns': None,
                'wall_ns': wall, 'clock_basis': 'unavailable', 'reason': str(exc)}


def create_session(root: Path, *, request: Path, p_run: str,
                   decisions: Path | None = None, explicit_parameters: Mapping[str, Any] | None = None,
                   anchor_pid: int | None = None, m_target: int | None = None,
                   require_foundation: bool | None = None,
                   visits_path: Path | None = None, run_id: str | None = None,
                   destinations: Path | None = None) -> dict[str, Any]:
    """Prepare storage from an already-acquired P_run; do not start execution."""
    if not isinstance(p_run, str) or not re.fullmatch(r'[^@\s]+@[0-9a-f]{40}', p_run):
        raise ValueError('P_run must be version@full-40-character-SHA')
    from .codex_modes import validate_executor
    validate_executor(p_run)
    root, request = Path(root).resolve(), Path(request).resolve()
    raw = request.read_bytes()
    if not raw.decode('utf-8-sig').strip():
        raise ValueError('original request is empty')
    explicit = dict(explicit_parameters or {})
    version = re.fullmatch(r'(\d+)\.(\d+)\.(\d+)', p_run.split('@', 1)[0])
    profile_requires_foundation = bool(version and tuple(map(int, version.groups())) >= (0, 7, 0))
    profile_requires_lifecycle = bool(version and tuple(map(int, version.groups())) >= (0, 8, 0))
    profile_uses_visits = bool(version and tuple(map(int, version.groups())) >= (0, 8, 1))
    profile_uses_delivery = bool(version and tuple(map(int, version.groups())) >= (0, 9, 0))
    profile_uses_consult = bool(version and tuple(map(int, version.groups())) >= (0, 10, 0))
    if destinations is not None and not profile_uses_delivery:
        raise ValueError('X target configuration belongs to 0.9+ new sessions; keep old pins unchanged')
    if not profile_uses_visits and (visits_path is not None or run_id is not None):
        raise ValueError('shared visit configuration belongs to 0.8.1+ new sessions; keep old pins unchanged')
    invocation = None
    if profile_requires_lifecycle:
        from .codex_profile import classify_invocation
        invocation = classify_invocation(raw.decode('utf-8-sig'), p_run=p_run)
        if invocation['classification'] != 'EXECUTING':
            raise ValueError('new managed session requires an EXECUTING original request; ordinary correction/help cannot create it')
        if invocation['invocation_key'] == 'DIGRC' and not profile_uses_consult:
            raise ValueError('DIGRC requires an acquired 0.10+ pin; old task semantics are unchanged')
    parameter_selection = None
    if invocation and profile_uses_consult:
        preferences = invocation.get('depth_preferences')
        parameter_selection = preferences or invocation['depth_defaults']
        if preferences is not None:
            if formal_task_parameters(p_run) and 'X' in explicit and 'X' not in preferences['explicit_overrides']:
                raise ValueError('X selection must come from the original user header, not an added parameter record')
            from .codex_collaboration import CONTENT_MODEL_PARAMETERS, per_model_content_policy, u0_council_parameter
            if per_model_content_policy(p_run) and any(
                    isinstance(key, str) and key.casefold() in {name.casefold() for name in CONTENT_MODEL_PARAMETERS}
                    for key in explicit):
                raise ValueError('Content model authorization must come from the actual invocation header')
            if u0_council_parameter(p_run) and 'U' in explicit and 'U' not in preferences['explicit_overrides']:
                raise ValueError('U must come from the actual user invocation header')
            if court_mode_parameter(p_run) and 'C' in explicit and 'C' not in preferences['explicit_overrides']:
                raise ValueError('C selection must come from the original user header, not an added parameter record')
            if sixth_generation(p_run) and merge_explicit_parameters(preferences['explicit_overrides'], explicit) != preferences['explicit_overrides']:
                raise ValueError('Use the actual header for hard parameters and the plan for estimates')
            explicit = merge_explicit_parameters(preferences['explicit_overrides'], explicit)
            if 'F' in preferences['preference_baseline'] and 'F' in explicit:
                require_nonnegative_int('F', explicit['F'])
            if formal_task_parameters(p_run) and 'X' in explicit:
                require_binary('X', explicit['X'])
            if court_mode_parameter(p_run) and 'C' in explicit:
                require_binary('C', explicit['C'])
            if u0_council_parameter(p_run) and 'U' in explicit:
                require_binary('U', explicit['U'])
        else:
            # Historical pins recorded an explicitly named tier as declarations.
            chosen = dict(parameter_selection['parameters']) if parameter_selection['preset_explicit'] else {}
            parsed = parameter_selection['parsed_overrides']
            for key, value in parsed.items():
                if key in explicit and explicit[key] != value:
                    raise ValueError('explicit parameter record conflicts with original header: ' + key)
            for values in (parsed, explicit):
                for key, value in values.items():
                    if key == 'S' and isinstance(value, Mapping):
                        chosen.setdefault('S', {}).update(value)
                    else:
                        chosen[key] = value
            explicit = chosen
    if require_foundation is None:
        require_foundation = profile_requires_foundation
    if type(require_foundation) is not bool:
        raise TypeError('require_foundation must be boolean')
    if profile_requires_foundation and not require_foundation:
        raise ValueError('Codex 0.7+ sessions require the task foundation; old sessions retain their actual state')
    explicit = json.loads(json.dumps(explicit, ensure_ascii=False, allow_nan=False))
    target = explicit.get('M', 1) if m_target is None else m_target
    if parameter_selection and 'preference_baseline' in parameter_selection and 'M' in explicit and target != explicit['M']:
        raise ValueError('M target conflicts with explicit parameter record')
    require_nonnegative_int('M target', target)
    if target < 1:
        raise ValueError('M target must be at least 1')
    decisions = Path(decisions).resolve() if decisions is not None else None
    if decisions is not None and not decisions.is_file():
        raise ValueError('decisions must reference an existing shared text file')
    anchor, clock_issue = None, None
    if anchor_pid is not None:
        try:
            anchor = windows_process_anchor(anchor_pid)
        except (ValueError, TypeError, OSError) as exc:
            clock_issue = str(exc)
    metadata = {'format': MANAGED_FORMAT if profile_requires_lifecycle else FORMAT, 'P_run': p_run, 'M_target': target,
                'request_origin': request.as_posix(), 'request_sha256': sha256(raw).hexdigest(),
                'decisions': decisions.as_posix() if decisions is not None else None,
                'explicit_parameters': explicit, 'clock_anchor': anchor, 'clock_issue': clock_issue,
                'created_wall_ns': time.time_ns(), 'execution_started_by_helper': False,
                'foundation_required': require_foundation}
    if version and tuple(map(int, version.groups())) >= (0, 16, 0):
        # Storage locations may change during recovery. This identity is born
        # once with the task and is preserved with its frozen session record.
        metadata['task_uuid'] = uuid.uuid4().hex
    if profile_requires_lifecycle:
        metadata['lifecycle_required'] = True
        metadata['initial_invocation'] = {key: invocation[key] for key in ('classification', 'route_key', 'reason')}
        metadata['initial_invocation'].update({key: invocation[key] for key in
            ('invocation_key', 'addon_hint', 'addon_selection') if key in invocation})
        metadata['invocation_basis'] = 'structure only; repository acquisition is an upstream obligation'
    if profile_uses_consult and invocation:
        metadata['execution_profile'] = {
            'mode': 'CONSULT' if invocation['consult_selection'] else 'NATIVE',
            'native_responsibilities': 'N/R/D/V/L/M remain Codex-owned',
            'consult_role': 'higher-priority subjective guidance under equal actual conditions'
                            if invocation['consult_selection'] else None,
        }
        if tuple(map(int, version.groups())) >= (0, 11, 0) and invocation.get('addon_selection') == 'paper':
            metadata['execution_profile'].update(
                paper_authoring_contract='sonnet-native-v1',
                consult_role='Sonnet-native content driving for the selected paper')
        metadata['parameter_selection'] = parameter_selection
        from . import codex_collaboration
        if codex_collaboration.unified(p_run):
            metadata['execution_profile'] = {
                'mode': 'DIGR', 'native_responsibilities': 'N/R/D/V/L/M remain Codex-owned',
                'collaboration_selection': 'ACTUAL_REQUEST_MODEL_AND_SCOPE',
                'consult_role': 'Derived for the current actual collaborator and content scope',
                'legacy_invocation_key': invocation['invocation_key'], 'fee_authorization': False,
            }
            if 'claude_selection' in invocation:
                metadata['initial_invocation'].update({key: invocation[key] for key in
                    ('task_separator', 'claude_selection', 'work_profile', 'content_model_ceilings_usd', 'council_disabled')
                    if key in invocation})
                metadata['execution_profile']['claude_selection'] = invocation['claude_selection']
            if 'work_profile' in invocation:
                metadata['execution_profile']['work_profile'] = invocation['work_profile']
            if codex_collaboration.layered_policy(p_run):
                metadata['execution_profile']['native_model_selection'] = 'ACTIVE_CODEX_SETTINGS'
                metadata['execution_profile'].pop('fee_authorization', None)
                council_disabled = invocation.get('council_disabled', False)
                if codex_collaboration.standing_claude_budget_policy(p_run):
                    per_model_content = codex_collaboration.per_model_content_policy(p_run)
                    metadata['execution_profile']['initial_fee_basis'] = (
                        'COUNCIL_AND_SELECTED_CONTENT_MODEL_LIMITS' if per_model_content else 'STANDING_CLAUDE_LAYER_LIMITS')
                    if council_disabled:
                        metadata['execution_profile']['initial_fee_basis'] = 'SELECTED_CONTENT_MODEL_LIMITS'
                    metadata['execution_profile']['initial_claude_layer_ceilings_usd'] = {
                        layer: ceiling for layer, ceiling in codex_collaboration.layer_ceilings(p_run).items()
                        if (layer == 'COUNCIL' and not council_disabled
                            or layer != 'COUNCIL' and invocation['claude_selection'] == 'ALLOW')
                    }
                    if per_model_content:
                        metadata['execution_profile']['initial_content_model_ceilings_usd'] = (
                            invocation['content_model_ceilings_usd'])
                else:
                    metadata['execution_profile']['initial_fee_basis'] = (
                        'COUNCIL_WALLET_ONLY' if invocation['claude_selection'] == 'COUNCIL_ONLY'
                        else 'USER_BUDGET_DECISION')
                if (codex_collaboration.first_opinion_policy(p_run) and not council_disabled
                        and invocation['claude_selection'] == codex_collaboration.COUNCIL_ONLY):
                    metadata['execution_profile']['first_opinion'] = {
                        'when': 'BEFORE_AN_OPEN_MATERIAL_DECISION',
                        'purpose': codex_collaboration.FIRST_OPINION_PURPOSE,
                        'max_reservations_in_use_per_task': (
                            len(codex_collaboration.external_models(p_run))
                            if codex_collaboration.parallel_external_policy(p_run) else 1),
                        'ceiling_usd': codex_collaboration.layer_ceilings(p_run)['COUNCIL'],
                        'scope': 'host evaluates the opportunity; current lifecycle and wallet govern sending',
                    }
    if profile_uses_delivery:
        from .codex_delivery import resolve_policy
        selection = invocation['delivery_selection']
        registry, registry_ref = (read_delivery_registry(destinations)
                                  if selection['mode'] == 'external' else (None, None))
        policy = resolve_policy(selection, registry)
        metadata.update(delivery_contract='x-files-v1', delivery_selection=selection,
                        initial_delivery_policy=policy, delivery_registry_origin=registry_ref)
        metadata['initial_invocation'].update({key: invocation[key] for key in
            ('parameter_text', 'execution_parameter_text', 'delivery_selection')})
        if formal_task_parameters(p_run):
            metadata['task_parameter_contract'] = TASK_PARAMETERS_FORMAT
            metadata['initial_invocation']['delivery_explicit'] = invocation['delivery_explicit']
    if profile_uses_visits:
        if visits_path is None:
            configured = os.environ.get('DIGR_VISITS_PATH')
            codex_data = os.environ.get('CODEX_HOME')
            if not configured and not codex_data:
                raise ValueError('set --visits or DIGR_VISITS_PATH/CODEX_HOME for the shared file')
            visits_path = Path(configured) if configured else Path(codex_data) / 'digr-codex' / 'visits.jsonl'
        metadata['format'] = VISIT_FORMAT
        metadata['visit_clock'] = {'path': str(Path(visits_path).absolute()),
                                   'run_id': require_nonempty_text('visit run id', run_id or uuid.uuid4().hex)}
        from .codex_response import ERROR_REPORT_SCHEMA, ordered_error_policy
        metadata['return_schema'] = 4 if continuous_generation(p_run) else ERROR_REPORT_SCHEMA if ordered_error_policy(p_run) else 2
    if continuous_generation(p_run):
        metadata['execution_mode'] = mode_contract(execution_mode(explicit.get('L', 4), continuous=True, l4_only=sixth_generation(p_run)))
        if governed_generation(p_run):
            metadata['execution_mode']['collaboration'] = 'SOURCE_BOUND_ROLE_PLAN'
    root.mkdir(parents=True, exist_ok=False)
    (root / 'lines').mkdir()
    (root / 'common').mkdir()
    (root / 'REQUEST.txt').write_bytes(raw)
    _write_json(root / 'session.json', metadata, new=True)
    if profile_requires_lifecycle:
        from .codex_lifecycle import initialize_lifecycle
        initialize_lifecycle(root, metadata)
    if formal_task_parameters(p_run):
        reference = parameter_selection['preference_baseline']
        from .codex_collaboration import u0_council_parameter
        keys = ('X', 'F', 'C') if court_mode_parameter(p_run) else ('X', 'F')
        if u0_council_parameter(p_run):
            keys += ('U',)
        initial = {'format': TASK_PARAMETERS_FORMAT, 'P_run': p_run,
                   'reference': {key: reference[key] for key in keys},
                   'parameters': {'F': (explicit.get('F', 0) if continuous_generation(p_run)
                                        and not governed_generation(p_run) else explicit.get('F'))},
                   'input_explicit': {'F': 'F' in explicit},
                   'explicit_parameters': {key: explicit[key] for key in ('F',) if key in explicit},
                   'parameter_reasons': {'F': 'Original user declaration'} if 'F' in explicit else {},
                   'changes': [], 'updated_wall_ns': time.time_ns(),
                   'scope': 'Task-wide F target; X is read from the current source-bound delivery policy'}
        _write_json(root / 'task-parameters.json', initial, new=True)
    return metadata


def set_main_target(root: Path, *, count: int, reason: str) -> dict[str, Any]:
    """Record the Main count inferred from the task after foundation work."""
    root, metadata = _session(root)
    if governed_generation(metadata['P_run']):
        raise ValueError('The current execution plan sets the actual M routes')
    if 'preference_baseline' not in (metadata.get('parameter_selection') or {}):
        raise ValueError('main-target requires the task-inference profile; use the original pin for older tasks')
    from .codex_lifecycle import require_active
    require_active(root)
    require_nonnegative_int('M target', count)
    if count < 1:
        raise ValueError('M target must be at least 1')
    explicit = _current_requirements(root, metadata) if continuous_generation(metadata['P_run']) else metadata['explicit_parameters']
    if 'M' in explicit and count != explicit['M']:
        raise ValueError('M target conflicts with explicit parameter record')
    reason = require_nonempty_text('Main target reason', reason)
    decision = {'M_target': count, 'M_target_reason': reason}
    # Paper registration and clock updates own fields in session.json.
    _write_json(root / 'main-target.json', decision)
    return {**metadata, **decision}


def _effective_main_target(root: Path, metadata: dict[str, Any]) -> dict[str, Any]:
    if governed_generation(metadata['P_run']):
        from .codex_governance import current
        state = current(root, metadata)
        if state is not None:
            return {**metadata, 'M_target': len(state['routes']), 'M_target_reason': state['plan']['reason']}
    if 'preference_baseline' in (metadata.get('parameter_selection') or {}):
        path = root / 'main-target.json'
        if path.is_file():
            decision = _read_json(path)
            return {**metadata, 'M_target': decision['M_target'],
                    'M_target_reason': decision['M_target_reason']}
    return metadata


def read_delivery_registry(path: Path | None = None, *, required: bool = True) -> tuple[dict | None, dict | None]:
    """Resolve only a local nonsecret target map; callers freeze the result.

    Registry edits are not task edits. An existing task must use its saved
    policy rather than reopening this file during each send.
    """
    if path is None:
        data_home = os.environ.get('CODEX_HOME')
        path = Path(data_home) / 'digr-codex/destinations.json' if data_home else None
    if path is None or not Path(path).is_file():
        if required:
            raise ValueError('X target registry is unavailable; configure --destinations or CODEX_HOME/digr-codex/destinations.json')
        return None, None
    path = Path(path).resolve()
    raw = path.read_bytes()
    value = json.loads(raw.decode('utf-8-sig'))
    if not isinstance(value, dict):
        raise ValueError('X target registry must be a JSON object')
    return value, {'path': path.as_posix(), 'sha256': sha256(raw).hexdigest(),
                   'scope': 'origin only; resolved policy is frozen in the task'}


def task_delivery_policy(root: Path) -> dict | None:
    """Return the task's selected policy, never the latest global default."""
    root, metadata = _session(root)
    if metadata.get('delivery_contract') != 'x-files-v1':
        return None
    from .codex_lifecycle import load_lifecycle
    lifecycle = load_lifecycle(root)
    return json.loads(json.dumps(lifecycle.get('delivery_policy', metadata['initial_delivery_policy'])))


def _governed_f_choice(raw: Mapping, life: Mapping) -> Mapping:
    source = life.get('governed_F_source', {})
    revisions = [item['user_revision_input'] for item in raw.get('changes', []) if item.get('user_revision_input')]
    if revisions and revisions[-1]['message_id'] > source.get('message_id', -1):
        return {**revisions[-1], 'value': raw['explicit_parameters']['F']}
    return source


def task_parameters(root: Path) -> dict[str, Any] | None:
    """Read effective task-wide X/F/C without promoting references to targets."""
    root, metadata = _session(root)
    if not formal_task_parameters(metadata['P_run']):
        return None
    value = _read_json(root / 'task-parameters.json')
    if value.get('format') != TASK_PARAMETERS_FORMAT or value.get('P_run') != metadata['P_run']:
        raise ValueError('task parameter state does not match the frozen task pin')
    target = value.get('parameters', {}).get('F')
    if target is not None:
        require_nonnegative_int('F', target)
    from .codex_lifecycle import load_lifecycle
    lifecycle = load_lifecycle(root)
    x_value = int(lifecycle['delivery_policy']['mode'] == 'external')
    source = lifecycle.get('x_parameter_source', {})
    result = {**value, 'parameters': {'X': x_value, 'F': target},
            'input_explicit': {**value['input_explicit'], 'X': bool(source.get('input_explicit'))},
            'X_source': json.loads(json.dumps(source)),
            'F_initialized': target is not None}
    if court_mode_parameter(metadata['P_run']):
        c_source = lifecycle.get('court_parameter_source')
        if not isinstance(c_source, dict):
            raise ValueError('1.6+ task is missing its source-bound C selection')
        require_binary('C', c_source.get('value'))
        result['parameters']['C'] = c_source['value']
        result['input_explicit']['C'] = bool(c_source.get('input_explicit'))
        result['C_source'] = json.loads(json.dumps(c_source))
    from .codex_collaboration import u0_council_parameter
    if u0_council_parameter(metadata['P_run']):
        u_source = lifecycle['u0_parameter_source']
        result['parameters']['U'] = u_source['value']
        result['input_explicit']['U'] = u_source['input_explicit']
        result['U_source'] = json.loads(json.dumps(u_source))
    if governed_generation(metadata['P_run']):
        from .codex_governance import current
        f_choice = _governed_f_choice(value, lifecycle)
        if f_choice:
            result['parameters']['F'] = f_choice['value']
            result['input_explicit']['F'] = True
            result['explicit_parameters'] = {**result['explicit_parameters'], 'F': f_choice['value']}
            result['F_source'] = dict(f_choice)
        state = current(root, metadata, lifecycle)
        if state is not None:
            inferred = state['plan']['parameters']
            result['parameters'].update(F=inferred['F'], C=inferred['C'], U=inferred['U'])
            for key in ('C', 'U'):
                if not result['input_explicit'][key]:
                    result[key + '_source'] = {'value': inferred[key], 'basis': 'CURRENT_TASK_PLAN',
                                              'plan_revision': state['revision']}
            result.update(F_initialized=True, plan_revision=state['revision'])
            if 'origins' in state['plan']:
                result.update(plan_origins=state['plan']['origins'], work_required=state['plan']['duties'])
    return result


def set_task_parameters(root: Path, *, parameters: Mapping[str, Any],
                        reasons: Mapping[str, str], user_revision: str | None = None) -> dict[str, Any]:
    """Record Main's F inference; X/C/U choices retain their user-source path."""
    root, metadata = _session(root)
    if governed_generation(metadata['P_run']) and user_revision is None:
        raise ValueError('Derive F through the current task plan')
    if not formal_task_parameters(metadata['P_run']):
        raise ValueError('task X/F parameters require 1.5+; keep older pins unchanged')
    from .codex_collaboration import u0_council_parameter
    allowed = {'X', 'F', 'C'} if court_mode_parameter(metadata['P_run']) else {'X', 'F'}
    if u0_council_parameter(metadata['P_run']):
        allowed.add('U')
    if not isinstance(parameters, Mapping) or 'F' not in parameters or set(parameters) - allowed:
        raise ValueError('task parameters require F and optionally the current X/C/U values supported by this pin')
    require_nonnegative_int('F', parameters['F'])
    if not isinstance(reasons, Mapping):
        raise TypeError('task parameter reasons must be a mapping')
    reason = require_nonempty_text('F inference or adjustment reason', reasons.get('F'))
    if user_revision is not None:
        user_revision = require_nonempty_text('user_revision', user_revision)
    from .codex_lifecycle import require_active
    lifecycle = require_active(root)
    current = task_parameters(root)
    if 'X' in parameters:
        require_binary('X', parameters['X'])
        if parameters['X'] != current['parameters']['X']:
            raise ValueError('X changes require the actual selected user input and lifecycle delivery change')
    if 'C' in parameters:
        require_binary('C', parameters['C'])
        if parameters['C'] != current['parameters']['C']:
            raise ValueError('C changes require the actual selected user input and lifecycle court choice')
    if 'U' in parameters:
        require_binary('U', parameters['U'])
        if parameters['U'] != current['parameters']['U']:
            raise ValueError('U changes require the actual selected user input and lifecycle U0 choice')
    previous, target = current['parameters']['F'], parameters['F']
    revision_input = None
    if user_revision is not None:
        message = lifecycle['current_message']
        source = message['source']
        observed = lifecycle['seen_source_refs'].get(source['source_ref'])
        if (user_revision != source['source_ref']
                or observed != {'sha256': source['sha256'], 'message_id': message['id']}
                or message['id'] != lifecycle['handled_message_id']):
            raise ValueError('F user_revision must identify the currently handled actual user source')
        from .codex_profile import classify_invocation
        selected = classify_invocation(source['text'], p_run=metadata['P_run'])
        header_f = (selected.get('depth_preferences') or {}).get('explicit_overrides', {}).get('F')
        if selected['classification'] == 'EXECUTING' and header_f is not None and target != header_f:
            raise ValueError('F revision differs from the current explicit user header')
        revision_input = {'message_id': message['id'], 'source_ref': source['source_ref'],
                          'source_sha256': source['sha256']}
    declared = current.get('explicit_parameters', {}).get('F')
    if user_revision is None and ((previous is not None and target < previous and not continuous_generation(metadata['P_run']))
                                  or (declared is not None and target < declared)):
        raise ValueError('F cannot be silently reduced after its effective target or explicit declaration')
    if previous == target and user_revision is None:
        return current
    if previous != target and revision_input is not None:
        from .codex_lifecycle import _bind_task_parameter_input
        _bind_task_parameter_input(root, source=revision_input)
    value = _read_json(root / 'task-parameters.json')
    value['parameters']['F'] = target
    value['parameter_reasons']['F'] = reason
    if user_revision is not None:
        value['explicit_parameters']['F'] = target
        value['input_explicit']['F'] = True
    value['changes'].append({'parameter': 'F', 'previous': previous, 'effective': target,
                             'reason': reason, 'user_revision': user_revision,
                             'user_revision_input': revision_input,
                             'recorded_wall_ns': time.time_ns()})
    value['updated_wall_ns'] = time.time_ns()
    _write_json(root / 'task-parameters.json', value)
    return task_parameters(root)


def create_line(root: Path, line_id: str, *, parameters: Mapping[str, Any] | None = None, owner: str | None = None,
                work: Path | None = None, parameter_reasons: Mapping[str, str] | None = None,
                corrections_topics: Iterable[str] = (), experiences: Iterable[str | Path] = ()) -> dict[str, Any]:
    """Accept this owner's complete initialization; do not clone another line."""
    root, session = _session(root)
    if governed_generation(session['P_run']):
        from .codex_governance import require_current
        from .codex_lifecycle import require_active
        from .codex_plan import line_parameters
        state = require_current(root, session, require_active(root))
        route = state['routes'].get(line_id)
        if route is None or (owner is not None and owner != route['actor']):
            raise ValueError('Create the planned line under its assigned Main actor')
        planned = line_parameters(state['plan'])
        if parameters is not None and parameters != planned:
            raise ValueError('Line parameters must match the current task-derived plan')
        owner, parameters = route['actor'], planned
    if parameters is None and continuous_generation(session['P_run']):
        if session.get('parameter_selection', {}).get('unparsed_tokens'):
            raise ValueError('interpret unresolved parameter controls before supplying this line configuration')
        actual = _current_requirements(root, session)
        parameters = {'N': 0, 'T': 0, 'R': 0, 'B': 0, 'S': {'n': 0, 't': 0, 'r': 0, 'b': 0},
                      'D': 0, 'V': 0, 'L': session['execution_mode']['L']}
        for key, value in actual.items():
            if key in parameters:
                parameters[key] = {**parameters['S'], **value} if key == 'S' else value
    if formal_task_parameters(session['P_run']) and not task_parameters(root)['F_initialized']:
        raise ValueError('complete task-wide F inference with task parameters before creating a formal work line')
    values = _parameters(parameters, p_run=session['P_run'])
    if continuous_generation(session['P_run']):
        execution_mode(values['L'], continuous=True, l4_only=sixth_generation(session['P_run']))
        expected_mode = session['execution_mode']['L']
        if values['L'] != expected_mode:
            raise ValueError('line L must match the task execution mode')
        differences = _requirement_differences(root, session, values, parameter_reasons)
        if differences:
            raise ValueError('initial parameters must preserve explicit requirements: ' + str(differences))
    if owner is not None:
        owner = require_nonempty_text('owner', owner)
    line = _line_dir(root, line_id)
    work = Path(work).resolve() if work is not None else line / 'WORK.md'
    if work.exists() and not work.is_file():
        raise ValueError('work must be an ordinary text file')
    if isinstance(corrections_topics, str) or isinstance(experiences, (str, Path)):
        raise TypeError('context selections must be explicit lists/iterables')
    topics = list(dict.fromkeys(require_nonempty_text('corrections topic', item) for item in corrections_topics))
    cases = list(dict.fromkeys(Path(item).as_posix() for item in experiences))
    package = {'line_id': line_id, 'owner': owner, 'parameters': values,
               'explicit_parameter_differences': _differences(
                   _line_explicit_parameters(session), values, parameter_reasons),
               'work': work.as_posix(), 'candidate': None, 'candidate_ref': None,
               'content_status': 'PREPARED', 'responsibility_status': 'UNVERIFIED',
               'status_basis': 'owner-declared; not verified by the helper', 'unhandled': [],
               'next_action': '本线自行选择实际问题、方法与生产路线。', 'parameter_changes': [],
               'context_selection': {'corrections_topics': topics, 'experiences': cases},
               'updated_wall_ns': time.time_ns()}
    selection = session.get('parameter_selection') or {}
    if 'preference_baseline' in selection:
        package['parameter_inference'] = {
            'basis': 'CURRENT_TASK_PLAN' if governed_generation(session['P_run']) else 'MAIN_SUPPLIED_INITIAL_PARAMETERS',
            'reasons': dict(parameter_reasons or {}),
        }
    line.mkdir(exist_ok=False)
    if not work.exists():
        work.parent.mkdir(parents=True, exist_ok=True)
        with work.open('x', encoding='utf-8', newline='\n') as stream:
            stream.write(create_workbench((root / 'REQUEST.txt').read_text(encoding='utf-8-sig')))
    _write_json(line / 'line.json', package, new=True)
    return package


def _artifact_ref(path: Path) -> dict[str, Any]:
    path = Path(path).resolve()
    if path.is_dir():
        return {'path': path.as_posix(), 'kind': 'directory', 'sha256': None,
                'scope': 'entrypoint only; no recursive content certification'}
    if not path.is_file():
        raise ValueError(f'candidate does not exist: {path}')
    digest = sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return {'path': path.as_posix(), 'kind': 'file', 'sha256': digest.hexdigest()}


@serialized
def update_line(root: Path, line_id: str, *, candidate: Path | None,
                content_status: str, responsibility_status: str, next_action: str,
                unhandled: list[str] | tuple[str, ...] = (), owner: str | None = None,
                decision_token: str | None = None) -> dict[str, Any]:
    """Save a current artifact and the author's states; no automatic completion."""
    root, metadata = _session(root)
    path = _line_dir(root, line_id) / 'line.json'
    package = _read_json(path)
    if governed_generation(metadata['P_run']):
        from .codex_governance import require_current
        from .codex_lifecycle import require_active
        life = require_active(root)
        state = require_current(root, metadata, life)
        route = state['routes'].get(line_id)
        if (route is None or owner not in (None, route['actor'])
                or (package['owner'] != route['actor'] and owner != route['actor'])):
            raise ValueError('Only the assigned Main route updates its candidate')
        from .codex_modes import fifth_generation
        if fifth_generation(metadata['P_run']):
            from .codex_decision import basis, ticket
            if decision_token != ticket(root, state, line_id):
                raise ValueError('Use the current line decision_token from governance status before submitting')
            package['decision_basis'] = basis(root, state, line_id)
        if sixth_generation(metadata['P_run']):
            from .codex_plan import line_parameters
            package['parameters'] = line_parameters(state['plan'])
        package['work_input_ref'] = life['task_input_ref']
    content_status = require_nonempty_text('content_status', content_status)
    responsibility_status = require_nonempty_text('responsibility_status', responsibility_status)
    next_action = require_nonempty_text('next_action', next_action)
    if not isinstance(unhandled, (list, tuple)):
        raise TypeError('unhandled must be a list or tuple of public pending matters')
    pending = [require_nonempty_text('unhandled item', item) for item in unhandled]
    reference = _artifact_ref(candidate) if candidate is not None else None
    package.update(candidate=reference['path'] if reference else None, candidate_ref=reference,
                   content_status=content_status, responsibility_status=responsibility_status,
                   next_action=next_action, unhandled=pending, updated_wall_ns=time.time_ns())
    if owner is not None:
        package['owner'] = require_nonempty_text('owner', owner)
    _write_json(path, package)
    return package


@serialized
def set_line_parameters(root: Path, line_id: str, *, parameters: Mapping[str, Any],
                        reasons: Mapping[str, str], user_revision: str | None = None) -> dict[str, Any]:
    """Preserve a real target adjustment without counting it as progress."""
    root, session = _session(root)
    path = _line_dir(root, line_id) / 'line.json'
    package = _read_json(path)
    values = _parameters(parameters, p_run=session['P_run'])
    if governed_generation(session['P_run']):
        from .codex_governance import require_current
        from .codex_lifecycle import require_active
        from .codex_plan import line_parameters
        state = require_current(root, session, require_active(root))
        if line_id not in state['routes'] or values != line_parameters(state['plan']):
            raise ValueError('Recalibrate the plan before changing line parameters')
    if user_revision is not None:
        user_revision = require_nonempty_text('user_revision', user_revision)
    for key in ('N', 'R', 'D', 'V'):
        if values[key] < package['parameters'][key] and user_revision is None and not continuous_generation(session['P_run']):
            raise ValueError(f'{key} cannot be silently reduced in this profile')
    if continuous_generation(session['P_run']):
        if values['L'] != session['execution_mode']['L']:
            raise ValueError('changing L requires a new task under the selected mode')
        differences = _requirement_differences(root, session, values, reasons)
        if differences:
            raise ValueError('explicit requirements need an actual user revision, not an estimate change')
        if not isinstance(reasons, Mapping) or not reasons or any(not isinstance(v, str) or not v.strip() for v in reasons.values()):
            raise ValueError('estimate changes need actual task reasons')
    if not isinstance(reasons, Mapping):
        raise TypeError('parameter adjustment reasons must be a mapping')
    changes = _differences(package['parameters'], values, reasons)
    if not changes:
        return package
    package['parameter_changes'].append({'changes': changes, 'user_revision': user_revision,
                                         'recorded_wall_ns': time.time_ns()})
    package['parameters'] = values
    package['explicit_parameter_differences'] = _differences(_line_explicit_parameters(session), values, reasons)
    package['updated_wall_ns'] = time.time_ns()
    _write_json(path, package)
    return package


def set_clock_anchor(root: Path, *, anchor_pid: int, reason: str) -> dict[str, Any]:
    """Explicitly re-anchor future boundaries; never repair or extend old work."""
    root, metadata = _session(root)
    reason = require_nonempty_text('clock anchor reason', reason)
    anchor = windows_process_anchor(anchor_pid)
    metadata.update(clock_anchor=anchor, clock_issue=None, clock_anchor_note=reason)
    _write_json(root / 'session.json', metadata)
    return anchor


def union_ns(spans: list[tuple[int, int]]) -> int:
    total, end = 0, None
    for start, stop in sorted(spans):
        if start > stop:
            raise ValueError('interval ends before it starts')
        total += max(0, stop - max(start, end if end is not None else start))
        end = max(stop, end if end is not None else stop)
    return total


def derive_activity(events: list[dict[str, Any]], *, expose_tail: bool = True) -> dict[str, Any]:
    """Reconstruct explicitly closed intervals; recovery never closes a tail."""
    active = None
    spans, gaps = [], []
    for event in events:
        action, at = event['action'], event['at']
        if action == 'begin':
            if active is not None:
                raise ValueError('open activity requires end or recover before another begin')
            if event.get('state') not in ACTIVITY_STATES:
                raise ValueError('unknown activity state')
            scope = event.get('scope', 'EXECUTION')
            if scope not in {'FOUNDATION', 'EXECUTION'}:
                raise ValueError('unknown activity scope')
            active = {'state': event['state'], 'scope': scope, 'start': at}
        elif action == 'recover':
            if active is not None:
                gaps.append({'reason': event.get('reason') or 'recovery-discarded-open-tail',
                             'start': active['start'], 'end': at})
            active = None
        elif action in {'end', 'checkpoint'}:
            if active is None:
                raise ValueError(f'{action} requires open activity')
            if event.get('declared_continuity') is not True:
                raise ValueError('closing activity needs explicit caller-declared continuity')
            start = active['start']
            comparable = (start.get('domain') is not None and start['domain'] == at.get('domain')
                          and start['provider'] == at['provider']
                          and type(start.get('monotonic_ns')) is int and type(at.get('monotonic_ns')) is int
                          and 0 <= start['monotonic_ns'] <= at['monotonic_ns'])
            if comparable:
                spans.append({'state': active['state'], 'scope': active['scope'], 'start': start, 'end': at,
                              'activity_basis': 'caller-declared-at-explicit-boundary'})
            else:
                gaps.append({'reason': 'clock-domain-or-boundary-unverifiable', 'start': start, 'end': at})
            active = {'state': active['state'], 'scope': active['scope'], 'start': at} if action == 'checkpoint' else None
        else:
            raise ValueError(f'unknown activity action: {action}')
    if expose_tail and active is not None:
        gaps.append({'reason': 'unclosed-tail-not-counted', 'start': active['start'], 'end': None})
    return {'spans': spans, 'gaps': gaps, 'active': active}


def _read_activity(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    events = []

    def invalid_constant(token: str) -> None:
        raise ValueError(f'non-finite JSON number is not a clock fact: {token}')

    for number, row in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
        try:
            value = json.loads(row, parse_constant=invalid_constant)
            if not isinstance(value, dict):
                raise ValueError('event is not an object')
            if not isinstance(value.get('at'), dict):
                raise ValueError('event clock boundary is not an object')
            events.append(value)
        except (ValueError, TypeError) as exc:
            raise ValueError(f'activity record is unreadable at {path}:{number}: {exc}') from exc
    return events


def activity(root: Path, owner: str, action: str, *, state: str | None = None,
              continued: bool = False, reason: str | None = None,
              scope: str | None = None) -> dict[str, Any]:
    """Append a genuine current boundary to this one owner's activity file."""
    root, metadata = _session(root)
    if metadata.get('visit_clock'):
        raise ValueError('this session uses a shared visit file; use visits begin/end, not the legacy owner clock')
    if owner == 'COMMON':
        folder = root / 'common'
    else:
        folder = _line_dir(root, owner)
        _read_json(folder / 'line.json')
    if type(continued) is not bool:
        raise TypeError('continued must be bool')
    if action == 'begin' and state not in ACTIVITY_STATES:
        raise ValueError('begin requires a known activity state')
    if action != 'begin' and state is not None:
        raise ValueError('state applies only to begin')
    if action != 'begin' and scope is not None:
        raise ValueError('scope applies only to begin; checkpoint inherits its actual scope')
    if action in {'begin', 'checkpoint'}:
        from .codex_lifecycle import require_active
        require_active(root)
    if action == 'begin':
        scope = scope or 'EXECUTION'
        if scope not in {'FOUNDATION', 'EXECUTION'}:
            raise ValueError('scope must be FOUNDATION or EXECUTION')
        if scope == 'EXECUTION' and state not in {'META', 'IDLE'} and metadata.get('foundation_required'):
            from .codex_foundation import require_foundation_ready
            require_foundation_ready(root, owner=owner)
    event = {'action': action, 'at': capture_clock(metadata.get('clock_anchor'))}
    if state is not None:
        event['state'] = state
        event['scope'] = scope
    if continued:
        event['declared_continuity'] = True
    if reason is not None:
        event['reason'] = require_nonempty_text('activity reason', reason)
    path = folder / 'activity.jsonl'
    events = _read_activity(path)
    if action == 'checkpoint' and metadata.get('foundation_required'):
        opened = derive_activity(events, expose_tail=False)['active']
        if opened and opened['scope'] == 'EXECUTION' and opened['state'] not in {'META', 'IDLE'}:
            from .codex_foundation import require_foundation_ready
            require_foundation_ready(root, owner=owner)
    derive_activity(events + [event])
    with path.open('a', encoding='utf-8', newline='\n') as stream:
        stream.write(json.dumps(event, ensure_ascii=False, sort_keys=True, allow_nan=False) + '\n')
    return event


def summarize_activity(streams: Mapping[str, list[dict[str, Any]]], *, scope: str = 'EXECUTION') -> dict[str, Any]:
    """Merge per-domain spans; incomparable domains are never added as union."""
    lines, by_domain = {}, defaultdict(lambda: {'T': [], 't': []})
    all_gaps = []
    for owner, events in streams.items():
        facts = derive_activity(events)
        own = defaultdict(lambda: {'T': [], 't': []})
        for span in facts['spans']:
            if span['scope'] != scope or span['state'] not in {'MAIN', 'SOURCE'}:
                continue
            start, stop = span['start'], span['end']
            pair = (start['monotonic_ns'], stop['monotonic_ns'])
            own[start['domain']]['T'].append(pair)
            by_domain[start['domain']]['T'].append(pair)
            if span['state'] == 'SOURCE':
                own[start['domain']]['t'].append(pair)
                by_domain[start['domain']]['t'].append(pair)
        totals = {domain: {key + '_ns': union_ns(pairs) for key, pairs in group.items()}
                  for domain, group in own.items()}
        only = next(iter(totals.values())) if len(totals) == 1 else None
        clock_bases = sorted({event['at'].get('clock_basis', 'unspecified') for event in events})
        lines[owner] = {'known_by_clock_domain': totals, 'known_union_ns': only,
                        'gaps': facts['gaps'], 'closed_interval_count': len(facts['spans']),
                        'active': facts['active'], 'scope': 'recorded-activity-only',
                        'clock_basis': clock_bases[0] if len(clock_bases) == 1 else 'mixed-or-unknown',
                        'clock_bases': clock_bases,
                        'activity_basis': 'caller-declared-at-explicit-boundary',
                        'recording_status': 'NO_RECORDS' if not events else 'HAS_RECORDS'}
        all_gaps.extend({'owner': owner, **gap} for gap in facts['gaps'])
    totals = {domain: {key + '_ns': union_ns(pairs) for key, pairs in group.items()}
              for domain, group in by_domain.items()}
    only = next(iter(totals.values())) if len(totals) == 1 else None
    return {'lines': lines, 'activity_scope': scope, 'global_known_by_clock_domain': totals, 'global_known_union_ns': only,
            'single_comparable_domain': len(totals) == 1, 'has_recorded_gaps': bool(all_gaps),
            'gaps': all_gaps, 'COMMON_scope': 'global union only; never credited to an M line',
            'scope': 'recorded activity only; not whole-task completeness or semantic attestation'}


def _consult_snapshot(root: Path, metadata: Mapping[str, Any]) -> dict | None:
    actual_unified_history = (metadata.get('execution_profile', {}).get('mode') == 'DIGR'
                              and any((root / 'consult' / 'exchanges').glob('*/attempt.json')))
    if (metadata.get('execution_profile', {}).get('mode') != 'CONSULT'
            and not metadata.get('consult_addons') and not actual_unified_history):
        return None
    try:
        from .codex_consult import inspect_exchange
        return inspect_exchange(root)
    except (ValueError, TypeError, KeyError, OSError) as error:
        return {'status': 'UNAVAILABLE', 'error_type': type(error).__name__,
                'local_path': (root / 'consult').as_posix(),
                'scope': 'Consult files unavailable; no guidance or fee outcome inferred'}


def _with_execution_work(root: Path, report: dict) -> dict:
    from .codex_modes import execution_generation
    if execution_generation(report['session']['P_run']):
        from .codex_execution import status
        try:
            report['execution_work'] = status(root)
        except (OSError, ValueError, TypeError, KeyError) as error:
            report['execution_work'] = {'status': 'UNREADABLE', 'reason': str(error), 'semantic_completion': False}
    return report


def session_report(root: Path) -> dict[str, Any]:
    """Read packages and available activity without hiding an unreadable owner.

    Task/U0 and registered package identity remain strict. An independently
    unreadable activity log is excluded in full, never treated as zero or
    repaired. Readable subset timing remains available, while the whole-task
    union and whole-task domain comparability stay unknown.
    """
    root, metadata = _session(root)
    metadata = _effective_main_target(root, metadata)
    if metadata.get('visit_clock'):
        report = _visit_session_report(root, metadata)
        if formal_task_parameters(metadata['P_run']):
            report['task_parameters'] = task_parameters(root)
        return _with_execution_work(root, report)
    streams, packages, issues = {}, {}, []
    unavailable = {}

    def read_activity(owner: str, path: Path) -> None:
        try:
            events = _read_activity(path)
            summarize_activity({owner: events})  # Validate this independent log before global merge.
        except (OSError, ValueError, TypeError, KeyError) as exc:
            issue = {'owner': owner, 'component': 'activity', 'path': path.as_posix(),
                     'reason': str(exc), 'effect': 'owner activity excluded in full; unknown, not zero; no repair'}
            issues.append(issue)
            unavailable[owner] = {
                'known_by_clock_domain': {}, 'known_union_ns': None,
                'gaps': [], 'gaps_status': 'UNKNOWN', 'closed_interval_count': None,
                'active': None, 'active_status': 'UNKNOWN', 'recording_status': 'UNREADABLE',
                'clock_basis': 'UNKNOWN', 'clock_bases': [], 'activity_basis': 'UNKNOWN',
                'scope': 'unreadable owner activity; no zero or completion inferred', 'issue': issue,
            }
        else:
            streams[owner] = events

    for folder in sorted((root / 'lines').iterdir()):
        if not folder.is_dir():
            continue
        _line_dir(root, folder.name)
        package_path = folder / 'line.json'
        try:
            package = _read_json(package_path)
        except (OSError, ValueError) as exc:
            raise ValueError(f'line package is unreadable: {package_path}: {exc}') from exc
        if package.get('line_id') != folder.name:
            raise ValueError(f'line package identity mismatch: {folder / "line.json"}')
        packages[folder.name] = package
        read_activity(folder.name, folder / 'activity.jsonl')
    path = root / 'common' / 'activity.jsonl'
    if path.exists():
        read_activity('COMMON', path)
    timing = summarize_activity(streams)
    foundation_timing = summarize_activity(streams, scope='FOUNDATION')
    timing['available_global_known_union_ns'] = timing['global_known_union_ns']
    timing['available_single_comparable_domain'] = timing['single_comparable_domain']
    timing['unreadable_activity_owners'] = sorted(unavailable)
    timing['lines'].update(unavailable)
    if issues:
        # An omitted owner might contain overlapping work or another clock
        # domain. One domain left in the readable subset proves neither a
        # whole-task union nor whole-task clock comparability.
        timing['global_known_union_ns'] = None
        timing['single_comparable_domain'] = None
        timing['scope'] = 'readable activity subset only; unreadable owners are unknown, not zero'
        foundation_timing['available_global_known_union_ns'] = foundation_timing['global_known_union_ns']
        foundation_timing['global_known_union_ns'] = None
        foundation_timing['single_comparable_domain'] = None
        foundation_timing['unreadable_activity_owners'] = sorted(unavailable)
        foundation_timing['scope'] = 'readable foundation activity subset only; excluded owner scope unknown'
    from .codex_lifecycle import load_lifecycle
    try:
        lifecycle = load_lifecycle(root)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        issue = {'component': 'lifecycle', 'path': (root / 'lifecycle.json').as_posix(),
                 'reason': str(exc), 'effect': 'managed continuation unknown/blocked; no repair or legacy upgrade'}
        issues.append(issue)
        lifecycle = {'managed': True, 'status': 'UNREADABLE', 'issue': issue}
    report = {'session': metadata, 'line_packages': packages, 'timing': timing, 'lifecycle': lifecycle,
            **({'task_parameters': task_parameters(root)} if formal_task_parameters(metadata['P_run']) else {}),
            'consult': _consult_snapshot(root, metadata),
            'foundation_timing': foundation_timing,
            'registered_line_count': len(packages), 'effective_M_count': None,
            'report_status': 'PARTIAL_READ' if issues else 'READABLE', 'issues': issues,
            'report_scope': 'registered packages and readable activity only; not whole-task completeness',
            'count_scope': 'registered packages do not prove effective independent main lines'}
    return _with_execution_work(root, report)


def _visit_session_report(root: Path, metadata: Mapping[str, Any]) -> dict[str, Any]:
    """Read one run's journal. No running timer is stored on task/line objects."""
    from .codex_visits import read_visits, summarize_visits
    from .codex_lifecycle import load_lifecycle
    clock = metadata['visit_clock']
    read = read_visits(Path(clock['path']), run_id=clock['run_id'])
    timing = summarize_visits(read, run_id=clock['run_id'])
    foundation = summarize_visits(read, run_id=clock['run_id'], phase='FOUNDATION')
    packages = {}
    for folder in sorted((root / 'lines').iterdir()):
        if not folder.is_dir():
            continue
        _line_dir(root, folder.name)
        package = _read_json(folder / 'line.json')
        if package.get('line_id') != folder.name:
            raise ValueError(f'line package identity mismatch: {folder}')
        packages[folder.name] = package
    return {'session': dict(metadata), 'line_packages': packages, 'timing': timing,
            'consult': _consult_snapshot(root, metadata),
            'foundation_timing': foundation, 'lifecycle': load_lifecycle(root),
            'registered_line_count': len(packages), 'effective_M_count': None,
            'report_status': read['file_status'],
            'issues': [*read.get('issues', []), *read.get('file_issues', [])],
            'report_scope': 'selected-run paired journal intervals, with labeled repairs and unresolved gaps',
            'count_scope': 'journal intervals and registered packages do not certify responsibility counts'}


def line_packet(root: Path, line_id: str, *, topic: str | None = None,
                max_chars: int = 24000, corrections_topics: Iterable[str] = (),
                experiences: Iterable[str | Path] = ()) -> str:
    """Retrieve U0, live shared corrections, own work and actual artifact entry."""
    root, metadata = _session(root)
    metadata = _effective_main_target(root, metadata)
    package = _read_json(_line_dir(root, line_id) / 'line.json')
    parts = [f'# {line_id} 可继续工作包', f"P_run={metadata['P_run']}",
             '本线完整参数与作者记录如下。旧计划、下一步和状态可因新要求失效；'
             '文件准备与状态声明不证明原生代理已启动或责任完成。',
             json.dumps(package, ensure_ascii=False, indent=2, allow_nan=False)]
    initial = metadata.get('parameter_selection') or {}
    if 'preference_baseline' in initial:
        parts += ['## 初始档位偏好与显式参数',
                  json.dumps({'parameter_selection': initial,
                              'explicit_parameters': metadata['explicit_parameters'],
                              'M_target': metadata['M_target'],
                              'M_target_reason': metadata.get('M_target_reason')},
                             ensure_ascii=False, indent=2, allow_nan=False)]
    if formal_task_parameters(metadata['P_run']):
        parts += ['## 当前任务级 X/F 生效参数',
                  json.dumps(task_parameters(root), ensure_ascii=False, indent=2, allow_nan=False),
                  'X/F在全任务共享；参考F不是已生效目标，X只由当前有来源的用户选择改变。']
    consultation = _consult_snapshot(root, metadata)
    if consultation is not None:
        parts += ['## 当前Consult公开交换与费用事实',
                  json.dumps(consultation, ensure_ascii=False, indent=2, allow_nan=False),
                  '按当前用户与原件条件使用实际公开稿；可用、已采纳、已落实与审阅范围不同。'
                  '本机路径不是顾问已取得材料，API状态不证明原生责任或指导质量。']
    from .codex_lifecycle import load_lifecycle
    lifecycle = load_lifecycle(root)
    if lifecycle.get('managed'):
        parts += ['## 当前任务生命周期与所选消息来源',
                  json.dumps(lifecycle, ensure_ascii=False, indent=2, allow_nan=False),
                  '生命周期状态只约束受管理入口；新消息必须改变下一行动，原文快照不认证语义同意。']
    shared_text, shared_path = None, None
    if metadata['decisions'] is not None:
        decisions = Path(metadata['decisions'])
        shared_path = decisions.as_posix()
        shared_text = decisions.read_text(encoding='utf-8-sig')
        parts += ['## 本次共享材料入口', shared_path,
                  '本次读取的共同材料原文放在本包末尾，供看完旧本线记录后校正下一步。'
                  '用户原话、已确认决定、事实记录和模型提议仍按各自原身份理解。']
    selection = package.get('context_selection', {})
    parts.append(context_packet(Path(package['work']), request=root / 'REQUEST.txt',
        topic=topic, max_chars=max_chars,
        corrections_topics=[*selection.get('corrections_topics', []), *corrections_topics],
        experiences=[*selection.get('experiences', []), *experiences]))
    if (root / 'foundation.json').exists():
        from .codex_foundation import foundation_packet
        parts += ['## 当前任务说明与执行决定', foundation_packet(root)]
    elif metadata.get('foundation_required'):
        parts += ['## 前置任务说明待形成', '尚不能全面执行。先研究实际材料并与用户明确关键决定。']
    if package['candidate'] is not None:
        reference = _artifact_ref(Path(package['candidate']))
        parts += ['## 本线当前可检查产物入口', json.dumps(reference, ensure_ascii=False, indent=2),
                  '恢复者按实际文件类型打开此产物，不将二进制文件误作文本。']
        if reference != package['candidate_ref']:
            parts.append('产物已不同于上次状态所指字节；旧状态与评审不能自动覆盖当前文件。')
    # Resuming one owner must not read or depend on another owner's private
    # work or even on the readability of that owner's activity file.
    if metadata.get('visit_clock'):
        from .codex_visits import read_visits, summarize_visits
        clock = metadata['visit_clock']
        facts = read_visits(Path(clock['path']), run_id=clock['run_id'])
        # Shared public boundaries only; never retrieve other agents' private work.
        timing = summarize_visits(facts, run_id=clock['run_id'])['by_line'].get(line_id, {})
    else:
        timing = summarize_activity({line_id: _read_activity(_line_dir(root, line_id) / 'activity.jsonl')})['lines'][line_id]
    recovery = ('旧开放段保留缺口；有可见依据时用visits repair追加近似边界，'
                '否则不补。继续工作以真实Begin登记，不把旧尾段延到现在。'
                if metadata.get('visit_clock') else
                '对旧开放段使用recover，再以真实边界开启新活动。')
    parts += ['## 本线已记录的活动事实', json.dumps(timing, ensure_ascii=False, indent=2),
              '开放尾段不计有效时间。中断恢复先核对产物、在途工具与未处理返回；' + recovery]
    # Allot exposes only shared policy and execution metadata. Full selection
    # evidence may contain another researcher's private work and is not part
    # of a line's recovery context.
    from .codex_collaboration import layered_policy
    if not layered_policy(metadata['P_run']):
        from .codex_allot import context_summary
        allot = context_summary(root)
        if allot.get('policy') is not None or allot.get('selections'):
            parts += ['## 当前Allot政策与原生执行概况',
                      json.dumps(allot, ensure_ascii=False, indent=2, allow_nan=False),
                      '选择记录待宿主应用的配置，观察记录实际取得的模型与effort；'
                      '未观察的选择不能当作已经执行。当前政策须由宿主真实应用，'
                      '本摘要不能证明Main已经切换；过时选择的历史观察不授权继续执行。']
    # Keep the current shared material after old work/candidate/state so its
    # actual contents, rather than an obsolete NEXT section, frame re-entry.
    # Include the source once: duplicating a long decision file wastes context
    # and is not evidence that the model has applied the correction.
    if shared_text is not None:
        parts += ['## 接续依据：当前共享材料与用户纠正', shared_path, shared_text,
                  '在任务范围和下一步行动上，其中用户原话与已确认纠正优先于上面的本线旧计划、TODO和状态声明。'
                  '若用户已经收窄任务，按该修订改变下一项相关行动，并处理已产生的错误结果；'
                  '不因旧记录写成“本轮执行”或“当前产物”就恢复旧范围。'
                  '已经发生的执行与产物事实仍据实保留，原始U0也保留为来源。'
                  '不能把模型建议、解释或未确认清单当成用户新增要求；'
                  '共同文件中出现一段文字，本身不构成用户确认或授权。']
    else:
        parts += ['## 接续依据',
                  '本包未指定单独的共同纠正文件，不表示用户没有新纠正。'
                  '沿当前会话真实用户要求理解原始U0与本线记录；'
                  '旧计划、状态和TODO不自行取得用户要求或授权的身份。']
    packet = '\n\n'.join(parts).rstrip() + '\n'
    if len(packet) > max_chars:
        raise ValueError(f'line packet has {len(packet)} characters, exceeding {max_chars}; '
                         'select a work topic or raise max_chars; U0/corrections are not silently truncated')
    return packet
