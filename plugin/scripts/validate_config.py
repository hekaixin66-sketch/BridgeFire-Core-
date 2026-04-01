#!/usr/bin/env python3
import argparse
import json
import os
from pathlib import Path

REQUIRED_TOP = ['bridgefire', 'paths', 'agents', 'capacity', 'memory', 'dispatch', 'workflows', 'supervisor', 'guards']
REQUIRED_PATHS = ['state_root', 'workflows_root', 'logs_root', 'tmp_root']


def load_json(path: Path):
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--config', required=True)
    ap.add_argument('--json', action='store_true')
    args = ap.parse_args()

    errors = []
    warnings = []
    checks = {}

    cfg_path = Path(args.config).expanduser()
    if not cfg_path.exists():
        result = {'ok': False, 'config': str(cfg_path), 'errors': [{'code': 'CONFIG_FILE_MISSING', 'message': f'missing config: {cfg_path}'}], 'warnings': [], 'checks': {'file': 'error'}}
        print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else f'[ERROR] missing config: {cfg_path}')
        raise SystemExit(1)

    try:
        cfg = load_json(cfg_path)
        checks['file'] = 'ok'
    except Exception as e:
        result = {'ok': False, 'config': str(cfg_path), 'errors': [{'code': 'CONFIG_JSON_INVALID', 'message': str(e)}], 'warnings': [], 'checks': {'file': 'error'}}
        print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else f'[ERROR] invalid config json: {e}')
        raise SystemExit(1)

    for key in REQUIRED_TOP:
        if key not in cfg:
            errors.append({'code': 'CONFIG_TOPLEVEL_MISSING', 'message': f'missing top-level key: {key}'})
    checks['top_level'] = 'error' if any(e['code'] == 'CONFIG_TOPLEVEL_MISSING' for e in errors) else 'ok'

    paths = cfg.get('paths') or {}
    for key in REQUIRED_PATHS:
        raw = paths.get(key)
        if not raw:
            errors.append({'code': 'CONFIG_PATH_MISSING', 'message': f'missing path: {key}'})
            continue
        p = Path(os.path.expanduser(raw))
        try:
            p.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            errors.append({'code': 'PATH_NOT_WRITABLE', 'message': str(e), 'path': str(p)})
    checks['paths'] = 'error' if any(e['code'] in {'CONFIG_PATH_MISSING', 'PATH_NOT_WRITABLE'} for e in errors) else 'ok'

    agents = cfg.get('agents') or {}
    roles_file = agents.get('roles_file')
    if not roles_file:
        errors.append({'code': 'AGENTS_FILE_MISSING', 'message': 'agents.roles_file missing'})
        checks['agents'] = 'error'
    else:
        roles_path = Path(os.path.expanduser(roles_file))
        if not roles_path.exists():
            errors.append({'code': 'AGENTS_FILE_MISSING', 'message': f'missing agents file: {roles_path}'})
            checks['agents'] = 'error'
        else:
            try:
                roles = ((load_json(roles_path).get('roles')) or {})
                if not roles:
                    errors.append({'code': 'AGENT_ROLE_MISSING', 'message': 'no roles defined'})
                    checks['agents'] = 'error'
                else:
                    for name, meta in roles.items():
                        for req in ('agent_id', 'account_id', 'session_key_pattern'):
                            if not meta.get(req):
                                errors.append({'code': 'AGENT_ROLE_INVALID', 'message': f'role {name} missing {req}'})
                    checks['agents'] = 'error' if any(e['code'] in {'AGENT_ROLE_MISSING', 'AGENT_ROLE_INVALID'} for e in errors) else 'ok'
            except Exception as e:
                errors.append({'code': 'AGENTS_FILE_INVALID', 'message': str(e)})
                checks['agents'] = 'error'

    workflows = (cfg.get('workflows') or {})
    registry = workflows.get('registry') or {}
    default_wf = workflows.get('default_workflow')
    if not registry:
        errors.append({'code': 'WORKFLOW_REGISTRY_EMPTY', 'message': 'workflow registry is empty'})
    if default_wf and default_wf not in registry:
        errors.append({'code': 'DEFAULT_WORKFLOW_INVALID', 'message': f'default workflow not registered: {default_wf}'})
    for name, meta in registry.items():
        if not meta.get('enabled', True):
            warnings.append({'code': 'WORKFLOW_DISABLED', 'message': f'workflow disabled: {name}'})
            continue
        wf_path = Path(os.path.expanduser(meta.get('path', '')))
        if not wf_path.exists():
            errors.append({'code': 'WORKFLOW_FILE_MISSING', 'message': f'missing workflow file: {wf_path}'})
    checks['workflows'] = 'error' if any(e['code'] in {'WORKFLOW_REGISTRY_EMPTY', 'DEFAULT_WORKFLOW_INVALID', 'WORKFLOW_FILE_MISSING'} for e in errors) else 'ok'

    ok = len(errors) == 0
    result = {
        'ok': ok,
        'config': str(cfg_path),
        'checks': checks,
        'errors': errors,
        'warnings': warnings,
    }
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        for k, v in checks.items():
            print(f'[{v.upper()}] {k}')
        for item in warnings:
            print(f'[WARN] {item["code"]}: {item["message"]}')
        for item in errors:
            print(f'[ERROR] {item["code"]}: {item["message"]}')
        print(f'\nOverall status: {"OK" if ok else "ERROR"}')
    raise SystemExit(0 if ok else 1)


if __name__ == '__main__':
    main()
