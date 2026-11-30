"""Portable Main bridge. No model requests, scheduler or additional authority."""
from pathlib import Path
import argparse
import json
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from runtime import codex_main


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('claim', 'packet', 'apply', 'reconcile'))
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--input', type=Path)
    args = parser.parse_args(argv)
    try:
        if args.action == 'packet':
            result = codex_main.packet(args.root)
        else:
            if args.input is None:
                raise ValueError('--input must contain actual host/public decision facts')
            supplied = json.loads(args.input.read_text(encoding='utf-8-sig'))
            if not isinstance(supplied, dict):
                raise ValueError('--input needs a JSON object')
            result = getattr(codex_main, args.action)(args.root, supplied)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(json.dumps({'error': str(error)}, ensure_ascii=False))
        return 2


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    raise SystemExit(main())
