#!/usr/bin/env python3
import argparse
import json
from datetime import datetime
from pathlib import Path


def now_iso():
    return datetime.now().astimezone().isoformat(timespec='seconds')


def parse_value(v):
    v = v.strip()
    if v in ('null', 'None'):
        return None
    if v in ('true', 'True'):
        return True
    if v in ('false', 'False'):
        return False
    if (v.startswith('{') and v.endswith('}')) or (v.startswith('[') and v.endswith(']')):
        return json.loads(v)
    return v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--state-root', default='~/.openclaw/workspace/bridgefire/state')
    ap.add_argument('task_id')
    ap.add_argument('event_type')
    ap.add_argument('agent_id')
    ap.add_argument('pairs', nargs='*')
    args = ap.parse_args()

    state_root = Path(args.state_root).expanduser()
    events_dir = state_root / 'events'
    events_dir.mkdir(parents=True, exist_ok=True)

    payload = {}
    stage = None
    source_channel = None
    source_message_id = None

    for arg in args.pairs:
        if '=' not in arg:
            continue
        k, v = arg.split('=', 1)
        val = parse_value(v)
        if k == 'stage':
            stage = val
        elif k == 'source_channel':
            source_channel = val
        elif k == 'source_message_id':
            source_message_id = val
        else:
            payload[k] = val

    ts = now_iso()
    event = {
        'event_id': f'evt_{args.task_id}_{int(datetime.now().timestamp())}',
        'task_id': args.task_id,
        'event_type': args.event_type,
        'agent_id': args.agent_id,
        'timestamp': ts,
        'stage': stage,
        'payload': payload,
        'source': {
            'channel': source_channel,
            'message_id': source_message_id,
        },
    }

    day = datetime.now().strftime('%Y-%m-%d')
    path = events_dir / f'{day}.jsonl'
    with open(path, 'a', encoding='utf-8') as f:
        f.write(json.dumps(event, ensure_ascii=False) + '\n')

    print(json.dumps(event, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
