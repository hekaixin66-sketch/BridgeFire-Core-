#!/usr/bin/env python3
import argparse
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
INGEST = SCRIPT_DIR / 'ingest_state_block.py'
REDUCE = SCRIPT_DIR / 'reduce_task.py'
CAPTURE_MEMORY = SCRIPT_DIR / 'capture_memory_candidates.py'
PYTHON = sys.executable or 'python'


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def load_json(path: Path):
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def save_json(path: Path, data):
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write('\n')


def run_json(cmd):
    p = subprocess.run(cmd, text=True, capture_output=True)
    if p.returncode != 0:
        raise RuntimeError(p.stderr or p.stdout)
    return json.loads(p.stdout)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--state-root', default='~/.openclaw/workspace/bridgefire/state')
    ap.add_argument('--force', action='store_true')
    ap.add_argument('intent_id')
    args = ap.parse_args()

    state_root = Path(args.state_root).expanduser()
    intents_dir = state_root / 'tool_intents'
    intent_path = intents_dir / f'{args.intent_id}.json'
    result_path = intents_dir / f'{args.intent_id}.result.json'

    if not intent_path.exists():
        raise SystemExit(f'intent not found: {intent_path}')
    if not result_path.exists():
        raise SystemExit(f'intent result not found: {result_path}')

    intent = load_json(intent_path)
    if intent.get('result_applied_at') and not args.force:
        print(json.dumps({'ok': True, 'skipped': True, 'reason': 'already_applied', 'intent_id': args.intent_id}, ensure_ascii=False, indent=2))
        return

    result = load_json(result_path)
    params = intent.get('params', {}) or {}
    task_id = params.get('task_id')
    agent_id = result.get('agent_id') or params.get('agentId') or 'bridgefire'
    text = result.get('text') or result.get('state_text') or ''

    ingested = None
    reduced = None
    memory = None
    if text and '[STATE]' in text:
        ingested = run_json([PYTHON, str(INGEST), '--state-root', str(state_root), agent_id, text])
        if task_id:
            reduced = run_json([PYTHON, str(REDUCE), '--state-root', str(state_root), task_id])
            memory = run_json([PYTHON, str(CAPTURE_MEMORY), '--state-root', str(state_root), task_id])

    intent['status'] = result.get('status', 'completed')
    intent['result_status'] = result.get('status', 'completed')
    intent['result_file'] = str(result_path)
    intent['result_applied_at'] = now_iso()
    save_json(intent_path, intent)

    print(json.dumps({
        'ok': True,
        'intent_id': args.intent_id,
        'intent_path': str(intent_path),
        'result_path': str(result_path),
        'ingested': ingested,
        'reduced': reduced,
        'memory': memory,
        'updated_intent_status': intent['status']
    }, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
