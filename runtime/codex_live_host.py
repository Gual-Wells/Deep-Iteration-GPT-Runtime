"""Task-scoped publication to a bound Codex host conversation."""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import time

from . import codex_live as live
from .codex_modes import hosted_live_generation
from .codex_session import _read_json, _session, _write_json


_READER = 'bound-host'
_DELIVERY = 'HOST_COMMENTARY_VERIFIED'


def _directory(root: Path) -> Path:
    directory = root / 'live/host'
    _literal(directory)
    return directory


def _literal(path: Path) -> Path:
    path = path.absolute()
    if '..' in path.parts or any(part.is_symlink() or getattr(part, 'is_junction', lambda: False)()
                                  for part in reversed((path, *path.parents))):
        raise ValueError('Use a literal path for the bound host journal and task state')
    return path


def _metadata(root: Path) -> tuple[Path, dict]:
    root, metadata = _session(root)
    if not hosted_live_generation(metadata['P_run']):
        raise ValueError('Verified host publication requires a 4.0.1 or newer task')
    return root, metadata


def _files(root: Path, metadata: dict) -> dict | None:
    path = _directory(root) / 'binding.json'
    if not path.is_file():
        return None
    binding = _read_json(_literal(path))
    if (binding['P_run'], binding['task_uuid']) != (metadata['P_run'], metadata['task_uuid']):
        raise ValueError('The live host binding belongs to another task or pin')
    return binding


def _journal(binding: dict):
    path = _literal(Path(binding['transcript']))
    handle = path.open('rb')
    try:
        observed = os.fstat(handle.fileno())
        header = handle.readline(1_000_000)
        meta = json.loads(header.decode('utf-8-sig'))
        if (meta.get('type') != 'session_meta' or meta.get('payload', {}).get('id') != binding['session_id']
                or (observed.st_dev, observed.st_ino) != tuple(binding['file_identity'])
                or sha256(header).hexdigest() != binding['header_sha256']):
            raise ValueError('The bound Codex journal was replaced or belongs to another session')
    except BaseException:
        handle.close()
        raise
    return handle


def bind(root: Path, *, session_id: str, transcript: Path, sessions: Path) -> dict:
    """Bind the transcript the hosting Codex session actually writes."""
    from .codex_council import _writer
    root, metadata = _metadata(root)
    live._id(session_id)
    path, sessions = _literal(transcript), _literal(sessions)
    if path.suffix != '.jsonl' or not path.is_relative_to(sessions):
        raise ValueError('Select the actual JSONL journal from the host Codex sessions directory')
    with path.open('rb') as stream:
        info = os.fstat(stream.fileno())
        header = stream.readline(1_000_000)
    binding = {'format': 'digr-live-host-1', 'task_uuid': metadata['task_uuid'], 'P_run': metadata['P_run'],
               'session_id': session_id, 'transcript': str(path), 'file_identity': [info.st_dev, info.st_ino],
               'header_sha256': sha256(header).hexdigest()}
    with _journal(binding), _writer(_directory(root)):
        previous = _files(root, metadata)
        if previous == binding:
            return previous
        if _offer(root) is not None:
            raise ValueError('Recover the pending batch in its original conversation before rebinding')
        _write_json(_directory(root) / 'binding.json', binding)
    return binding


def _offer_path(root: Path) -> Path:
    return _directory(root) / 'offer.json'


def _offer(root: Path) -> dict | None:
    path = _offer_path(root)
    return _read_json(_literal(path)) if path.is_file() else None


def _require_binding(root: Path, metadata: dict) -> dict:
    binding = _files(root, metadata)
    if binding is None:
        raise ValueError('Bind the actual live host conversation for this task')
    with _journal(binding):
        pass
    return binding


