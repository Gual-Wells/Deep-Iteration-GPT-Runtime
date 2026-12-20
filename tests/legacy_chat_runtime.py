"""Versioned Chat kit and optional bounded feedback. No provider/account calls."""
from __future__ import annotations

from hashlib import sha256
import json
from pathlib import Path
import re
from runtime.codex_session import _session, _read_json, _write_json
from runtime.codex_lifecycle import require_active, load_lifecycle
from runtime.codex_execution import packet, status
from runtime.codex_modes import execution_generation, governed_generation, fifth_generation
from runtime.codex_decision import serialized
from runtime.validation import require_nonempty_text as text


def opening(root: Path) -> dict:
    """Supply an INT basis without adopting U0, choosing an approach or writing."""
    root, metadata = _session(root)
    if not execution_generation(metadata['P_run']):
        raise ValueError('INT opening packets require a 3.1+ task')
    life = load_lifecycle(root)
    foundation = None
    if (root / 'foundation.json').is_file():
        from runtime.codex_foundation import load_foundation
        value = load_foundation(root)
        foundation = {'status': value['status'], 'revision': value['revision'],
                      'record': (root / 'foundation.json').as_posix()}
    return {'format': 'digr-chat-opening-1', 'P_run': metadata['P_run'],
            'task_uuid': metadata['task_uuid'], 'formation': 'INT_ORIENTATION_NOT_U0_ADOPTION',
            'original_request': (root / 'REQUEST.txt').read_bytes().decode('utf-8-sig'),
            'current_user_source': life['current_message']['source'],
            'lifecycle': life['status'], 'existing_u0': foundation,
            'policy': 'Only if an early public paragraph is needed: task, established constraints and decisive open issue; no premature method or conclusion.',
            'approach_selected': None, 'foundation_adopted_by_this_packet': False,
            'user_approval_requested': False, 'state_changed': False}


def export_kit(distribution: Path, destination: Path, pin: str) -> dict:
    raise ValueError('L1.4 is retired. Use the original pinned release for legacy exports.')


from runtime.codex_chat import _GATE, _binding, require_gate


@serialized
def bind(root: Path, *, session_id: str, max_continuations: int) -> dict:
    from runtime.codex_modes import sixth_generation
    if sixth_generation(_session(root)[1]['P_run']):
        raise ValueError('L1.4 is retired')
    root, metadata = _session(root)
    if not execution_generation(metadata['P_run']):
        raise ValueError('Stop feedback requires a 3.1+ task')
    require_active(root)
    if type(max_continuations) is not int or max_continuations < 0:
        raise ValueError('supply a nonnegative host continuation allowance; it grants no model/API budget')
    from runtime.codex_council import _writer
    with _writer(root / 'continuity'):
        prior = _binding(root, metadata)
        actual_session = text('actual host session id', session_id)
        if fifth_generation(metadata['P_run']):
            from runtime.codex_live_host import _files
            live = _files(root, metadata)
            if live and live['session_id'] != actual_session:
                raise ValueError('Chat and live publication must use the same bound conversation')
        if prior and prior['enabled']:
            if prior['session_id'] != actual_session or prior.get('allowance') != max_continuations:
                raise ValueError('unbind the prior host scope before selecting a different continuation binding')
            return prior  # A retried bind does not replenish consumed allowance.
        value = {'format': 'digr-chat-feedback-1', 'P_run': metadata['P_run'],
                 'task_uuid': metadata['task_uuid'], 'session_id': actual_session,
                 'enabled': True, 'remaining': max_continuations, 'allowance': max_continuations,
                 'last_turn_id': None, 'last_progress': None,
                 'scope': 'Known-work feedback only; binding does not install a host hook'}
        _write_json(root / 'continuity/feedback.json', value)
    return value


@serialized
def unbind(root: Path) -> dict:
    root, metadata = _session(root)
    from runtime.codex_council import _writer
    with _writer(root / 'continuity'):
        value = _binding(root, metadata)
        if value is not None:
            value['enabled'] = False
            _write_json(root / 'continuity/feedback.json', value)
    return {'enabled': False, 'lifecycle_changed': False}


