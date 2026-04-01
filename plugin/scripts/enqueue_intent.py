#!/usr/bin/env python3
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


def now_id(prefix):
    return f"{prefix}_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f')}"


def save_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write('\n')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--state-root', default='~/.openclaw/workspace/bridgefire/state')
    ap.add_argument('--tool', default='sessions_send')
    ap.add_argument('--task-id', required=True)
    ap.add_argument('--task-stage', required=True)
    ap.add_argument('--session-key', required=True)
    ap.add_argument('--agent-id', required=True)
    ap.add_argument('--message', required=True)
    ap.add_argument('--timeout-seconds', type=int, default=20)
    args = ap.parse_args()

    state_root = Path(args.state_root).expanduser()
    intents_dir = state_root / 'tool_intents'
    intent_id = now_id('send' if args.tool == 'sessions_send' else 'intent')

    payload = {
        'intent_id': intent_id,
        'tool': args.tool,
        'created_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'status': 'pending',
        'params': {
            'sessionKey': args.session_key,
            'agentId': args.agent_id,
            'message': args.message,
            'timeoutSeconds': args.timeout_seconds,
            'task_id': args.task_id,
            'task_stage': args.task_stage
        }
    }

    out = intents_dir / f'{intent_id}.json'
    save_json(out, payload)
    print(json.dumps({'ok': True, 'intent_id': intent_id, 'path': str(out), 'intent': payload}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