def require_publisher(root: Path, metadata: dict) -> None:
    """A paid send starts only after this conversation has verified a publication."""
    if not hosted_live_generation(metadata['P_run']):
        return
    binding = _require_binding(root, metadata)
    path = _directory(root) / 'last-publication.json'
    if (not path.is_file() or _read_json(_literal(path)).get('binding') != binding):
        raise ValueError('Publish and verify the initial live work in this conversation before sending')


def _sources(root: Path):
    yield from ('foundation', 'stages', 'work')
    exchanges = _literal(root / 'consult/exchanges')
    if exchanges.is_dir():
        for entry in sorted(exchanges.iterdir()):
            if live._ID.fullmatch(entry.name) and _literal(entry).is_dir():
                yield 'public-' + entry.name


def _unread(root: Path):
    for source in _sources(root):
        items = live.source_items(root, source)
        cursor = live.cursor_for(root, _READER, source, items)
        if cursor['index'] < len(items):
            yield source, items, cursor['index']


def status(root: Path, metadata: dict) -> dict:
    """Read publication obligations without creating or advancing a batch."""
    binding = _files(root, metadata)
    pending = [{'source': source, 'events_unpublished': len(items) - index}
               for source, items, index in _unread(root)]
    inflight, terminal_missing = [], []
    for source in _sources(root):
        if source.startswith('public-'):
            exchange = source.removeprefix('public-')
            attempt = root / 'consult/exchanges' / exchange / 'attempt.json'
            if attempt.is_file():
                record = _read_json(attempt)
                if record.get('transport_status') == 'ATTEMPTED':
                    inflight.append(exchange)
                elif record.get('finished_at') and _read_json(attempt.with_name('request.json')).get('stream'):
                    if not any(item.get('event') == 'finished' for item in live.source_items(root, source)):
                        terminal_missing.append(exchange)
    issues = ['Publish pending live work in the bound host conversation: ' + item['source'] for item in pending]
    issues.extend('The public stream is still in flight: ' + exchange for exchange in inflight)
    issues.extend('Recover the terminal public event of the observed exchange: ' + exchange for exchange in terminal_missing)
    if pending and not binding:
        issues.append('Bind the actual live host conversation and recover its pending public events')
    return {'session_id': binding['session_id'] if binding else None, 'pending': pending,
            'in_flight': inflight, 'terminal_missing': terminal_missing, 'closure_issues': issues}


def observe_main(root: Path, *, cursor: dict | None = None, limit: int = 8) -> dict:
    """Project bounded public Main actions without touching publication or work state."""
    root, metadata = _metadata(root)
    if type(limit) is not int or not 1 <= limit <= 8:
        raise ValueError('Observe between one and eight public actions')
    identity = {'P_run': metadata['P_run'], 'task_uuid': metadata['task_uuid']}
    plan_path = _literal(root / 'governance/current.json')
    work_plan = _read_json(plan_path) if plan_path.is_file() else {}
    if work_plan and any(work_plan.get(key) != value for key, value in identity.items()):
        raise ValueError('The public work plan belongs to another task or pin')
    sources = {'foundation': live.source_items(root, 'foundation'), 'stages': work_plan.get('stage_events', []),
               'work': live.source_items(root, 'work')}
    owners = {line: route['actor'] for line, route in work_plan.get('routes', {}).items()}
    main_actors = {'Main', *owners.values()}

    def belongs_to_main(item):
        if 'main_action' in item:
            return item['main_action'] is True
        actor = item['actor']
        line = item.get('line')
        return actor == owners[line] if line in owners else actor in main_actors

    if cursor is not None and (not isinstance(cursor, dict) or any(cursor.get(key) != value for key, value in identity.items())):
        raise ValueError('The observation cursor belongs to another task or pin')
    positions = (cursor or {}).get('sources', {})
    if not isinstance(positions, dict) or (cursor is not None and positions.keys() != sources.keys()):
        raise ValueError('Invalid Main observation cursor')
    indexes = {}
    for source, items in sources.items():
        position = positions.get(source, {})
        if not isinstance(position, dict):
            raise ValueError('Invalid Main observation cursor position')
        index = position.get('index', 0)
        if (type(index) is not int or not 0 <= index <= len(items) or (position and
                sha256(live._bytes(items[:index])).hexdigest() != position.get('sha256'))):
            raise ValueError('The observed public work history changed')
        indexes[source] = index

    events = []
    while len(events) < limit:
        eligible = []
        for source, items in sources.items():
            index = indexes[source]
            while index < len(items) and not belongs_to_main(items[index]):
                index += 1
            indexes[source] = index
            if index < len(items):
                eligible.append((_stamp(items[index]['at']), source))
        if not eligible:
            break
        _, source = min(eligible)
        item = sources[source][indexes[source]]
        indexes[source] += 1
        body = item['text']
        excerpt = body[:800]
        label = live._work_label(item, True)
        events.append({key: item[key] for key in ('operation_id', 'at', 'actor', 'kind', 'unit', 'stage')}
                      | {'line': item.get('line', ''), 'label': label, 'public_summary': excerpt,
                         'summary_truncated': len(body) != len(excerpt)})
    next_position = {source: {'index': index, 'sha256': sha256(live._bytes(sources[source][:index])).hexdigest()}
                     for source, index in indexes.items()}
    return {'format': 'digr-main-observation-1', **identity, 'events': events,
            'cursor': {**identity, 'sources': next_position}}