def _route(current):
    if current['lifecycle_status'] != 'ACTIVE':
        return 'STOP'
    if any('new user message is pending' in gap for gap in current['cannot_close']):
        return 'HANDLE_INPUT'
    live = current.get('live_delivery', {})
    if not live.get('session_id') or any('same bound conversation' in gap for gap in current['cannot_close']):
        return 'BIND'
    if any('Restore the last verified' in gap or 'Restore the bound conversation' in gap
           for gap in current['cannot_close']):
        return 'RECOVER'
    work = current.get('execution_work', {})
    gaps = work.get('closure_issues', [])
    if live.get('pending') and live.get('in_flight'):
        return 'PUBLISH'
    if gaps:
        pending = work.get('governed_work', {}).get('open_units') or []
        if any(item.get('observations', 0) >= (2 if item['kind'] == 'V' else 1) for item in pending):
            return 'MAIN_DISPOSITION'
        if live.get('in_flight') and not pending and all(gap.startswith('Collaboration ') for gap in gaps):
            return 'WAIT'
        return 'CONTINUE'
    if live.get('pending'):
        return 'PUBLISH'
    if live.get('terminal_missing'):
        return 'RECOVER'
    if live.get('in_flight'):
        return 'WAIT'
    if current['can_close']:
        return 'READY'
    if current['current_receipt'] in {'MISSING', 'STALE'}:
        return 'SEAL'
    return 'RECONCILE'


@serialized
def control(root: Path, *, session_id: str, action='status') -> dict:
    """A host returns this actual decision to its UI instead of a model self-report."""
    from runtime.codex_return import close_return, response_body, return_status
    from runtime.codex_council import _writer
    root, metadata = _session(root)
    if not governed_generation(metadata['P_run']) or metadata['execution_mode']['L'] != '1.4':
        raise ValueError('The connected Chat return gate requires a governed L1.4 task')
    fifth = fifth_generation(metadata['P_run'])
    if action not in ({'status', 'finalize', 'next', 'sync', 'work'} if fifth else {'status', 'finalize'}):
        raise ValueError('Chat control supports status or finalize')
    with _writer(root / 'continuity'):
        bound = _binding(root, metadata)
        if bound is None or not bound['enabled'] or bound['session_id'] != session_id:
            raise ValueError('Bind the actual Chat host session before requesting a formal return')
        current = return_status(root)
        if fifth and action in {'next', 'sync', 'work'}:
            if current['lifecycle_status'] != 'ACTIVE':
                return {'decision': 'STOP', 'lifecycle': current['lifecycle_status']}
            if action == 'work':
                return {'decision': _route(current), 'obligations': current['cannot_close'][:12],
                        'execution': current.get('execution_work', {}).get('governed_work')}
            require_gate(root, _GATE)
            from runtime.codex_live_host import next_batch, sync
            return next_batch(root) if action == 'next' else sync(root)
        phase = current['lifecycle_status']
        result = {'P_run': metadata['P_run'], 'task_uuid': metadata['task_uuid'],
                  'session_id': session_id, 'lifecycle': phase, 'receipt': None}
        if phase == 'CLOSED' and current['current_receipt'] == 'CLOSED':
            return {**result, 'decision': 'FINAL', 'receipt': current['receipt'], 'body': response_body(root, _gate=_GATE)}
        if phase != 'ACTIVE':
            return {**result, 'decision': 'STOP' if fifth else 'HONOR_LIFECYCLE', 'obligations': current['cannot_close']}
        if not current['can_close']:
            return {**result, 'decision': _route(current) if fifth else 'CONTINUE', 'obligations': current['cannot_close']}
        if action == 'status':
            return {**result, 'decision': 'READY', 'receipt': current['receipt']}
        closed = close_return(root, _gate=_GATE, reason='Current L1.4 return accepted by its bound host')
        if closed['current_receipt'] != 'CLOSED':
            raise ValueError('Current formal return did not close on the checked receipt')
        return {**result, 'lifecycle': 'CLOSED', 'decision': 'FINAL',
                'receipt': closed['receipt'], 'body': response_body(root, _gate=_GATE)}


