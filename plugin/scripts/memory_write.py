#!/usr/bin/env python3
import argparse
import json
from datetime import datetime
from pathlib import Path, PurePosixPath, PureWindowsPath

VALID_SCOPES = {'user', 'group', 'agent', 'workflow', 'system'}


def now_iso():
    return datetime.now().astimezone().isoformat(timespec='seconds')


def load_json(path, default=None):
    if not path.exists():
        return default
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write('\n')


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


def normalize_owner(owner: str):
    raw = owner.strip().replace('\\', '/')
    if not raw:
        raise ValueError(f'Invalid owner: {owner}')
    if PurePosixPath(raw).is_absolute() or PureWindowsPath(raw).is_absolute():
        raise ValueError(f'Invalid owner: {owner}')
    parts = [part for part in raw.split('/') if part]
    if not parts or any(part in {'.', '..'} for part in parts):
        raise ValueError(f'Invalid owner: {owner}')
    return '__'.join(parts)


def build_path(memory_root: Path, scope, owner):
    safe_owner = normalize_owner(owner)
    return memory_root / scope / f'{safe_owner}.json'


def next_memory_id(scope, owner, data):
    items = data.get('items', [])
    n = len(items) + 1
    prefix = owner.replace('/', '_').replace('__', '_')[:24]
    return f'mem_{scope}_{prefix}_{n:03d}'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--state-root', default='~/.openclaw/workspace/bridgefire/state')
    ap.add_argument('scope')
    ap.add_argument('owner')
    ap.add_argument('type')
    ap.add_argument('pairs', nargs='*')
    args = ap.parse_args()

    if args.scope not in VALID_SCOPES:
        raise SystemExit(f'Invalid scope: {args.scope}')

    kwargs = {}
    for arg in args.pairs:
        if '=' not in arg:
            continue
        k, v = arg.split('=', 1)
        kwargs[k] = parse_value(v)

    memory_root = Path(args.state_root).expanduser() / 'memory'
    path = build_path(memory_root, args.scope, args.owner)
    data = load_json(path, default={'scope': args.scope, 'owner': args.owner, 'items': []})
    ts = now_iso()
    safe_owner = normalize_owner(args.owner)

    item = {
        'memory_id': kwargs.pop('memory_id', None) or next_memory_id(args.scope, safe_owner, data),
        'type': args.type,
        'content': kwargs.pop('content', None),
        'tags': kwargs.pop('tags', []),
        'confidence': kwargs.pop('confidence', 1.0),
        'status': kwargs.pop('status', 'active'),
        'source': {
            'channel': kwargs.pop('source_channel', None),
            'message_id': kwargs.pop('source_message_id', None),
            'kind': kwargs.pop('source_kind', 'manual')
        },
        'created_at': kwargs.pop('created_at', ts),
        'updated_at': ts,
        'supersedes': kwargs.pop('supersedes', None)
    }
    if kwargs:
        item['meta'] = kwargs

    data.setdefault('items', []).append(item)
    save_json(path, data)
    print(json.dumps({'path': str(path), 'memory_id': item['memory_id'], 'scope': args.scope, 'owner': args.owner}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