def _stamp(value: str) -> datetime:
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        raise ValueError('Host and public event times must identify a timezone')
    return stamp.astimezone(timezone.utc)


def _published(binding: dict, offer: dict) -> dict | None:
    with _journal(binding) as stream:
        offset = offer['transcript_offset']
        if os.fstat(stream.fileno()).st_size < offset:
            raise ValueError('The bound host transcript was truncated')
        stream.seek(offset)
        while row := stream.readline():
            if not row.endswith(b'\n'):
                break  # A live transcript might still be appending this line.
            item = json.loads(row)
            value = item.get('payload', {})
            if (item.get('type') == 'response_item' and value.get('type') == 'message'
                    and value.get('role') == 'assistant' and value.get('phase') == 'commentary'):
                text = ''.join(part.get('text', '') for part in value.get('content', [])
                               if part.get('type') == 'output_text')
                if text == offer['message']:
                    return {'session_id': binding['session_id'], 'at': _stamp(item['timestamp']).isoformat(),
                            'transcript_offset': offset, 'record_sha256': sha256(row).hexdigest()}
            offset = stream.tell()
    return None


def _sync(root: Path, binding: dict) -> dict:
    offer = _offer(root)
    if offer is None:
        return {'state': 'IDLE'}
    publication = _published(binding, offer)
    if publication is None:
        return {'state': 'AWAITING_COMMENTARY', 'offer': offer}
    terminal = next((item for item in live.source_items(root, offer['source'])
                     if item.get('event') == 'finished'), None)
    publication['after_terminal'] = bool(terminal and _stamp(terminal['at']) < _stamp(publication['at']))
    if terminal:
        publication['terminal_at'] = terminal['at']
    reference = f"{binding['transcript']}@{publication['transcript_offset']}"
    result = live._acknowledge(root, offer['delivery_id'], evidence_ref=reference, publication=publication)
    _write_json(_directory(root) / 'last-publication.json', {'binding': binding, 'publication': result['publication']})
    _offer_path(root).unlink()
    return {'state': _DELIVERY, 'delivery_id': offer['delivery_id'], 'publication': result['publication']}


def sync(root: Path) -> dict:
    from .codex_council import _writer
    root, metadata = _metadata(root)
    with _writer(_directory(root)):
        return _sync(root, _require_binding(root, metadata))