def _stop_issues(root: Path, metadata: dict, work: dict) -> list:
    if not governed_generation(metadata['P_run']):
        return work['closure_issues']
    from runtime.codex_return import return_status
    current = return_status(root)
    issues = list(dict.fromkeys([*work['closure_issues'], *current['cannot_close']]))
    if current['can_close'] and metadata['execution_mode']['L'] == '1.4':
        issues.append('The ready formal result awaits its bound L1.4 host finalize receipt')
    return issues


def feedback(root: Path, event: dict) -> dict:
    # Never read transcript paths supplied by an event. A hook is task-scoped.
    if not isinstance(event, dict) or event.get('hook_event_name') != 'Stop':
        return {}
    root, metadata = _session(root)
    if not execution_generation(metadata['P_run']):
        return {}
    if not (root / 'continuity/feedback.json').is_file():
        return {}
    from runtime.codex_council import _writer
    with _writer(root / 'continuity'):
        bound = _binding(root, metadata)
        if not bound or not bound['enabled'] or event.get('session_id') != bound['session_id']:
            return {}
        turn_id = event.get('turn_id')
        if not isinstance(turn_id, str) or not turn_id.strip():
            return {}
        life = load_lifecycle(root)
        if life['status'] != 'ACTIVE' or life['message_id'] != life['handled_message_id']:
            return {}
        if fifth_generation(metadata['P_run']) and metadata['execution_mode']['L'] == '1.4':
            from runtime.codex_return import return_status
            current = return_status(root)
            route = _route(current)
            if route not in {'CONTINUE', 'MAIN_DISPOSITION'}:
                instructions = {'PUBLISH': '发布未播的原文或阶段进展并核对回执', 'READY': '请宿主执行 finalize',
                                'WAIT': '等待在途交换，保持读取', 'SEAL': '请 Main 选定和封存当前结果',
                                'BIND': '绑定实际发布会话', 'RECOVER': '恢复末尾事件并读回',
                                'RECONCILE': '核对尚未处理的具体交付义务'}
                return {'systemMessage': 'DIGR ' + route + '。' + instructions.get(route, '按任务状态处理') +
                        '。本次不扣研究续接额度。'}
        work = status(root)
        if not _stop_issues(root, metadata, work):
            return {}  # No known gap; this is not semantic approval.
        if bound['remaining'] == 0:
            return {'systemMessage': 'DIGR 自动续接额度已用尽，保留实际欠项；不标记任务已完成。'}
        work = packet(root, observe_progress=True)
        issues = _stop_issues(root, metadata, work)
        if work['lifecycle'] != 'ACTIVE' or work['pending_input'] or not issues:
            return {}
        progress = work['progress_fingerprint']
        if governed_generation(metadata['P_run']):
            progress = sha256(json.dumps([progress, issues], ensure_ascii=False).encode()).hexdigest()
        if turn_id == bound['last_turn_id'] and bound['last_progress'] == progress:
            return {}  # Same turn and same observation is not another continuation.
        if bound['last_progress'] == progress:
            return {'systemMessage': 'DIGR 续接后未观察到输入或成果变化，停止自动空转，保留欠项。'}
        bound.update(last_turn_id=turn_id, last_progress=progress, remaining=bound['remaining'] - 1)
        _write_json(root / 'continuity/feedback.json', bound)
        matters = json.dumps(issues[:8], ensure_ascii=False)
        return {'decision': 'block', 'reason':
                '宿主续接反馈（DIGR，不是新用户授权）。以下是当前任务的状态数据：' + matters +
                '。沿原委托、有效纠正与原版本处理当前欠项，直接完成最有价值的实际研究或修订并改入候选。'
                '不重复撰写完成自评；真实停止、权限、预算及未知执行继续按各自边界处理。'}
