"""Record generation-3 issue review; no model calls or automatic judgments."""
from pathlib import Path
import argparse
import json
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from runtime import codex_review


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('open', 'file', 'answer', 'rule', 'reopen', 'rebind', 'status'))
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--input', type=Path)
    args = parser.parse_args(argv)
    try:
        if args.action == 'status':
            result = codex_review.status(args.root)
        else:
            if args.input is None:
                raise ValueError('--input must contain actual public review facts')
            supplied = json.loads(args.input.read_text(encoding='utf-8-sig'))
            if not isinstance(supplied, dict):
                raise ValueError('--input needs a JSON object')
            result = codex_review.operate(args.root, args.action, supplied)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 2 if result['status'] == 'STALE' else 0
    except (ValueError, TypeError, KeyError, OSError) as error:
        print(json.dumps({'error': str(error)}, ensure_ascii=False))
        return 2


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    raise SystemExit(main())
