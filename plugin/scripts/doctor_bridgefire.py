#!/usr/bin/env python3
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT_DEFAULT = Path.home() / '.openclaw' / 'workspace' / 'bridgefire'
DEFAULT_PLUGIN_ROOT = Path(__file__).resolve().parents[1]
REQUIRED_RUNTIME_REL = [
    'schemas/workflow.schema.v1.json',
    'schemas/config.schema.v1.json',
    'templates/bridgefire.config.default.json',
    'templates/agents.default.json',
    'examples/demo-content-workflow.json',
    'scripts/validate_config.py',
    'scripts/validate_workflow_spec.py',
]
STATE_DIRS = [
    'state/tasks', 'state/events', 'state/memory/agent', 'state/memory/group',
    'state/memory/user', 'state/memory/workflow', 'state/memory/system',
    'state/indexes', 'state/tool_intents'
]
INDEX_FILES = [
    'state/indexes/active_tasks.json',
    'state/indexes/tasks_by_chat.json',
    'state/indexes/tasks_by_workflow_type.json',
]
PYTHON = sys.executable or 'python'


def load_json(path):
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def check_path_writable(path: Path):
    try:
        path.mkdir(parents=True, exist_ok=True)
        test = path / '.bridgefire_write_test'
        test.write_text('ok', encoding='utf-8')
        test.unlink()
        return True, None
    except Exception as e:
        return False, str(e)


def run_json(cmd):
    p = subprocess.run(cmd, text=True, capture_output=True)
    if p.returncode != 0:
        return False, {'stdout': p.stdout, 'stderr': p.stderr, 'returncode': p.returncode}
    try:
        return True, json.loads(p.stdout)
    except Exception:
        return False, {'stdout': p.stdout, 'stderr': p.stderr, 'returncode': 0, 'parse_error': True}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default=str(ROOT_DEFAULT))
    ap.add_argument('--plugin-root', default=str(DEFAULT_PLUGIN_ROOT))
    ap.add_argument('--json', action='store_true')
    args = ap.parse_args()

    root = Path(os.path.expanduser(args.root))
    plugin_root = Path(os.path.expanduser(args.plugin_root))
    errors = []
    warnings = []
    checks = {}

    cfg = root / 'config' / 'bridgefire.config.json'
    config = None
    if not cfg.exists():
        errors.append({'code': 'DOCTOR_CONFIG_MISSING', 'message': f'missing config: {cfg}'})
        checks['config'] = 'error'
    else:
        ok, out = run_json([PYTHON, str(plugin_root / 'scripts/validate_config.py'), '--config', str(cfg), '--json'])
        if ok:
            config = load_json(cfg)
            checks['config'] = 'ok' if out.get('ok') else 'error'
            errors.extend(out.get('errors', []))
            warnings.extend(out.get('warnings', []))
        else:
            checks['config'] = 'error'
            errors.append({'code': 'DOCTOR_VALIDATE_CONFIG_FAILED', 'message': 'validate_config.py failed', 'detail': out})

    runtime_missing = []
    for rel in REQUIRED_RUNTIME_REL:
        p = plugin_root / rel
        if not p.exists():
            runtime_missing.append(str(p))
    if runtime_missing:
        errors.append({'code': 'DOCTOR_RUNTIME_FILE_MISSING', 'message': 'runtime files missing', 'items': runtime_missing})
        checks['runtime_files'] = 'error'
    else:
        checks['runtime_files'] = 'ok'

    state_missing = [str(root / rel) for rel in STATE_DIRS if not (root / rel).exists()]
    if state_missing:
        warnings.append({'code': 'DOCTOR_STATE_PARTIAL_INIT', 'message': 'some state directories are missing', 'items': state_missing})
        checks['state_dirs'] = 'warn'
    else:
        checks['state_dirs'] = 'ok'

    index_missing = [str(root / rel) for rel in INDEX_FILES if not (root / rel).exists()]
    if index_missing:
        warnings.append({'code': 'DOCTOR_INDEX_MISSING', 'message': 'some index files are missing', 'items': index_missing})

    for rel in ['logs', 'tmp', 'state']:
        ok, err = check_path_writable(root / rel)
        if not ok:
            errors.append({'code': 'DOCTOR_PATH_NOT_WRITABLE', 'message': err, 'path': str(root / rel)})
            checks['permissions'] = 'error'
    if 'permissions' not in checks:
        checks['permissions'] = 'ok'

    if config:
        workflows = ((config.get('workflows') or {}).get('registry') or {})
        workflow_errors = []
        workflow_warnings = []
        for name, meta in workflows.items():
            if not meta.get('enabled', True):
                workflow_warnings.append({'code': 'DOCTOR_WORKFLOW_DISABLED', 'message': f'workflow disabled: {name}'})
                continue
            wf_path = Path(os.path.expanduser(meta.get('path', '')))
            if not wf_path.exists():
                workflow_errors.append({'code': 'DOCTOR_WORKFLOW_MISSING', 'message': f'missing workflow file: {wf_path}'})
                continue
            agents_file = Path(os.path.expanduser(((config.get('agents') or {}).get('roles_file', ''))))
            ok, out = run_json([PYTHON, str(plugin_root / 'scripts/validate_workflow_spec.py'), '--workflow', str(wf_path), '--agents', str(agents_file), '--json'])
            if ok:
                if not out.get('ok'):
                    workflow_errors.extend(out.get('errors', []))
                workflow_warnings.extend(out.get('warnings', []))
            else:
                workflow_errors.append({'code': 'DOCTOR_VALIDATE_WORKFLOW_FAILED', 'message': f'workflow validator failed: {name}', 'detail': out})
        errors.extend(workflow_errors)
        warnings.extend(workflow_warnings)
        checks['workflows'] = 'error' if workflow_errors else ('warn' if workflow_warnings else 'ok')

    status = 'healthy'
    if errors:
        status = 'broken'
    elif warnings:
        status = 'degraded'

    report = {
        'status': status,
        'ok': status != 'broken',
        'root': str(root),
        'plugin_root': str(plugin_root),
        'checks': checks,
        'errors': errors,
        'warnings': warnings,
    }

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print('BridgeFire Doctor Report')
        print('========================')
        for k, v in checks.items():
            print(f'[{v.upper()}] {k}')
        for item in warnings:
            print(f'[WARN] {item["code"]}: {item["message"]}')
        for item in errors:
            print(f'[ERROR] {item["code"]}: {item["message"]}')
        print(f'\nOverall status: {status.upper()}')


if __name__ == '__main__':
    main()
