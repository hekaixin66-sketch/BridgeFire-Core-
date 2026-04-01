#!/usr/bin/env python3
import argparse
import json
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
APPEND = SCRIPT_DIR / 'append_event.py'
NORMALIZER = SCRIPT_DIR / 'state_block_normalizer.py'
PYTHON = sys.executable or 'python'


def sh(args):
    return subprocess.run(args, text=True, capture_output=True)


def run_json(args, step_name):
    r = sh(args)
    if r.returncode != 0:
        print(r.stderr or r.stdout, file=sys.stderr)
        raise RuntimeError(f'{step_name}_failed')
    try:
        return json.loads(r.stdout)
    except Exception:
        print(r.stdout, file=sys.stderr)
        raise RuntimeError(f'{step_name}_invalid_json')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--state-root', default='~/.openclaw/workspace/bridgefire/state')
    ap.add_argument('agent_id')
    ap.add_argument('text')
    args = ap.parse_args()

    try:
        normalized = run_json([PYTHON, str(NORMALIZER), args.text], 'normalize')
    except RuntimeError:
        sys.exit(2)

    task_id = normalized.get('task_id')
    event_type = normalized.get('task_stage')
    fields = normalized.get('fields', {})
    raw = normalized.get('raw', {})

    if not task_id or not event_type:
        print('Missing task_id or task_stage', file=sys.stderr)
        sys.exit(3)

    append_args = [PYTHON, str(APPEND), '--state-root', args.state_root, task_id, event_type, args.agent_id]
    stage_hint = raw.get('stage') or raw.get('phase')
    if stage_hint:
        append_args.append(f'stage={stage_hint}')

    for k, v in fields.items():
        if isinstance(v, (dict, list, bool)) or v is None:
            append_args.append(f'{k}={json.dumps(v, ensure_ascii=False)}')
        else:
            append_args.append(f'{k}={v}')

    try:
        append_out = run_json(append_args, 'append_event')
    except RuntimeError:
        sys.exit(4)

    result = {
        'task_id': task_id,
        'normalized': normalized,
        'append': append_out,
    }
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
