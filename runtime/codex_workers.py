"""Observe worker dispatch and public returns in the bound host journal, read-only."""
from __future__ import annotations

from hashlib import sha256
import json

from .codex_live_host import _journal, _require_binding


def receipt(root, meta, ref, role, actor, context, *, result=None, work=None, previous=None):
    """The host owns the journal. Task files and assistant prose cannot register a worker."""
    binding = _require_binding(root, meta)
    if context == binding['session_id']:
        raise ValueError('A worker cannot use the current publisher session as an independent context')
    expected = {'task_uuid': meta['task_uuid'], 'P_run': meta['P_run'], 'dispatch_ref': ref,
                'role': role, 'actor': actor, 'context': context}
    if work is not None:
        expected['work'] = work
    assignment = None
    native = {}
    last_native = None
    with _journal(binding) as stream:
        while row := stream.readline():
            if not row.endswith(b'\n'):
                break
            event = json.loads(row)
            entry = event.get('payload', {})
            if not isinstance(entry, dict):
                continue
            if event.get('type') == 'response_item':
                # The real Codex host writes function_call, successful function_call_output,
                # then one or more agent_message items. Never accept an echoed tool call.
                kind = entry.get('type')
                digest = {'session_id': binding['session_id'], 'offset': stream.tell() - len(row),
                          'record_sha256': sha256(row).hexdigest()}
                call_id = entry.get('call_id')
                if (kind == 'function_call' and entry.get('namespace') == 'collaboration'
                        and entry.get('name') == 'spawn_agent' and call_id):
                    try:
                        args = json.loads(entry['arguments'])
                        header = args['message'].split('\n', 1)[0]
                        if not header.startswith('DIGR-WORK '):
                            continue
                        scope = json.loads(header[len('DIGR-WORK '):])
                        if (args.get('fork_turns') == 'none' and args.get('task_name') == actor
                                and context == '/root/' + actor and isinstance(scope, dict)
                                and all(scope.get(k) == v for k, v in expected.items() if k not in ('actor', 'context'))):
                            native[call_id] = digest
                    except (KeyError, TypeError, ValueError, AttributeError):
                        continue
                elif kind == 'function_call_output' and call_id in native:
                    try:
                        response = json.loads(entry['output'])
                    except (KeyError, ValueError, TypeError):
                        continue
                    if isinstance(response, dict) and response.get('task_name') == context and not response.get('error'):
                        assignment = {**digest, 'dispatch': native.pop(call_id)}
                        last_native = context
                elif (kind == 'agent_message' and result is not None and last_native == context
                      and entry.get('author') == context and entry.get('recipient') == '/root'
                      and digest['offset'] > (previous or {}).get('offset', -1)):
                    body = ''.join(part['text'] for part in entry.get('content', [])
                                   if isinstance(part, dict) and part.get('type') == 'input_text')
                    if body.strip() == result or (len(result) >= 32 and result in body):
                        return digest
                continue
            if event.get('type') != 'event_msg':
                continue
            if entry.get('dispatch_ref') != ref:
                continue
            kind = entry.get('type')
            if kind not in ('digr_worker_dispatched', 'digr_worker_returned'):
                continue
            if any(entry.get(k) != v for k, v in expected.items()):
                raise ValueError('Host worker receipt does not match the assigned context, role or task')
            record = {'session_id': binding['session_id'], 'offset': stream.tell() - len(row),
                      'record_sha256': sha256(row).hexdigest()}
            if kind == 'digr_worker_dispatched':
                if assignment is not None:
                    raise ValueError('Ambiguous duplicate host dispatch')
                assignment = record
            elif assignment and result is not None and entry.get('result_sha256') == sha256(result.encode()).hexdigest():
                if record['offset'] > (previous or {}).get('offset', -1):
                    return record
    if result is None and assignment:
        return assignment
    raise ValueError('Missing matching bound host worker dispatch or return receipt')
