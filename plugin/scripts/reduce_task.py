#!/usr/bin/env python3
import argparse
import json
from datetime import datetime
from pathlib import Path

TERMINAL = {'completed', 'failed', 'cancelled'}
BLOCKED_EVENTS = {'publish_blocked'}
EVENT_ALIASES = {
    'copy_generated': 'draft_done',
    'publish_succeeded': 'publish_verify_passed',
}


def load_json(path):
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write('\n')


def load_events_for_task(events_dir: Path, task_id: str):
    items = []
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


def ensure_active(indexes_dir: Path, task_id: str, workflow_status: str):
    active_path = indexes_dir / 'active_tasks.json'
    active = load_json(active_path) if active_path.exists() else {'active': []}
    arr = active.get('active', [])
    if workflow_status in TERMINAL:
        arr = [x for x in arr if x != task_id]
    else:
        if task_id not in arr:
            arr.append(task_id)
    active['active'] = arr
    save_json(active_path, active)


def payload_set(task, path, value):
    cur = task
    for key in path[:-1]:
        cur = cur.setdefault(key, {})
    cur[path[-1]] = value


def resolve_workflow_path(explicit_workflow: str, task: dict):
    if explicit_workflow:
        path = Path(explicit_workflow).expanduser()
        if not path.exists():
            raise SystemExit(f'workflow file not found: {path}')
        return path.resolve()
    meta_path = ((task.get('meta') or {}).get('workflow_path'))
    if meta_path:
        path = Path(meta_path).expanduser()
        if path.exists():
            return path.resolve()
    workflow_type = task.get('workflow_type')
    if workflow_type:
        candidate = Path(__file__).resolve().parents[1] / 'examples' / f'{workflow_type}.json'
        if candidate.exists():
            return candidate
    return None


def load_workflow_context(workflow_path: Path | None):
    if not workflow_path:
        return None
    workflow = load_json(workflow_path)
    stages = {}
    for stage in workflow.get('stages', []):
        stage_id = stage.get('id')
        if stage_id:
            stages[stage_id] = stage
    transitions = {}
    for transition in workflow.get('transitions', []):
        frm = transition.get('from')
        on = transition.get('on')
        to = transition.get('to')
        if frm and on and to:
            transitions[(frm, on)] = to
    return {
        'path': str(workflow_path),
        'workflow': workflow,
        'stages': stages,
        'transitions': transitions,
    }


def ensure_workflow_status(task, workflow_ctx):
    if not workflow_ctx:
        return
    status = task.setdefault('status', {})
    for stage_id in workflow_ctx['stages']:
        status.setdefault(stage_id, 'pending')
    current_stage = status.get('current_stage')
    if not current_stage or (current_stage not in workflow_ctx['stages'] and current_stage not in TERMINAL):
        status['current_stage'] = workflow_ctx['workflow'].get('entry_stage') or current_stage or 'draft'
    task.setdefault('meta', {})['workflow_path'] = workflow_ctx['path']


def load_existing_meta(task_path: Path):
    if not task_path.exists():
        return {}
    try:
        return ((load_json(task_path).get('meta')) or {}).copy()
    except Exception:
        return {}


def normalize_review_comments(comments):
    if comments is None:
        return []
    if isinstance(comments, list):
        return comments
    return [comments]


def apply_artifact_updates(task, event, data):
    if event in {'draft_done', 'copy_generated', 'revise_done'}:
        for key in ('title', 'content', 'tags'):
            if key in data:
                payload_set(task, ('artifacts', 'draft', key), data[key])
    if event in {'review_feedback', 'review_passed', 'finalize_done'}:
        if 'comments' in data:
            payload_set(task, ('artifacts', 'review', 'comments'), normalize_review_comments(data.get('comments')))
        if 'status' in data:
            payload_set(task, ('artifacts', 'review', 'status'), data.get('status'))
    if event == 'publish_submit_succeeded':
        for key in ('job_id', 'publish_status', 'note_id', 'note_url'):
            if key in data:
                payload_set(task, ('artifacts', 'publish', key), data[key])
    if event in {'publish_verify_passed', 'publish_succeeded'}:
        for key in (
            'publish_status',
            'note_id',
            'note_url',
            'feed_id',
            'xsec_token',
            'verify_status',
            'verify_reason',
            'cleanup_status',
            'cleanup_paths',
        ):
            if key in data:
                payload_set(task, ('artifacts', 'publish', key), data[key])


