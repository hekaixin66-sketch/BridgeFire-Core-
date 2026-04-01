#!/usr/bin/env python3
import argparse
import json
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
MEMORY_WRITE = SCRIPT_DIR / 'memory_write.py'
PYTHON = sys.executable or 'python'

AUTO_EVENT_CANDIDATES = {
    'draft_done': lambda ev, task: {
        'scope': 'workflow',
        'owner': task.get('workflow_type', 'default'),
        'type': 'workflow_progress',
        'content': 'Draft stage completed successfully.',
        'tags': ['workflow', 'draft', 'progress']
    },
    'review_passed': lambda ev, task: {
        'scope': 'workflow',
        'owner': task.get('workflow_type', 'default'),
        'type': 'workflow_progress',
        'content': 'Review stage passed and task advanced.',
        'tags': ['workflow', 'review', 'progress']
    },
    'publish_verify_passed': lambda ev, task: {
        'scope': 'workflow',
        'owner': task.get('workflow_type', 'default'),
        'type': 'workflow_lesson',
        'content': 'Verify stage passed with structured publish result.',
        'tags': ['workflow', 'verify', 'publish']
    }
}


def run_json(cmd):
    p = subprocess.run(cmd, text=True, capture_output=True)
    if p.returncode != 0:
        raise RuntimeError(p.stderr or p.stdout)
    return json.loads(p.stdout)


def load_json(path, default=None):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding='utf-8'))


def load_task(state_root: Path, task_id: str):
    path = state_root / 'tasks' / f'{task_id}.json'
    if not path.exists():
        raise FileNotFoundError(task_id)
    return load_json(path)


def load_events(state_root: Path, task_id: str):
    items = []
    events_dir = state_root / 'events'
    for path in sorted(events_dir.glob('*.jsonl')):
        with open(path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    ev = json.loads(line)
                except Exception:
                    continue
                if ev.get('task_id') == task_id:
                    items.append(ev)
    items.sort(key=lambda x: x.get('timestamp', ''))
    return items


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--state-root', default='~/.openclaw/workspace/bridgefire/state')
    ap.add_argument('task_id')
    args = ap.parse_args()

    state_root = Path(args.state_root).expanduser()
    task = load_task(state_root, args.task_id)
    events = load_events(state_root, args.task_id)

    written = []
    seen = set()
    for ev in events:
        candidate = AUTO_EVENT_CANDIDATES.get(ev.get('event_type'))
        if not candidate:
            continue
        data = candidate(ev, task)
        key = (data['scope'], data['owner'], data['type'], data['content'])
        if key in seen:
            continue
        seen.add(key)
        out = run_json([
            PYTHON, str(MEMORY_WRITE), '--state-root', str(state_root),
            data['scope'], data['owner'], data['type'],
            f'content={data["content"]}',
            f'tags={json.dumps(data.get("tags", []), ensure_ascii=False)}',
            'source_kind=auto_event_lesson'
        ])
        written.append(out)

    print(json.dumps({'task_id': args.task_id, 'written_count': len(written), 'items': written}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
