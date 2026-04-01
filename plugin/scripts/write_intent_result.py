#!/usr/bin/env python3
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def save_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write('\n')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--state-root', default='~/.openclaw/workspace/bridgefire/state')
    ap.add_argument('--intent-id', required=True)
    ap.add_argument('--status', default='completed')
    ap.add_argument('--agent-id', default='')
    ap.add_argument('--text', default='')
    ap.add_argument('--result-file', default='')
    args = ap.parse_args()

    state_root = Path(args.state_root).expanduser()
    tool_intents = state_root / 'tool_intents'
    out = tool_intents / f'{args.intent_id}.result.json'

    if args.result_file:
        data = json.load(open(Path(args.result_file).expanduser(), 'r', encoding='utf-8'))
    else:
        data = {
            'intent_id': args.intent_id,
            'status': args.status,
            'agent_id': args.agent_id or None,
            'text': args.text,
            'written_at': now_iso(),
        }

    data.setdefault('intent_id', args.intent_id)
    data.setdefault('status', args.status)
    data.setdefault('written_at', now_iso())
    save_json(out, data)
    print(json.dumps({'ok': True, 'intent_id': args.intent_id, 'path': str(out), 'result': data}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