def apply_transition(task, event, workflow_ctx):
    if not workflow_ctx:
        return False
    status = task.setdefault('status', {})
    current_stage = status.get('current_stage')
    if not current_stage or current_stage in TERMINAL:
        return False
    next_stage = workflow_ctx['transitions'].get((current_stage, event))
    if next_stage is None:
        alias = EVENT_ALIASES.get(event)
        if alias:
            next_stage = workflow_ctx['transitions'].get((current_stage, alias))
    if next_stage is None:
        return False

    status[current_stage] = 'done'
    runtime = task.setdefault('runtime', {})
    runtime['last_completed_stage'] = current_stage

    if next_stage in TERMINAL:
        status['current_stage'] = next_stage
        status['workflow'] = next_stage
        runtime['dispatch_status'] = 'done' if next_stage == 'completed' else 'blocked'
        if current_stage.startswith('publish_') and 'publish' in status and next_stage == 'completed':
            status['publish'] = 'done'
    else:
        status['current_stage'] = next_stage
        status['workflow'] = 'running'
        runtime['dispatch_status'] = 'queued'
    return True


def apply_event(task, ev, workflow_ctx):
    event = ev.get('event_type')
    data = ev.get('payload', {}) or {}
    ts = ev.get('timestamp')
    task['updated_at'] = ts or task.get('updated_at')

    if event == 'task_created':
        task['topic'] = data.get('topic', task.get('topic'))
        task['group_id'] = data.get('group_id', task.get('group_id'))
        task['channel'] = data.get('channel', task.get('channel'))
        task['user_id'] = data.get('user_id', task.get('user_id'))
        task['goal'] = data.get('goal', task.get('goal'))
        task['workflow_type'] = data.get('workflow_type', task.get('workflow_type'))
        task['created_at'] = ts or task.get('created_at')
        task.setdefault('status', {})['workflow'] = 'created'
        if data.get('workflow_path'):
            task.setdefault('meta', {})['workflow_path'] = data.get('workflow_path')
        payload_set(task, ('artifacts', 'brief', 'topic'), data.get('topic', task.get('topic')))
        payload_set(task, ('artifacts', 'brief', 'goal'), data.get('goal', task.get('goal')))
        return

    apply_artifact_updates(task, event, data)

    if apply_transition(task, event, workflow_ctx):
        return

    if event.endswith('_failed') or event in BLOCKED_EVENTS:
        status = task.setdefault('status', {})
        blocked_stage = ev.get('stage') or status.get('current_stage')
        if blocked_stage:
            status[blocked_stage] = 'blocked'
        status['workflow'] = 'blocked'
        task.setdefault('runtime', {})['dispatch_status'] = 'blocked'
        task['last_error'] = data.get('reason', task.get('last_error'))
        task['blocked_reason'] = data.get('reason', task.get('blocked_reason'))
    elif event == 'dispatch_queued':
        task.setdefault('runtime', {})['dispatch_status'] = data.get('dispatch_status', 'queued')
    elif event == 'dispatch_started':
        runtime = task.setdefault('runtime', {})
        runtime['dispatch_status'] = data.get('dispatch_status', 'waiting_reply')
        runtime['last_dispatched_at'] = data.get('last_dispatched_at', ts)
    elif event == 'dispatch_timed_out':
        task.setdefault('runtime', {})['dispatch_status'] = data.get('dispatch_status', 'retry_wait')
    elif event == 'task_resumed':
        task.setdefault('runtime', {})['dispatch_status'] = data.get('dispatch_status', 'queued')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--state-root', default='~/.openclaw/workspace/bridgefire/state')
    ap.add_argument('--template', default='')
    ap.add_argument('--workflow', default='')
    ap.add_argument('task_id')
    args = ap.parse_args()

    state_root = Path(args.state_root).expanduser()
    tasks = state_root / 'tasks'
    events = state_root / 'events'
    indexes = state_root / 'indexes'
    template_path = Path(args.template).expanduser() if args.template else Path(__file__).resolve().parents[1] / 'templates' / 'task.template.v1.json'

    evs = load_events_for_task(events, args.task_id)
    if not evs:
        print(f'No events found for task: {args.task_id}')
        raise SystemExit(2)

    task_path = tasks / f'{args.task_id}.json'
    task = load_json(template_path)
    task['task_id'] = args.task_id
    existing_meta = load_existing_meta(task_path)
    if existing_meta:
        task.setdefault('meta', {}).update(existing_meta)

    workflow_ctx = load_workflow_context(resolve_workflow_path(args.workflow, task))
    ensure_workflow_status(task, workflow_ctx)

    for ev in evs:
        apply_event(task, ev, workflow_ctx)
        workflow_ctx = workflow_ctx or load_workflow_context(resolve_workflow_path(args.workflow, task))
        ensure_workflow_status(task, workflow_ctx)

    if not task.get('created_at'):
        task['created_at'] = datetime.now().astimezone().isoformat(timespec='seconds')
    if not task.get('updated_at'):
        task['updated_at'] = task['created_at']

    out = tasks / f'{args.task_id}.json'
    save_json(out, task)
    ensure_active(indexes, args.task_id, task.get('status', {}).get('workflow'))

    print(json.dumps({
        'task_id': args.task_id,
        'status': task.get('status', {}),
        'runtime': task.get('runtime', {}),
        'path': str(out)
    }, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
