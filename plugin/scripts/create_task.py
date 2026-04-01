#!/usr/bin/env python3
import argparse
import json
from datetime import datetime
from pathlib import Path


def now_iso():
    return datetime.now().astimezone().isoformat(timespec='seconds')


def next_task_id(tasks_dir: Path, prefix='task'):
    day = datetime.now().strftime('%Y%m%d')
    existing = sorted(tasks_dir.glob(f'{prefix}_{day}_*.json'))
    nums = []
    for p in existing:
        try:
            nums.append(int(p.stem.split('_')[-1]))
        except Exception:
            pass
    n = (max(nums) + 1) if nums else 1
    return f'{prefix}_{day}_{n:03d}'


def load_json(path):
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write('\n')


def append_event(events_dir: Path, event):
    events_dir.mkdir(parents=True, exist_ok=True)
    day = datetime.now().strftime('%Y-%m-%d')
    path = events_dir / f'{day}.jsonl'
    with open(path, 'a', encoding='utf-8') as f:
        f.write(json.dumps(event, ensure_ascii=False) + '\n')


def ensure_active_index(indexes_dir: Path, task_id: str):
    path = indexes_dir / 'active_tasks.json'
    data = load_json(path) if path.exists() else {'active': []}
    if task_id not in data.get('active', []):
        data.setdefault('active', []).append(task_id)
    save_json(path, data)


def ensure_tasks_by_chat(indexes_dir: Path, task_id: str, channel: str, group_id: str):
    path = indexes_dir / 'tasks_by_chat.json'
    data = load_json(path) if path.exists() else {}
    key = f'{channel}__{group_id}'
    arr = data.get(key, [])
    if task_id not in arr:
        arr.append(task_id)
    data[key] = arr
    save_json(path, data)


def ensure_tasks_by_type(indexes_dir: Path, task_id: str, workflow_type: str):
    path = indexes_dir / 'tasks_by_workflow_type.json'
    data = load_json(path) if path.exists() else {}
    arr = data.get(workflow_type, [])
    if task_id not in arr:
        arr.append(task_id)
    data[workflow_type] = arr
    save_json(path, data)


def resolve_workflow_path(workflow_type: str, workflow_file: str):
    if workflow_file:
        path = Path(workflow_file).expanduser()
        if not path.exists():
            raise SystemExit(f'workflow file not found: {path}')
        return path.resolve()
    candidate = Path(__file__).resolve().parents[1] / 'examples' / f'{workflow_type}.json'
    if candidate.exists():
        return candidate
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--state-root', default='~/.openclaw/workspace/bridgefire/state')
    ap.add_argument('--template', default='')
    ap.add_argument('--prefix', default='task')
    ap.add_argument('--channel', default='feishu')
    ap.add_argument('--user-id', default='')
    ap.add_argument('--goal', default='Run a generic BridgeFire workflow')
    ap.add_argument('--workflow-type', default='demo-content-workflow')
    ap.add_argument('--workflow-file', default='')
    ap.add_argument('topic')
    ap.add_argument('group_id')
    args = ap.parse_args()

    state_root = Path(args.state_root).expanduser()
    tasks_dir = state_root / 'tasks'
    events_dir = state_root / 'events'
    indexes_dir = state_root / 'indexes'
    template_path = Path(args.template).expanduser() if args.template else Path(__file__).resolve().parents[1] / 'templates' / 'task.template.v1.json'
    workflow_path = resolve_workflow_path(args.workflow_type, args.workflow_file)
    workflow = load_json(workflow_path) if workflow_path else None

    task = load_json(template_path)
    task_id = next_task_id(tasks_dir, args.prefix)
    ts = now_iso()

    task['task_id'] = task_id
    task['workflow_type'] = args.workflow_type
    task['topic'] = args.topic
    task['group_id'] = args.group_id
    task['channel'] = args.channel
    task['user_id'] = args.user_id or None
    task['goal'] = args.goal
    task['created_at'] = ts
    task['updated_at'] = ts
    task.setdefault('status', {})['workflow'] = 'created'
    if workflow:
        for stage in workflow.get('stages', []):
            stage_id = stage.get('id')
            if stage_id:
                task['status'].setdefault(stage_id, 'pending')
        task['status']['current_stage'] = workflow.get('entry_stage') or task['status'].get('current_stage') or 'draft'
    elif 'current_stage' not in task['status']:
        task['status']['current_stage'] = 'draft'
    task.setdefault('artifacts', {}).setdefault('brief', {})['topic'] = args.topic
    task['artifacts']['brief']['goal'] = args.goal
    if workflow_path:
        task.setdefault('meta', {})['workflow_path'] = str(workflow_path)

    task_path = tasks_dir / f'{task_id}.json'
    save_json(task_path, task)

    indexes_dir.mkdir(parents=True, exist_ok=True)
    ensure_active_index(indexes_dir, task_id)
    ensure_tasks_by_chat(indexes_dir, task_id, args.channel, args.group_id)
    ensure_tasks_by_type(indexes_dir, task_id, args.workflow_type)

    append_event(events_dir, {
        'event_id': f'evt_{task_id}_001',
        'task_id': task_id,
        'event_type': 'task_created',
        'agent_id': 'bridgefire',
        'timestamp': ts,
        'stage': task['status']['current_stage'],
        'payload': {
            'topic': args.topic,
            'group_id': args.group_id,
            'channel': args.channel,
            'user_id': args.user_id or None,
            'goal': args.goal,
            'workflow_type': args.workflow_type,
            'workflow_path': str(workflow_path) if workflow_path else None
        },
        'source': {
            'channel': args.channel,
            'message_id': None
        }
    })

    print(json.dumps({
        'task_id': task_id,
        'path': str(task_path),
        'workflow_type': args.workflow_type,
        'workflow_path': str(workflow_path) if workflow_path else None
    }, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
