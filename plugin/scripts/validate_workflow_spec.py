#!/usr/bin/env python3
import argparse
import json
from pathlib import Path

TERMINAL_STAGES = {'completed', 'blocked', 'failed', 'cancelled'}
BUILTIN_GUARDS = {'required_fields_gate', 'dedupe_content', 'dedupe_image', 'cleanup_required', 'capacity_gate', 'verify_gate'}


def load_json(path: Path):
    with open(path, 'r', encoding='utf-8') as f:
        return json.load(f)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--workflow', required=True)
    ap.add_argument('--agents', required=False)
    ap.add_argument('--json', action='store_true')
    args = ap.parse_args()

    errors = []
    warnings = []
    checks = {}

    wf_path = Path(args.workflow).expanduser()
    if not wf_path.exists():
        result = {'ok': False, 'workflow': str(wf_path), 'errors': [{'code': 'WORKFLOW_FILE_MISSING', 'message': f'missing workflow: {wf_path}'}], 'warnings': [], 'checks': {'file': 'error'}}
        print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else f'[ERROR] missing workflow: {wf_path}')
        raise SystemExit(1)

    try:
        wf = load_json(wf_path)
        checks['file'] = 'ok'
    except Exception as e:
        result = {'ok': False, 'workflow': str(wf_path), 'errors': [{'code': 'WORKFLOW_JSON_INVALID', 'message': str(e)}], 'warnings': [], 'checks': {'file': 'error'}}
        print(json.dumps(result, ensure_ascii=False, indent=2) if args.json else f'[ERROR] invalid workflow json: {e}')
        raise SystemExit(1)

    stages = wf.get('stages') or []
    transitions = wf.get('transitions') or []
    entry_stage = wf.get('entry_stage')
    guards = set((wf.get('guards') or {}).keys()) | BUILTIN_GUARDS
    artifacts = set((wf.get('artifacts_schema') or {}).keys())

    stage_ids = [s.get('id') for s in stages]
    stage_set = set(x for x in stage_ids if x)

    if not stages:
        errors.append({'code': 'STAGE_LIST_EMPTY', 'message': 'stages is empty'})
        checks['stages'] = 'error'
    else:
        checks['stages'] = 'ok'

    if len(stage_ids) != len(stage_set):
        errors.append({'code': 'STAGE_ID_DUPLICATED', 'message': 'duplicate stage ids detected'})
        checks['stage_uniqueness'] = 'error'
    else:
        checks['stage_uniqueness'] = 'ok'

    if entry_stage not in stage_set:
        errors.append({'code': 'ENTRY_STAGE_INVALID', 'message': f'entry_stage not found: {entry_stage}'})
        checks['entry_stage'] = 'error'
    else:
        checks['entry_stage'] = 'ok'

    role_set = set()
    if args.agents:
        agents_path = Path(args.agents).expanduser()
        if agents_path.exists():
            try:
                role_set = set(((load_json(agents_path).get('roles') or {}).keys()))
            except Exception:
                warnings.append({'code': 'AGENTS_FILE_INVALID', 'message': f'could not parse agents file: {agents_path}'})
        else:
            warnings.append({'code': 'AGENTS_FILE_MISSING', 'message': f'missing agents file: {agents_path}'})

    seen_transitions = set()
    reachable = set([entry_stage]) if entry_stage else set()
    adjacency = {}

    for t in transitions:
        frm = t.get('from')
        on = t.get('on')
        to = t.get('to')
        if frm not in stage_set:
            errors.append({'code': 'TRANSITION_FROM_INVALID', 'message': f'invalid from: {frm}', 'transition': t})
        if to not in stage_set and to not in TERMINAL_STAGES:
            errors.append({'code': 'TRANSITION_TO_INVALID', 'message': f'invalid to: {to}', 'transition': t})
        key = (frm, on)
        if key in seen_transitions:
            errors.append({'code': 'TRANSITION_DUPLICATED', 'message': f'duplicate transition: {frm} + {on}', 'transition': t})
        seen_transitions.add(key)
        adjacency.setdefault(frm, []).append(to)

    checks['transitions'] = 'error' if any(e['code'].startswith('TRANSITION_') for e in errors) else 'ok'

    for s in stages:
        sid = s.get('id')
        req = s.get('required_fields') or []
        if 'task_id' not in req or not any(str(x).startswith('task_stage=') for x in req):
            errors.append({'code': 'REQUIRED_FIELDS_INVALID', 'message': f'stage missing task_id or task_stage requirement: {sid}'})
        if role_set and s.get('agent_role') not in role_set:
            errors.append({'code': 'AGENT_ROLE_UNRESOLVED', 'message': f'unresolved agent_role: {s.get("agent_role")}', 'stage': sid})
        for g in (s.get('guards') or []):
            if g not in guards:
                errors.append({'code': 'GUARD_UNRESOLVED', 'message': f'unresolved guard: {g}', 'stage': sid})
        for a in (s.get('input_artifacts') or []) + (s.get('output_artifacts') or []):
            if artifacts and a not in artifacts:
                errors.append({'code': 'ARTIFACT_UNRESOLVED', 'message': f'unresolved artifact: {a}', 'stage': sid})
        if sid not in adjacency and sid not in TERMINAL_STAGES:
            warnings.append({'code': 'STAGE_NO_OUTBOUND_TRANSITION', 'message': f'no outbound transition: {sid}'})

    checks['stage_semantics'] = 'error' if any(e['code'] in {'REQUIRED_FIELDS_INVALID', 'AGENT_ROLE_UNRESOLVED', 'GUARD_UNRESOLVED', 'ARTIFACT_UNRESOLVED'} for e in errors) else 'ok'

    q = list(reachable)
    while q:
        cur = q.pop(0)
        for nxt in adjacency.get(cur, []):
            if nxt in stage_set and nxt not in reachable:
                reachable.add(nxt)
                q.append(nxt)
    for sid in stage_set:
        if sid not in reachable:
            warnings.append({'code': 'UNREACHABLE_STAGE', 'message': f'unreachable stage: {sid}'})

    has_terminal_path = any(any(n in TERMINAL_STAGES for n in v) for v in adjacency.values())
    if not has_terminal_path:
        warnings.append({'code': 'NO_TERMINAL_PATH', 'message': 'workflow has no terminal path'})

    ok = len(errors) == 0
    result = {
        'ok': ok,
        'workflow': str(wf_path),
        'workflow_type': wf.get('workflow_type'),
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
