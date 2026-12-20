"""Export a complete Chat kit or read task-scoped known-work feedback."""
from pathlib import Path
import argparse
import json
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import legacy_chat_runtime as codex_chat
from runtime.codex_execution import packet


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    export = sub.add_parser('export', help='new output directory; no account installation or live fetch')
    export.add_argument('--out', type=Path, required=True)
    export.add_argument('--pin', required=True, help='caller-selected installed-version@full-commit-SHA')
    for action in ('packet', 'opening', 'bind', 'unbind', 'feedback', 'gate', 'mcp'):
        command = sub.add_parser(action)
        command.add_argument('--root', type=Path, required=True)
        if action == 'bind':
            command.add_argument('--session-id', required=True)
            command.add_argument('--max-continuations', required=True, type=int)
        elif action == 'feedback':
            command.add_argument('--event', required=True, help='actual Stop JSON file or - for stdin')
        elif action == 'gate':
            command.add_argument('--session-id', required=True)
            command.add_argument('--finalize', action='store_true')
        elif action == 'mcp':
            command.add_argument('--session-id', required=True)
            command.add_argument('--port', type=int, help='serve on loopback HTTP; omit for stdio')
            command.add_argument('--token-file', type=Path, help='opaque bearer token for loopback HTTP')
    args = parser.parse_args(argv)
    try:
        if args.action == 'export':
            result = codex_chat.export_kit(Path(__file__).resolve().parents[1], args.out, args.pin)
        elif args.action == 'packet':
            result = packet(args.root)
        elif args.action == 'opening':
            result = codex_chat.opening(args.root)
        elif args.action == 'bind':
            result = codex_chat.bind(args.root, session_id=args.session_id, max_continuations=args.max_continuations)
        elif args.action == 'unbind':
            result = codex_chat.unbind(args.root)
        elif args.action == 'gate':
            result = codex_chat.control(args.root, session_id=args.session_id,
                                         action='finalize' if args.finalize else 'status')
        elif args.action == 'mcp':
            from legacy_chat_mcp import serve
            serve(args.root, args.session_id, port=args.port, token_file=args.token_file)
            return 0
        else:
            raw = sys.stdin.read() if args.event == '-' else Path(args.event).read_text(encoding='utf-8-sig')
            result = codex_chat.feedback(args.root, json.loads(raw))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, TypeError, KeyError) as error:
        if args.action == 'feedback':
            # Hook failure must not turn into a fabricated completion or loop.
            print(json.dumps({'systemMessage': 'DIGR 无法核实任务续接状态：' + str(error)}, ensure_ascii=False))
            return 0  # Stop interprets exit 2 as a continuation request.
        else:
            print(json.dumps({'error': str(error)}, ensure_ascii=False),
                  file=sys.stderr if args.action == 'mcp' else sys.stdout)
        return 2


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    raise SystemExit(main())
