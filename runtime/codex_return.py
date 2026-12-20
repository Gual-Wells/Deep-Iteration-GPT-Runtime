"""A current, source-bound return snapshot for a managed Codex task.

The model selects public facts and judges the result. This utility preserves
those declarations, renders their views, and detects changed dependencies.
It never collects chats, infers N/R/D/V, or certifies semantic completion.
"""
from __future__ import annotations

from .codex_decision import serialized

from datetime import datetime, timezone
from hashlib import sha256
from html import escape
import json
import os
from pathlib import Path
import re
import time
from typing import Any, Mapping
import uuid

from . import codex_cc
from .codex_session import (
    _effective_main_target, _read_activity, _read_json, _session, _write_json, derive_activity, session_report,
)
from .codex_timeline import fragment, render_svg, validate as validate_timeline
from .codex_response import ERROR_REPORT_SCHEMA, execution_error, ordered_error_policy, render_response, validate_response
from .codex_modes import continuous_generation

FORMAT = 'digr-codex-return-1'
_TEXT_FIELDS = ('result', 'scope', 'evidence', 'limits', 'time_and_responsibilities')
_TASK_FIELDS = ('format', 'P_run', 'request_sha256', 'M_target',
                'request_origin', 'created_wall_ns', 'explicit_parameters', 'clock_anchor',
                'foundation_required', 'lifecycle_required', 'decisions', 'visit_clock', 'return_schema',
                'delivery_contract', 'delivery_selection', 'initial_delivery_policy')
_TASK_FIELDS += ('execution_profile', 'parameter_selection', 'consult_addons')
_TASK_FIELDS += ('task_uuid', 'execution_mode')


def _resources_enabled(metadata: Mapping[str, Any]) -> bool:
    match = re.fullmatch(r'(\d+)\.(\d+)\.(\d+)@[0-9a-f]{40}', metadata.get('P_run', ''))
    return bool(match and tuple(map(int, match.groups())) >= (0, 16, 0))


def _path(base: Path, supplied: str | Path) -> Path:
    """Keep the selected entry path; resolve separately to detect alias changes."""
    candidate = Path(supplied)
    return Path(os.path.abspath(candidate if candidate.is_absolute() else base / candidate))


