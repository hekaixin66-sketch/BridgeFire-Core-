#!/usr/bin/env python3
import argparse
import json
from pathlib import Path

STAGE_FALLBACK_ROLE = {
    'draft': 'writer',
    'review': 'reviewer',
    'publish_submit': 'publisher',
    'publish_verify': 'publisher',
    'retrospective': 'analyst',
}


def load_json(path):
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def find_stage(workflow, stage_id):
    for s in workflow.get('stages', []):
        if s.get('id') == stage_id:
            return s
    return None


def resolve_role(agents_cfg, role):
    roles = (agents_cfg.get('roles') or {})
    return roles.get(role)


def build_session_key(meta, channel, group_id):
    if not meta:
        return None
    pattern = meta.get('session_key_pattern')
    if not pattern:
        return None
    return pattern.replace('{channel}', channel or '').replace('{group_id}', group_id or '')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--task', required=True)
    ap.add_argument('--workflow', required=True)
    ap.add_argument('--agents', required=True)
    args = ap.parse_args()

    task = load_json(Path(args.task).expanduser())
    workflow = load_json(Path(args.workflow).expanduser())
    agents_cfg = load_json(Path(args.agents).expanduser())

    current_stage = ((task.get('status') or {}).get('current_stage')) or workflow.get('entry_stage')
    stage = find_stage(workflow, current_stage)
    if not stage:
        print(json.dumps({'ok': False, 'error': f'stage not found in workflow: {current_stage}'}, ensure_ascii=False, indent=2))
        raise SystemExit(1)

    role = stage.get('agent_role') or STAGE_FALLBACK_ROLE.get(current_stage)
    role_meta = resolve_role(agents_cfg, role)
    session_key = build_session_key(role_meta, task.get('channel'), task.get('group_id'))

    artifacts = task.get('artifacts', {})
    payload = {
        'task_id': task.get('task_id'),
        'workflow_type': task.get('workflow_type'),
        'current_stage': current_stage,
        'agent_role': role,
        'agent_id': (role_meta or {}).get('agent_id'),
        'account_id': (role_meta or {}).get('account_id'),
        'target_session_key': session_key,
        'lane': stage.get('lane') or ((task.get('scheduler') or {}).get('lane')),
        'timeout_seconds': stage.get('timeout_seconds') or ((task.get('scheduler') or {}).get('timeout_seconds')),
        'required_fields': stage.get('required_fields', []),
        'instruction_template': stage.get('instruction_template'),
        'input_artifacts': {k: artifacts.get(k) for k in (stage.get('input_artifacts') or [])},
        'message': {
            'task_id': task.get('task_id'),
            'stage': current_stage,
            'goal': task.get('goal'),
            'topic': task.get('topic'),
            'instruction': stage.get('instruction_template'),
            'required_fields': stage.get('required_fields', []),
            'input_artifacts': {k: artifacts.get(k) for k in (stage.get('input_artifacts') or [])}
        }
    }

    print(json.dumps({'ok': True, 'dispatch_payload': payload}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
