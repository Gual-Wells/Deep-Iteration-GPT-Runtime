"""Record real work stages and read bounded, lossless public commentary batches."""
import argparse
import json
import os
from pathlib import Path
import sys
import time
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from runtime import codex_live as live
from runtime import codex_live_host as host


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    work = sub.add_parser('work')
    work.add_argument('--root', type=Path, required=True)
    work.add_argument('--input', type=Path, required=True)
    read = sub.add_parser('read')
    read.add_argument('--root', type=Path, required=True)
    read.add_argument('--reader', required=True)
    read.add_argument('--exchange-id')
    read.add_argument('--max-chars', type=int)
    read.add_argument('--format', choices=('json', 'commentary'), default='json',
                      help='commentary emits one metadata line followed by ready-to-post Markdown')
    read.add_argument('--catch-up', action='store_true', help='label an actual recovery from the same source')
    ack = sub.add_parser('ack')
    ack.add_argument('--root', type=Path, required=True)
    ack.add_argument('--delivery-id', required=True)
    ack.add_argument('--evidence-ref', required=True)
    ack.add_argument('--compact', action='store_true', help='show acknowledgement metadata without repeating the batch')
    bind = sub.add_parser('bind', help='bind actual Codex assistant commentary to this task')
    bind.add_argument('--root', type=Path, required=True)
    bind.add_argument('--session-id', required=True)
    bind.add_argument('--transcript', type=Path, required=True, help='actual Codex session JSONL from the host')
    bind.add_argument('--sessions', type=Path, help='actual Codex sessions directory, defaults to CODEX_HOME/sessions')
    recover = sub.add_parser('recover', help='restore a lost transcript tail from the verified external public snapshot')
    recover.add_argument('--root', type=Path, required=True)
    recover.add_argument('--exchange-id', required=True)
    observe = sub.add_parser('observe', help='read a bounded packet of actual public Main actions')
    observe.add_argument('--root', type=Path, required=True)
    observe.add_argument('--cursor', help='cursor JSON from the previous observation packet')
    observe.add_argument('--limit', type=int, default=8)
    for action in ('next', 'sync', 'watch', 'pump'):
        command = sub.add_parser(action)
        command.add_argument('--root', type=Path, required=True)
        if action != 'sync':
            command.add_argument('--max-chars', type=int, default=1600)
        if action == 'next':
            command.add_argument('--captions', type=Path, help='public Main commentary keyed by operation id with basis, quote and summary')
            command.add_argument('--wait', type=float, default=0)
        if action in {'watch', 'pump'}:
            command.add_argument('--seconds', type=float, required=True)
    args = parser.parse_args(argv)
    try:
        if args.action == 'work':
            value = json.loads(args.input.read_text('utf-8-sig'))
            result = live.emit_work(args.root, **value)
        elif args.action == 'read':
            commentary = args.format == 'commentary'
            max_chars = args.max_chars if args.max_chars is not None else (2000 if commentary else 8000)
            result = live.pending(args.root, reader=args.reader, exchange_id=args.exchange_id,
                                  max_chars=max_chars, catch_up=args.catch_up)
            if commentary:
                header = {key: result.get(key) for key in ('delivery_id', 'visibility', 'remaining')}
                output = json.dumps(header, ensure_ascii=False) + '\n' + result['display_text']
                # Preserve collaborator newlines exactly, including on Windows.
                if hasattr(sys.stdout, 'buffer'):
                    sys.stdout.buffer.write(output.encode('utf-8'))
                else:
                    sys.stdout.write(output)
                return 0
        elif args.action == 'ack':
            result = live.acknowledge(args.root, args.delivery_id, evidence_ref=args.evidence_ref)
            if args.compact:
                result = {key: result[key] for key in
                          ('delivery_id', 'reader', 'source', 'to', 'visibility', 'acknowledged_at')}
        elif args.action == 'bind':
            codex_home = os.environ.get('CODEX_HOME')
            actual_session = os.environ.get('CODEX_THREAD_ID') or os.environ.get('CODEX_SESSION_ID')
            if actual_session is not None and actual_session != args.session_id:
                raise ValueError('The publisher must use the current native host session')
            sessions = args.sessions or (Path(codex_home) / 'sessions' if codex_home else None)
            if sessions is None:
                raise ValueError('Supply the real host --sessions directory')
            result = host.bind(args.root, session_id=args.session_id, transcript=args.transcript, sessions=sessions)
        elif args.action == 'sync':
            result = host.sync(args.root)
        elif args.action == 'recover':
            result = host.recover_exchange(args.root, args.exchange_id)
        elif args.action == 'observe':
            cursor = json.loads(args.cursor) if args.cursor else None
            result = host.observe_main(args.root, cursor=cursor, limit=args.limit)
        elif args.action == 'next':
            captions = json.loads(args.captions.read_text('utf-8-sig')) if args.captions else None
            result = host.next_batch(args.root, max_chars=args.max_chars, wait=args.wait, captions=captions)
        elif args.action == 'pump':
            def publish(**data):
                print(json.dumps({'method': 'publish_commentary', 'params': data}, ensure_ascii=False), flush=True)
            result = host.pump(args.root, publish, seconds=args.seconds, max_chars=args.max_chars)
        else:
            if not 0 < args.seconds <= 600:
                raise ValueError('Use a watch window of up to 600 seconds')
            deadline = time.monotonic() + args.seconds
            offered = set()
            while (remaining := deadline - time.monotonic()) > 0:
                result = host.next_batch(args.root, max_chars=args.max_chars, wait=min(remaining, .5))
                if result['state'] == 'STOP':
                    break
                offer = result.get('offer')
                if offer is not None and offer['delivery_id'] not in offered:
                    print(json.dumps(result, ensure_ascii=False), flush=True)
                    offered.add(offer['delivery_id'])
                if result['state'] == 'AWAITING_COMMENTARY':
                    time.sleep(min(.12, remaining))
            return 0
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, KeyError, TypeError) as error:
        print('DIGR live: ' + str(error), file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
