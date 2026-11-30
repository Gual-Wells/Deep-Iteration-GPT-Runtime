"""Save or recover public research understanding in a generation-3 task."""
from pathlib import Path
import argparse
import json
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from runtime import codex_continuity


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('checkpoint', 'packet'))
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--input', type=Path)
    args = parser.parse_args(argv)
    try:
        if args.action == 'packet':
            result = codex_continuity.packet(args.root)
        else:
            if args.input is None:
                raise ValueError('--input must contain actual public work')
            result = codex_continuity.checkpoint(args.root, json.loads(args.input.read_text(encoding='utf-8-sig')))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, TypeError, KeyError) as error:
        print(json.dumps({'error': str(error)}, ensure_ascii=False))
        return 2


if __name__ == '__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    raise SystemExit(main())
