#!/usr/bin/env python3
import argparse
import json
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
ORCHESTRATOR = SCRIPT_DIR / 'orchestrator.py'
ENQUEUE = SCRIPT_DIR / 'enqueue_intent.py'
PYTHON = sys.executable or 'python'


def run_json(cmd):
    p = subprocess.run(cmd, text=True, capture_output=True)
    if p.returncode != 0:
        raise RuntimeError(p.stderr or p.stdout)
    return json.loads(p.stdout)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--state-root', default='~/.openclaw/workspace/bridgefire/state')
    ap.add_argument('--task', required=True)
    ap.add_argument('--workflow', required=True)
    ap.add_argument('--agents', required=True)
    args = ap.parse_args()

    planned = run_json([PYTHON, str(ORCHESTRATOR), '--task', args.task, '--workflow', args.workflow, '--agents', args.agents])
    payload = planned['dispatch_payload']
    msg = payload.get('message', {})
    msg_text = json.dumps(msg, ensure_ascii=False, indent=2)

    queued = run_json([
        PYTHON, str(ENQUEUE),
        '--state-root', args.state_root,
        '--task-id', payload['task_id'],
        '--task-stage', payload['current_stage'],
        '--session-key', payload['target_session_key'] or '',
        '--agent-id', payload['agent_id'] or '',
        '--message', msg_text,
        '--timeout-seconds', str(payload.get('timeout_seconds') or 20)
    ])

    print(json.dumps({'ok': True, 'planned': planned, 'queued': queued}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