def _file_ref(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise ValueError(f'return dependency must be an existing file: {path}')
    digest = sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return {'resolved_path': str(path.resolve()), 'sha256': digest.hexdigest()}


def _input_fingerprint(root, metadata, path):
    from .codex_modes import sixth_generation
    if sixth_generation(metadata['P_run']) and path == root / 'governance/current.json':
        from .codex_decision import digest
        original = _read_json(path)
        # The live cursor independently covers all stage events, including
        # optional starts. No change to claims, decisions, approvals or files.
        original.pop('stage_events', None)
        original['starts'] = {k: v for k, v in original['starts'].items() if v.get('required')}
        return {'resolved_path': str(path.resolve()), 'decision_sha256': digest(original)}
    return _file_ref(path)


def _fingerprints(paths: set[Path]) -> dict[str, dict[str, Any]]:
    return {str(path): _file_ref(path) for path in sorted(paths)}


def _tool_paths() -> set[Path]:
    runtime = Path(__file__).resolve().parent
    files = {runtime / (name + '.py') for name in
             ('codex_return', 'codex_response', 'codex_visits', 'codex_timeline',
              'codex_session', 'codex_foundation', 'codex_lifecycle', 'codex_delivery', 'codex_court')}
    files.update({runtime.parent / 'tools' / name for name in ('codex.py', 'codex_return.py', 'codex_court.py')})
    files.update(path for path in (runtime / 'assets').glob('codex_timeline*') if path.is_file())
    for name in ('codex_usage', 'codex_council', 'codex_allot', 'codex_wallet', 'codex_live', 'codex_io',
                 'codex_guidance', 'codex_consult', 'codex_permissions', 'codex_consult_budget', 'codex_production',
                 'codex_modes', 'codex_continuity', 'codex_main', 'codex_review', 'codex_execution', 'codex_chat',
                 'codex_governance', 'codex_research', 'codex_presentation', 'codex_decision', 'codex_live_host'):
        path = runtime / (name + '.py')
        if path.is_file():
            files.add(path)
    return files


def _tool_state() -> dict[str, dict[str, Any]]:
    return _fingerprints(_tool_paths())


def _native_state(root: Path) -> dict[str, Any]:
    """Bind task, line and clock facts; lifecycle housekeeping is separate.

    Directory candidates bind only their entry identity, matching the native
    session contract. Return actual deliverable files explicitly to bind bytes.
    """
    root, metadata = _session(root)
    metadata = _effective_main_target(root, metadata)
    files = {root / 'REQUEST.txt'}
    if continuous_generation(metadata['P_run']):
        files.update(path for path in (root / 'main/control.json', root / 'continuity/current.json',
                                       root / 'court/review.json') if path.is_file())
    if (root / 'foundation.json').exists():
        files.add(root / 'foundation.json')
    if metadata.get('decisions'):
        files.add(_path(root, metadata['decisions']))
    from .codex_court import enabled as court_enabled
    task_parameters_state = None
    if court_enabled(metadata['P_run']):
        from .codex_session import task_parameters
        task_parameters_state = task_parameters(root)
        if (root / 'task-parameters.json').is_file():
            files.add(root / 'task-parameters.json')
    if _resources_enabled(metadata):
        from .codex_collaboration import layered_policy
        from .codex_usage import usage_dependency_paths
        files.update(usage_dependency_paths(root))
        layered = layered_policy(metadata['P_run'])
        from .codex_modes import hosted_live_generation
        folders = ('councils',) if layered else ('allot', 'councils')
        if hosted_live_generation(metadata['P_run']):
            stage_log = root / 'live/work.events.jsonl'
            from .codex_modes import fifth_generation
            if stage_log.is_file() and not fifth_generation(metadata['P_run']):
                files.add(stage_log)
        else:
            folders += ('live',)
        for folder in folders:
            location = root / folder
            if location.is_dir():
                files.update(path for path in location.rglob('*')
                             if path.is_file() and path.suffix in {'.json', '.jsonl', '.md', '.txt'})
        if layered:
            files.update(path for name in ('budget-approval.json', 'budget-limit.json')
                         if (path := root / 'consult' / name).is_file())
        from . import codex_production
        if codex_production.enabled(metadata['P_run']):
            files.update((root / 'productions').glob('*/production.json'))
            for item in codex_production.completion_status(root)['productions']:
                if item['applied'] is None:
                    continue
                output = item['applied']['output']
                files.add(Path(output['snapshot_path']))
                if item['current_output_matches'] is True:
                    files.add(Path(output['path']))
    exchanges = root / 'consult' / 'exchanges'
    if exchanges.is_dir():
        for exchange in exchanges.iterdir():
            if exchange.is_dir():
                files.update(path for name in ('request.json', 'attempt.json', 'public.md')
                             if (path := exchange / name).is_file())
    candidates, activity_paths = {}, []
    common = root / 'common' / 'activity.jsonl'
    if common.exists():
        files.add(common)
        activity_paths.append(common)
    for folder in sorted((root / 'lines').iterdir()):
        if not folder.is_dir():
            continue
        package_path = folder / 'line.json'
        package = _read_json(package_path)
        if package.get('line_id') != folder.name:
            raise ValueError(f'line package identity mismatch: {package_path}')
        files.add(package_path)
        clock = folder / 'activity.jsonl'
        if clock.exists():
            files.add(clock)
            activity_paths.append(clock)
        if package.get('candidate'):
            candidate = _path(folder, package['candidate'])
            if candidate.is_file():
                files.add(candidate)
            elif candidate.is_dir():
                candidates[folder.name] = {'path': str(candidate),
                    'resolved_path': str(candidate.resolve()), 'kind': 'directory-entry-only'}
            else:
                raise ValueError(f'line candidate is missing: {candidate}')
    active, unknown = [], []
    for path in activity_paths:
        try:
            if derive_activity(_read_activity(path))['active'] is not None:
                active.append(str(path))
        except (OSError, ValueError, TypeError, KeyError) as exc:
            unknown.append({'path': str(path), 'reason': str(exc)})
    lifecycle = _lifecycle(root)
    state = {'task': {key: metadata.get(key) for key in _TASK_FIELDS},
            'task_input_ref': lifecycle.get('task_input_ref'),
            'files': _fingerprints(files), 'directory_candidates': candidates,
            'open_activity': active, 'unreadable_activity': unknown}
    if task_parameters_state is not None:
        state['task_parameters'] = task_parameters_state
        from .codex_session import court_mode_parameter
        if court_mode_parameter(metadata['P_run']):
            state['court_required'] = lifecycle['court_required']
            state['court_parameter_source'] = lifecycle['court_parameter_source']
            state['court_selection_history'] = lifecycle.get('court_selection_history', [])
        else:
            state['max_court_required'] = lifecycle.get('max_court_required', False)
            state['max_court_source'] = lifecycle.get('max_court_source')
    if 'M_target_reason' in metadata:
        state['task']['M_target_reason'] = metadata['M_target_reason']
    if _resources_enabled(metadata):
        from .codex_usage import usage_live_state
        state['task_usage_live_state'] = usage_live_state(root)
    if metadata.get('delivery_contract') == 'x-files-v1':
        state['delivery_selection'] = lifecycle.get('delivery_selection', metadata['delivery_selection'])
        state['delivery_policy'] = lifecycle.get('delivery_policy', metadata['initial_delivery_policy'])
        state['delivery_history'] = lifecycle.get('delivery_history', [])
        ledger = root / 'delivery.json'
        if ledger.is_file():
            state['delivery_ledger'] = _file_ref(ledger)
    if ordered_error_policy(metadata['P_run']):
        state['execution_errors'] = execution_errors(root)
    from . import codex_paper_pool_route
    if codex_paper_pool_route.enabled(metadata['P_run']):
        state['paper_pool'] = _paper_pool_completion(root)
    if metadata.get('visit_clock'):
        from .codex_visits import run_projection
        clock = metadata['visit_clock']
        path = Path(clock['path'])
        state['visit_projection'] = {'selected_path': str(path),
                                    'resolved_path': str(path.resolve()),
                                    'facts': run_projection(path, clock['run_id'])}
    return state


def _lifecycle(root: Path) -> dict[str, Any]:
    from .codex_lifecycle import load_lifecycle
    return load_lifecycle(root)


def _error_path(root: Path) -> Path:
    path = (root / 'return-state' / 'errors.json').resolve()
    if path != root / 'return-state' / 'errors.json':
        raise ValueError('execution error record escapes or aliases its task')
    return path


def _ordinary_errors(root: Path, metadata: Mapping) -> tuple[list[dict], dict[str, int]]:
    path = _error_path(root)
    if not path.exists():
        return [], {}
    data = _read_json(path)
    if (data.get('schema_version') != 1 or data.get('task_uuid') != metadata['task_uuid']
            or data.get('P_run') != metadata['P_run'] or not isinstance(data.get('errors'), list)):
        raise ValueError('execution error record does not belong to this frozen task')
    errors = [execution_error(item) for item in data['errors']]
    ids = {item['id'] for item in errors}
    if len(ids) != len(errors):
        raise ValueError('duplicate execution error identity')
    first_seen = data.get('first_seen_wall_ns', {})
    if (not isinstance(first_seen, dict) or set(first_seen) - ids
            or any(type(at) is not int or at < 0 for at in first_seen.values())):
        raise ValueError('invalid execution error first-occurrence order')
    return errors, first_seen


def execution_errors(root: Path) -> list[dict[str, str]]:
    root, metadata = _session(root)
    if not ordered_error_policy(metadata['P_run']):
        raise ValueError('ordered execution error records require a frozen Codex 1.9+ task')
    errors, first_seen = _ordinary_errors(root, metadata)
    if not codex_cc.enabled(metadata['P_run']):
        return errors
    from .codex_court import cc_execution_errors
    observations = [(first_seen.get(item['id'], 0), item) for item in errors]
    observations.extend(cc_execution_errors(root))
    return [execution_error(item) for _, item in sorted(observations, key=lambda pair: pair[0])]


def record_execution_error(root: Path, supplied: Mapping[str, Any]) -> dict[str, str]:
    from .codex_council import _writer
    from .codex_lifecycle import require_active
    root, metadata = _session(root)
    if not ordered_error_policy(metadata['P_run']):
        raise ValueError('ordered execution error records require a frozen Codex 1.9+ task')
    item = execution_error(supplied)
    modern = codex_cc.enabled(metadata['P_run'])
    if modern and item['id'].startswith('cc-'):
        raise ValueError('CC action errors come from the actual court record')
    path = _error_path(root)
    with _writer(path.parent):
        require_active(root)
        errors, first_seen = _ordinary_errors(root, metadata)
        for index, prior in enumerate(errors):
            if prior['id'] != item['id']:
                continue
            if (prior['stage'], prior['problem']) != (item['stage'], item['problem']):
                raise ValueError('execution error id already describes a different occurrence')
            if prior == item:
                return prior
            errors[index] = item
            break
        else:
            errors.append(item)
            if modern:
                first_seen[item['id']] = time.time_ns()
        record = {'schema_version': 1, 'task_uuid': metadata['task_uuid'],
                  'P_run': metadata['P_run'], 'errors': errors}
        if modern:
            record['first_seen_wall_ns'] = first_seen
        _write_json(path, record)
    return item


def _strings(data: Mapping[str, Any], field: str) -> list[str]:
    value = data.get(field, [])
    if not isinstance(value, list) or any(not isinstance(item, str) or not item.strip() for item in value):
        raise ValueError(f'{field} must be a list of non-empty strings; [] is allowed')
    return value


def _input(root: Path, path: Path, *, verify_delivery: bool = True) -> tuple[dict[str, Any], set[Path], bytes]:
    raw = path.read_bytes()
    data = json.loads(raw.decode('utf-8-sig'))
    if not isinstance(data, dict) or data.get('schema_version') not in {1, 2, ERROR_REPORT_SCHEMA, 4}:
        raise ValueError('unsupported return-input schema')
    metadata = _session(root)[1]
    continuous = continuous_generation(metadata['P_run'])
    if (data['schema_version'] == 4) != continuous:
        raise ValueError('schema 4 belongs to generation 3; old pins retain their original return contract')
    with_errors = data['schema_version'] in {ERROR_REPORT_SCHEMA, 4}
    if with_errors != ordered_error_policy(metadata['P_run']):
        raise ValueError('return schema 3 is required by, and restricted to, Codex 1.9+ task pins')
    new_body = data['schema_version'] >= 2
    if metadata.get('return_schema') == 2 and not new_body:
        raise ValueError('this task requires schema 2: five-part response Markdown body')
    if with_errors:
        if 'execution_errors' in data:
            raise ValueError('record actual execution errors with return record-error before sealing')
        data['execution_errors'] = execution_errors(root)
    fields = ('result',) if continuous else ('result', 'key_changes', 'work_process', 'parameters') if new_body else _TEXT_FIELDS
    for field in fields:
        if not isinstance(data.get(field), str) or not data[field].strip():
            raise ValueError(f'explicit text required for {field}')
    if data.get('mode', 'recorded') != 'recorded':
        raise ValueError('illustration cannot stand in for a recorded task return')
    for field in ('decisions', 'unhandled', 'sources'):
        data[field] = _strings(data, field)
    artifacts = data.get('artifacts', [])
    if not isinstance(artifacts, list):
        raise ValueError('artifacts must be a list; text-only returns use []')
    paths = {path} | {_path(path.parent, source) for source in data['sources']}
    normal = []
    for item in artifacts:
        if (not isinstance(item, dict) or not isinstance(item.get('path'), str)
                or not isinstance(item.get('label'), str) or not item['label'].strip()):
            raise ValueError('each artifact needs a path and a non-empty label')
        selected = _path(path.parent, item['path'])
        paths.add(selected)
        normal.append({'label': item['label'], 'path': str(selected)})
    data['artifacts'] = normal
    timeline = data.get('timeline')
    if new_body:
        if timeline is not None:
            raise ValueError('the response uses a work table; a timeline cannot replace the report body')
        from .codex_session import task_delivery_policy
        policy = task_delivery_policy(root)
        if policy is not None:
            from .codex_delivery import completion_status
            selected = data.get('delivery_files', [item['path'] for item in normal])
            if not isinstance(selected, list) or any(not isinstance(item, str) for item in selected):
                raise ValueError('delivery_files must explicitly list the actual final file artifacts')
            final_paths = [_path(path.parent, item) for item in selected]
            if not {Path(item['path']) for item in normal}.issubset(set(final_paths)):
                raise ValueError('X completion cannot omit declared final artifacts from delivery_files')
            paths.update(final_paths)
            data['delivery_files'] = [item.as_posix() for item in final_paths]
            if verify_delivery:
                completion = completion_status(root, data['delivery_files'], policy)
                if not completion['ready']:
                    raise ValueError('selected X file delivery is incomplete: ' + json.dumps(completion, ensure_ascii=False))
                data['delivery_completion'] = completion
        if _resources_enabled(metadata):
            from .codex_usage import build_usage_report, render_usage_markdown
            report = build_usage_report(root)
            data['usage_report'] = report
            if not continuous or data.get('include_usage') is True:
                data['parameters'] = data.get('parameters', '') + '\n\n### 本任务用量（自动附录）\n\n' + render_usage_markdown(report)
        render_response(data)
        return data, paths, raw
    if isinstance(timeline, str):
        timeline_path = _path(path.parent, timeline)
        timeline = _read_json(timeline_path)
        paths.add(timeline_path)
    if timeline is not None:
        validate_timeline(timeline)
        if timeline['mode'] != 'recorded':
            raise ValueError('a constructed illustration cannot close an actual execution record')
        if timeline.get('protocol_pin') != _session(root)[1]['P_run']:
            raise ValueError('return timeline must identify this task P_run')
        if not isinstance(timeline.get('notice'), str) or not timeline['notice'].strip():
            raise ValueError('recorded timeline needs an explicit collection/coverage notice')
        data['timeline'] = timeline
    return data, paths, raw


def _relative(path: str | Path, folder: Path) -> str:
    try:
        return os.path.relpath(path, folder).replace(os.sep, '/')
    except ValueError:
        # A user-owned original may live on a different Windows drive.
        return Path(path).as_uri()


def _write_views(folder: Path, data: Mapping[str, Any], report: Mapping[str, Any]) -> None:
    _write_json(folder / 'native-report.json', report)
    if data['schema_version'] >= 2:
        selected = dict(data)
        if data['artifacts']:
            links = ['[' + item['label'] + '](<' + Path(item['path']).as_posix() + '>)'
                     for item in data['artifacts']]
            selected['result'] = data['result'].rstrip() + '\n\n' + ' · '.join(links)
        (folder / 'RETURN.md').write_text(render_response(selected), encoding='utf-8', newline='\n')
        return
    artifacts = [(item['label'], _relative(item['path'], folder)) for item in data['artifacts']]
    bullets = lambda items: '\n'.join('- ' + item for item in items) or '- 无；这是操作者的明确声明。'
    body = ['# 返回结果', '', data['result'], '']
    body.extend('[' + label + '](' + path + ')' for label, path in artifacts)
    body += ['', '## 依据与范围', '', data['scope'], '', data['evidence'], '',
             '## 决定与实际后果', '', bullets(data['decisions']), '',
             '## 未落实事项', '', bullets(data['unhandled']), '',
             '## 时间与责任事实', '', data['time_and_responsibilities'], '',
             '## 使用限制', '', data['limits'], '']
    timeline = data.get('timeline')
    if timeline is not None:
        _write_json(folder / 'public-facts.json', timeline)
        (folder / 'pipeline.svg').write_text(render_svg(timeline), encoding='utf-8')
        body += ['[静态图](pipeline.svg) · [互动细读](details.html) · [同源公开事实](public-facts.json)', '']
    else:
        body += ['未提供时间图；文字返回独立可用，不从活动钟、计数或mtime补造过程。', '']
    body += ['这是冻结快照；当前性须由return status重新核验。字节未变不认证语义品质。']
    (folder / 'RETURN.md').write_text('\n'.join(body) + '\n', encoding='utf-8')

    sections = '<h1>返回结果</h1><p>' + escape(data['result']).replace('\n', '<br>') + '</p>'
    sections += '<p>' + ' · '.join('<a href="' + escape(path, quote=True) + '">' + escape(label) + '</a>' for label, path in artifacts) + '</p>'
    for title, field in (('决定与实际后果', 'decisions'), ('未落实事项', 'unhandled')):
        sections += '<h2>' + title + '</h2><ul>' + ''.join('<li>' + escape(item) + '</li>' for item in data[field]) + '</ul>'
    sections += '<p>' + escape(data['scope']) + '</p>'
    sections += fragment(timeline) if timeline is not None else '<p>未提供时间图；文字返回独立可用，不从活动钟、计数或mtime补造过程。</p>'
    for title, field in (('依据', 'evidence'), ('时间与责任事实', 'time_and_responsibilities'), ('使用限制', 'limits')):
        sections += '<h2>' + title + '</h2><p>' + escape(data[field]).replace('\n', '<br>') + '</p>'
    # The timeline fragment inherits these host variables. A standalone page
    # must supply them; otherwise its SVG can become black-on-black.
    theme = ':root{--font-size-base:16px;--background:#fff;--foreground:#172b43;--muted-foreground:#52647b;--border:#dce3eb;--red:#d83c52;--blue:#3265ce;--purple:#8851c3;--yellow:#b27b13;--orange:#d16522;--green:#21825c;color-scheme:light dark}@media(prefers-color-scheme:dark){:root{--background:#111923;--foreground:#e8eef8;--muted-foreground:#b4c1d4;--border:#374454;--red:#ff8c9c;--blue:#88b1ff;--purple:#cca7ff;--yellow:#e7c46d;--orange:#ffb57c;--green:#85d5b6}}'
    css = 'body{max-width:1100px;margin:auto;padding:18px;font:16px/1.6 system-ui;background:var(--background);color:var(--foreground);overflow-wrap:anywhere}a{color:var(--blue)}select{font:inherit;width:100%;padding:8px}button{font:inherit}h1,h2{line-height:1.3}'
    page = '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>返回快照</title><style>' + theme + css + '</style><body>' + sections + '<p>本页为冻结快照；运行return status核验当前性。没有常驻监视或内容认证。</p></body></html>'
    (folder / 'details.html').write_text(page, encoding='utf-8')


def _pointer(root: Path) -> tuple[Path, dict[str, Any]]:
    pointer = _read_json(root / 'current-return.json')
    if pointer.get('format') != FORMAT:
        raise ValueError('unsupported current-return pointer')
    path = _path(root, pointer['receipt'])
    container = (root / 'returns').resolve()
    if not container.is_relative_to(root) or not path.resolve().is_relative_to(container):
        raise ValueError('return receipt escapes the task returns directory')
    return path, pointer


def _entry(root: Path, result: Mapping[str, Any]) -> None:
    lines = ['# 当前返回', '', '状态：' + result['current_receipt'],
             '核验时刻：' + datetime.now(timezone.utc).isoformat(), '',
             '此状态只表示本次核验；后续改动须再次运行return status。']
    if result.get('receipt'):
        folder = Path(result['receipt']).parent
        lines += ['', '[选定正文的保存副本](' + _relative(folder / 'RETURN.md', root) + ')',
                  '报告须直接发在最终response正文；此索引不替代对话交付。']
        if (folder / 'details.html').exists():
            lines[-2] += ' · [历史格式细读](' + _relative(folder / 'details.html', root) + ')'
        if (folder / 'pipeline.svg').exists():
            lines[-1] += ' · [静态图](' + _relative(folder / 'pipeline.svg', root) + ')'
    if result['issues']:
        lines += ['', '当前性或记录限制：'] + ['- ' + issue for issue in result['issues']]
    if result['cannot_close']:
        lines += ['', '正常终结限制：'] + ['- ' + reason for reason in result['cannot_close']]
    lines += ['', '生命周期：' + result['lifecycle_status'], '',
              '散列不认证内容品质、真实同意、责任数量或全部有效时间。']
    target = root / 'CURRENT_RETURN.md'
    temporary = target.with_name(target.name + '.new-' + uuid.uuid4().hex)
    with temporary.open('x', encoding='utf-8', newline='\n') as stream:
        stream.write('\n'.join(lines) + '\n')
    temporary.replace(target)  # Replace the entry; never follow a repointed link.


def _paper_pool_completion(root: Path) -> dict:
    from .codex_paper_pool_route import completion
    try:
        return completion(root)
    except (OSError, ValueError, KeyError, TypeError) as error:
        return {'state': 'UNAVAILABLE', 'can_close': False, 'problem': str(error)}


def return_status(root: Path, *, refresh_entry: bool = False) -> dict[str, Any]:
    """Recheck current bytes and closure, without changing task lifecycle."""
    root, metadata = _session(root)
    lifecycle = _lifecycle(root)
    result = {'format': FORMAT, 'current_receipt': 'MISSING', 'receipt': None,
              'P_run': metadata['P_run'], 'lifecycle_status': lifecycle['status'],
              'issues': [], 'semantic_certification': False,
              'can_close': False, 'cannot_close': [],
              'scope': 'selected current bytes and declared return; not semantic completion'}
    from .codex_modes import addon_generation
    if addon_generation(metadata['P_run']) and (root / '.digr-vultr').exists():
        from addons.vultr.leases import closure
        pending = closure(metadata['task_uuid'])
        if pending:
            result['cannot_close'].extend(pending)
    selected_return = None
    selected_pool_return = None
    if not (root / 'current-return.json').exists():
        result['issues'].append('no return snapshot has been sealed')
    else:
        try:
            receipt_path, pointer = _pointer(root)
            expected = {'resolved_path': pointer['receipt_resolved_path'],
                        'sha256': pointer['receipt_sha256']}
            if _file_ref(receipt_path) != expected:
                raise ValueError('return receipt changed or its entry was redirected')
            receipt = _read_json(receipt_path)
            if receipt.get('format') != FORMAT or receipt.get('task_root') != str(root):
                raise ValueError('return receipt does not belong to this task')
            result['receipt'] = str(receipt_path)
            result['response_body'] = str(receipt_path.parent / 'RETURN.md')
            result['return_schema'] = receipt.get('return_schema', 1)
            result['coverage'] = receipt['coverage']
            selected_return = receipt.get('court_return_binding')
            selected_pool_return = receipt.get('paper_pool_return_selection')
            for name, ref in receipt['inputs'].items():
                if _input_fingerprint(root, metadata, Path(name)) != ref:
                    result['issues'].append('selected input changed or redirected: ' + name)
            for name, ref in receipt['outputs'].items():
                if _file_ref(receipt_path.parent / name) != ref:
                    result['issues'].append('generated return changed or redirected: ' + name)
            if _native_state(root) != receipt['native_state']:
                result['issues'].append('task, line, candidate or activity facts changed')
            if _tool_state() != receipt['tool_state']:
                result['issues'].append('return or renderer implementation changed or was redirected')
            result['current_receipt'] = 'STALE' if result['issues'] else 'READY_UNCLOSED'
            closure = lifecycle.get('closure') or {}
            closed_ref = closure.get('result_ref') or {}
            if (not result['issues'] and lifecycle['status'] == 'CLOSED'
                    and closed_ref.get('path') == str(receipt_path.resolve()).replace('\\', '/')
                    and closed_ref.get('sha256') == pointer['receipt_sha256']):
                result['current_receipt'] = 'CLOSED'
        except (OSError, ValueError, TypeError, KeyError) as exc:
            result['current_receipt'] = 'STALE'
            result['issues'].append(str(exc))
    if lifecycle.get('managed') is False:
        result['cannot_close'].append('legacy session has no managed lifecycle; use its pinned toolchain')
    elif lifecycle['status'] != 'ACTIVE':
        result['cannot_close'].append('managed task is ' + lifecycle['status'])
    if lifecycle.get('managed') and lifecycle.get('message_id') != lifecycle.get('handled_message_id'):
        result['cannot_close'].append('new user message is pending; process its actual consequence first')
    from .codex_modes import execution_generation, governed_generation, hosted_live_generation
    if execution_generation(metadata['P_run']):
        from .codex_execution import status as execution_status
        try:
            work = execution_status(root, verify_evidence=governed_generation(metadata['P_run']))
            result['execution_work'] = work
            result['cannot_close'].extend(work['closure_issues'])
        except (OSError, ValueError, TypeError, KeyError) as error:
            result['cannot_close'].append('restore unreadable current work before normal closure: ' + str(error))
    if hosted_live_generation(metadata['P_run']):
        from .codex_live_host import status as live_status
        try:
            result['live_delivery'] = live_status(root, metadata)
            result['cannot_close'].extend(result['live_delivery']['closure_issues'])
        except (OSError, ValueError, TypeError, KeyError) as error:
            result['cannot_close'].append('Restore the current public stream and its verified cursor: ' + str(error))
    if governed_generation(metadata['P_run']) and metadata['execution_mode']['L'] == '1.4':
        from .codex_chat import _binding
        host = _binding(root, metadata)
        from .codex_modes import fifth_generation
        if fifth_generation(metadata['P_run']):
            from .codex_live_host import _require_binding
            try:
                bound = _require_binding(root, metadata)
                if not host or bound['session_id'] != host['session_id']:
                    raise ValueError('different host')
            except (OSError, ValueError, KeyError):
                result['cannot_close'].append('Use the same bound conversation for Chat and live delivery')
        if not host or not host['enabled']:
            result['cannot_close'].append('Bind the actual L1.4 host to make a formal return')
    if _resources_enabled(metadata):
        from .codex_council import completion_status
        councils = completion_status(root)
        result['council_completion'] = councils
        if not councils['complete']:
            result['cannot_close'].append('active or unresolved native council obligations remain; preserve actual partial/exceptional scope before closing')
        from . import codex_production
        if codex_production.enabled(metadata['P_run']):
            try:
                productions = codex_production.completion_status(root)
            except (OSError, ValueError, KeyError, TypeError) as error:
                productions = {'complete': False, 'issues': [str(error)]}
            result['production_completion'] = productions
            if not productions['complete']:
                from .codex_collaboration import peer_collaboration
                if peer_collaboration(metadata['P_run']):
                    result['cannot_close'].append('assigned production still awaits its candidate comparison and applied output')
                else:
                    result['cannot_close'].append('assigned dual production still awaits a valid Claude arbitration and applied output')
    from .codex_court import court_status
    from .codex_session import task_parameters
    formal_parameters = task_parameters(root)
    if formal_parameters is not None and not formal_parameters['F_initialized']:
        result['cannot_close'].append('infer and save the formal task F before normal closure')
    court = court_status(root, expected_return=selected_return)
    result['court_completion'] = court
    if court['required'] and (not court['can_close'] or selected_return is None):
        result['cannot_close'].append('selected C=1 requires a current issue-review judgment for the actual final answer and products'
                                     if continuous_generation(metadata['P_run']) else
                                     'selected Max requires a current closing court verdict for the actual final answer and all products')
    from .codex_paper_pool_route import enabled as paper_pool_enabled
    if paper_pool_enabled(metadata['P_run']):
        paper_pool = _paper_pool_completion(root)
        result['paper_pool_completion'] = paper_pool
        if not paper_pool['can_close']:
            result['cannot_close'].append('Paper Pool work or an original-route result remains pending')
        elif paper_pool.get('selection_sha256') and paper_pool['selection_sha256'] != selected_pool_return:
            result['cannot_close'].append('Paper Pool consideration must cover the selected reply and final artifacts')
    if result['current_receipt'] not in {'READY_UNCLOSED', 'CLOSED'}:
        result['cannot_close'].append('a current sealed return is required before normal task closure')
    result['can_close'] = result['current_receipt'] == 'READY_UNCLOSED' and not result['cannot_close']
    if refresh_entry:
        _entry(root, result)
    return result


@serialized
def seal_return(root: Path, input_path: Path) -> dict[str, Any]:
    """Freeze one selected public return; a text-only result needs no software."""
    root, metadata = _session(root)
    from .codex_lifecycle import require_active
    require_active(root)
    path = _path(Path.cwd(), input_path)
    data, paths, raw = _input(root, path)
    from .codex_decision import check_submission
    check_submission(root, metadata, path, raw, paths)
    from .codex_governance import return_dependency
    dependency = return_dependency(root, metadata)
    if dependency is not None:
        paths.add(dependency)
    controls = {root / name for name in ('lifecycle.json', 'current-return.json', 'CURRENT_RETURN.md')}
    if any(selected.resolve() in controls for selected in paths):
        raise ValueError('select source/result snapshots, not mutable lifecycle or return control files')
    inputs = {str(p): _input_fingerprint(root, metadata, p) for p in sorted(paths)}
    tool_state = _tool_state()
    if inputs[str(path)]['sha256'] != sha256(raw).hexdigest():
        raise ValueError('return input changed while being read; retry from current input')
    native = _native_state(root)
    if data['schema_version'] == ERROR_REPORT_SCHEMA and data['execution_errors'] != native['execution_errors']:
        raise ValueError('execution errors changed while sealing; retry with the current records')
    if native['open_activity']:
        raise ValueError('end or recover open managed activity before sealing a return')
    returns = root / 'returns'
    if not returns.resolve().is_relative_to(root):
        raise ValueError('task returns directory is redirected outside the task')
    returns.mkdir(exist_ok=True)
    folder = returns / ('return-' + uuid.uuid4().hex)
    folder.mkdir()
    (folder / 'input.json').write_bytes(raw)
    _write_views(folder, data, session_report(root))
    if inputs != {str(p): _input_fingerprint(root, metadata, p) for p in sorted(paths)} or native != _native_state(root) or tool_state != _tool_state():
        raise ValueError('return dependencies changed during rendering; no current pointer was published')
    outputs = {file.name: _file_ref(file) for file in sorted(folder.iterdir()) if file.is_file()}
    receipt = {'format': FORMAT, 'task_root': str(root), 'P_run': metadata['P_run'],
               'coverage': data.get('scope', 'selected six-part response body' if data['schema_version'] == ERROR_REPORT_SCHEMA
                                    else 'selected five-part response body'),
               'return_schema': data['schema_version'], 'inputs': inputs, 'native_state': native,
               'tool_state': tool_state,
               'outputs': outputs, 'semantic_certification': False,
               'collection_scope': 'explicit selected public facts; no automatic chat collection'}
    if native.get('paper_pool', {}).get('state') == 'COMPLETE':
        from .codex_paper_pool_route import selection_digest
        receipt['paper_pool_return_selection'] = selection_digest(data)
    from .codex_court import required, return_binding
    if required(root):
        receipt['court_return_binding'] = return_binding(path.parent, data)
    receipt_path = folder / 'receipt.json'
    _write_json(receipt_path, receipt, new=True)
    _write_json(root / 'current-return.json', {'format': FORMAT,
                'receipt': _relative(receipt_path, root),
                'receipt_sha256': _file_ref(receipt_path)['sha256'],
                'receipt_resolved_path': str(receipt_path.resolve())})
    return return_status(root, refresh_entry=True)


def response_body(root: Path, *, _gate=None) -> str:
    """Emit the selected current body. The model still has to send it in chat."""
    from .codex_chat import require_gate
    require_gate(root, _gate, closed=True)
    status = return_status(root)
    if status['current_receipt'] not in {'READY_UNCLOSED', 'CLOSED'}:
        raise ValueError('a current sealed return is required before emitting the response body')
    from .codex_modes import governed_generation
    if (governed_generation(status['P_run']) and status['current_receipt'] != 'CLOSED'
            and not status['can_close']):
        raise ValueError('Formal return awaits the current work obligations: ' + ', '.join(status['cannot_close']))
    court = status['court_completion']
    if court['required'] and (court.get('cc_blocked_products') or any(
            item['outcome'] == 'SUSPENDED' or item['admission_due']
            for item in court.get('cc_interventions', []))):
        raise ValueError('the affected CC contribution must be resolved and filed before the final response body')
    schema = status.get('return_schema')
    if schema not in {2, ERROR_REPORT_SCHEMA, 4}:
        raise ValueError('legacy return is a saved view, not a response body')
    text = Path(status['response_body']).read_text(encoding='utf-8')
    validate_response(text, schema_version=schema)
    return text


@serialized
def close_return(root: Path, *, reason: str, outcome: str = 'CLOSED', _gate=None) -> dict[str, Any]:
    """Close through the actual lifecycle, referencing the current receipt.

    A real STOP/CANCEL takes precedence over packaging: those outcomes call
    lifecycle termination first and never require a return snapshot.
    """
    from .codex_lifecycle import close_session
    if outcome not in {'CLOSED', 'STOPPED', 'CANCELLED'}:
        raise ValueError('close outcome must be CLOSED, STOPPED or CANCELLED')
    if outcome in {'STOPPED', 'CANCELLED'}:
        close_session(root, reason=reason, status=outcome)
        return return_status(root, refresh_entry=True)
    from .codex_chat import require_gate
    require_gate(root, _gate)
    current = return_status(root)
    if current['current_receipt'] not in {'READY_UNCLOSED', 'CLOSED'}:
        raise ValueError('a current sealed return is required before normal task closure')
    if current['current_receipt'] == 'CLOSED':
        return return_status(root, refresh_entry=True)
    if not current['can_close']:
        raise ValueError('; '.join(current['cannot_close']))
    close_session(root, reason=reason, result=Path(current['receipt']), status='CLOSED', _gate=_gate)
    return return_status(root, refresh_entry=True)