def recover_exchange(root: Path, exchange_id: str) -> dict:
    """Restore a lost public tail only from the finished exchange's verified bytes."""
    from . import codex_consult as consult
    root, _ = _metadata(root)
    live._id(exchange_id)
    with consult._exchange_writer(root, exchange_id):
        directory, attempt, request = consult._load(root, exchange_id)
        finished = attempt.get('finished_at')
        if not request.get('stream') or not finished or attempt.get('transport_status') == 'ATTEMPTED':
            raise ValueError('The exchange has no recoverable observed terminal stream')
        path = _literal(directory / 'public.events.jsonl')
        saved = path.read_bytes() if path.is_file() else b''
        end = saved.rfind(b'\n') + 1
        prefix = saved[:end]
        events = [json.loads(row) for row in prefix.splitlines()]
        if any(item.get('event') == 'finished' for item in events):
            return {'exchange_id': exchange_id, 'state': 'TERMINAL_ALREADY_PRESENT'}
        previous = ''.join(item['text'] for item in events if item.get('event') == 'public_delta')
        public = _literal(directory / 'public.md')
        body = public.read_bytes().decode('utf-8') if public.is_file() else ''
        if not body.startswith(previous):
            raise ValueError('The public event prefix differs from the verified public snapshot')
        if body and sha256(body.encode('utf-8')).hexdigest() != attempt.get('public_sha256'):
            raise ValueError('The public snapshot differs from the observed exchange')
        tail = body[len(previous):]
        sequence = max((item.get('sequence', 0) for item in events), default=0) + 1
        base = {'exchange_id': exchange_id, 'at': finished, 'recovered_from_public_snapshot': True}
        restored = [{'event': 'public_delta', 'sequence': sequence, 'text': tail, **base}] if tail else []
        restored.append({'event': 'finished', 'sequence': sequence + len(restored), **base,
                         **{key: attempt.get(key) for key in ('transport_status', 'public_status',
                                                            'billing_status', 'known_cost_usd')}})
        consult._write_bytes(path, prefix + b''.join(live._bytes(item) + b'\n' for item in restored))
        return {'exchange_id': exchange_id, 'state': 'RECOVERED_FROM_PUBLIC_SNAPSHOT', 'characters': len(tail)}


def next_batch(root: Path, *, max_chars: int = 1600, wait: float = 0) -> dict:
    """Provide one durable batch to a publisher while the real work continues."""
    from .codex_council import _writer
    if not 0 <= wait <= 30:
        raise ValueError('Use a publication polling wait between 0 and 30 seconds')
    root, metadata = _metadata(root)
    end = time.monotonic() + wait
    while True:
        with _writer(_directory(root)):
            binding = _require_binding(root, metadata)
            checked = _sync(root, binding)
            if checked['state'] == 'AWAITING_COMMENTARY':
                return checked
            earliest = min(_unread(root), key=lambda row: _stamp(row[1][row[2]]['at']), default=None)
            if earliest is not None:
                source, items, index = earliest
                exchange = source.removeprefix('public-') if source.startswith('public-') else None
                terminal = any(item.get('event') == 'finished' for item in items)
                catch_up = terminal and items[index].get('event') != 'finished'
                batch = live.pending(root, reader=_READER, exchange_id=exchange, max_chars=max_chars,
                                     catch_up=catch_up,
                                     stage_source=source if source in live._STAGE_SOURCES else None)
                with _journal(binding) as stream:
                    offset = stream.seek(0, os.SEEK_END)
                marker = '\n\n<!-- digr-live:' + batch['delivery_id'] + ' -->'
                offer = {'delivery_id': batch['delivery_id'], 'source': source, 'transcript_offset': offset,
                         'message': batch['display_text'] + marker, 'catch_up': catch_up}
                _write_json(_offer_path(root), offer)
                return {'state': 'PUBLISH_COMMENTARY', 'offer': offer}
            if checked['state'] == _DELIVERY:
                return checked
        if time.monotonic() >= end:
            return {'state': 'IDLE'}
        time.sleep(min(.12, max(0, end - time.monotonic())))
