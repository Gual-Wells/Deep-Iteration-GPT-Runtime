"""Read-only compatibility checks on older task bindings. No Chat executor."""
from .codex_session import _session, _read_json
from .codex_modes import fifth_generation
from .codex_lifecycle import load_lifecycle


_GATE = object()


def require_gate(root, token, *, closed=False):
    root, meta = _session(root)
    if fifth_generation(meta['P_run']) and meta['execution_mode']['L'] == '1.4':
        if token is not _GATE:
            raise ValueError('Use the bound L1.4 chat gate --finalize for the formal result')
        from .codex_live_host import _require_binding
        bound = _binding(root, meta)
        if (not bound or not bound['enabled'] or bound['session_id'] != _require_binding(root, meta)['session_id']
                or (closed and load_lifecycle(root)['status'] != 'CLOSED')):
            raise ValueError('Formal Chat result must belong to the same finalized conversation')


def _binding(root, metadata):
    path = root / 'continuity/feedback.json'
    if not path.exists():
        return None
    value = _read_json(path)
    if (value.get('format') != 'digr-chat-feedback-1' or value.get('P_run') != metadata['P_run']
            or value.get('task_uuid') != metadata['task_uuid']):
        raise ValueError('feedback binding belongs to another task')
    if type(value.get('remaining')) is not int or value['remaining'] < 0 or type(value.get('enabled')) is not bool:
        raise ValueError('unreadable continuation allowance')
    return value
