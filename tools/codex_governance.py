"""Plan and record actual work under a 4.0+ DIGR task."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from runtime import codex_governance as governance


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('preview', 'brief', 'editor-diff', 'batch', 'decide', 'approve', 'plan', 'status', 'collaborations', 'start', 'dispatch', 'record', 'apply', 'abandon',
                                           'select-main', 'resolve-collaboration'))
    parser.add_argument('--root', type=Path, required=True)
    parser.add_argument('--input', type=Path)
    args = parser.parse_args(argv)
    if args.action not in {'status', 'collaborations', 'preview'} and args.input is None:
        parser.error('--input is required for mutations')
    try:
        if args.action == 'preview' and args.input is None:
            result = governance.preview(args.root)
        elif args.action == 'status':
            result = governance.status(args.root)
        elif args.action == 'collaborations':
            result = governance.collaboration_status(args.root)
        else:
            supplied = json.loads(args.input.read_text(encoding='utf-8-sig'))
            if not isinstance(supplied, dict):
                raise ValueError('Supply one JSON object')
            if args.action == 'preview':
                result = governance.configure(args.root, supplied, preview_only=True)
            elif args.action == 'brief':
                result = governance.brief(args.root, supplied)
            elif args.action == 'editor-diff':
                from runtime.codex_presentation import compare
                result = compare(args.root, supplied['exchange_id'])
            else:
                result = (governance.configure(args.root, supplied) if args.action == 'plan'
                      else governance.operate(args.root, args.action, supplied))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(json.dumps({'error': str(error)}, ensure_ascii=False))
        return 2
