#!/usr/bin/env bash
set -euo pipefail

ROOT_DEFAULT="$HOME/.openclaw/workspace/bridgefire"
FORCE=0
NO_DEMO=0
DRY_RUN=0
ROOT="$ROOT_DEFAULT"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PLUGIN_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
TEMPLATES_DIR="$PLUGIN_DIR/templates"
EXAMPLES_DIR="$PLUGIN_DIR/examples"

log() { printf '%s\n' "$*"; }
run() {
  if [[ "$DRY_RUN" == "1" ]]; then
    log "[DRY-RUN] $*"
  else
    eval "$@"
  fi
}
copy_if_needed() {
  local src="$1"
  local dst="$2"
  if [[ -e "$dst" && "$FORCE" != "1" ]]; then
    log "[SKIP] exists: $dst"
    return 0
  fi
  run "mkdir -p \"$(dirname "$dst")\""
  run "cp \"$src\" \"$dst\""
  log "[OK] copied: $dst"
}
write_json_if_missing() {
  local dst="$1"
  local content="$2"
  if [[ -e "$dst" && "$FORCE" != "1" ]]; then
    log "[SKIP] exists: $dst"
    return 0
  fi
  run "mkdir -p \"$(dirname "$dst")\""
  if [[ "$DRY_RUN" == "1" ]]; then
    log "[DRY-RUN] write file: $dst"
  else
    printf '%s\n' "$content" > "$dst"
  fi
  log "[OK] wrote: $dst"
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --root)
      ROOT="$2"; shift 2 ;;
    --force)
      FORCE=1; shift ;;
    --no-demo)
      NO_DEMO=1; shift ;;
    --dry-run)
      DRY_RUN=1; shift ;;
    *)
      echo "Unknown arg: $1" >&2; exit 1 ;;
  esac
done

log "BridgeFire init root: $ROOT"

DIRS=(
  "$ROOT/config"
  "$ROOT/config/workflows"
  "$ROOT/state/tasks"
  "$ROOT/state/events"
  "$ROOT/state/memory/agent"
  "$ROOT/state/memory/group"
  "$ROOT/state/memory/user"
  "$ROOT/state/memory/workflow"
  "$ROOT/state/memory/system"
  "$ROOT/state/indexes"
  "$ROOT/state/tool_intents"
  "$ROOT/logs"
  "$ROOT/tmp"
)

for d in "${DIRS[@]}"; do
  run "mkdir -p \"$d\""
  log "[OK] dir: $d"
done

copy_if_needed "$TEMPLATES_DIR/bridgefire.config.default.json" "$ROOT/config/bridgefire.config.json"
copy_if_needed "$TEMPLATES_DIR/agents.default.json" "$ROOT/config/agents.default.json"

if [[ "$NO_DEMO" != "1" ]]; then
  copy_if_needed "$EXAMPLES_DIR/demo-content-workflow.json" "$ROOT/config/workflows/demo-content-workflow.json"
fi

if [[ "$DRY_RUN" != "1" ]]; then
  export BRIDGEFIRE_ROOT="$ROOT"
  python3 - <<'PY'
import json, os
from pathlib import Path
root = Path(os.environ['BRIDGEFIRE_ROOT']).expanduser()
cfg = root / 'config' / 'bridgefire.config.json'
if cfg.exists():
    data = json.load(open(cfg, 'r', encoding='utf-8'))
    data['bridgefire']['workspace_root'] = str(root)
    data['paths']['state_root'] = str(root / 'state')
    data['paths']['workflows_root'] = str(root / 'config' / 'workflows')
    data['paths']['logs_root'] = str(root / 'logs')
    data['paths']['tmp_root'] = str(root / 'tmp')
    data['agents']['roles_file'] = str(root / 'config' / 'agents.default.json')
    for name, meta in (data.get('workflows', {}).get('registry', {}) or {}).items():
        if name == 'demo-content-workflow':
            meta['path'] = str(root / 'config' / 'workflows' / 'demo-content-workflow.json')
    with open(cfg, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write('\n')
PY
  log "[OK] patched config paths for root: $ROOT"
fi

write_json_if_missing "$ROOT/state/indexes/active_tasks.json" '{"active": []}'
write_json_if_missing "$ROOT/state/indexes/tasks_by_chat.json" '{}'
write_json_if_missing "$ROOT/state/indexes/tasks_by_workflow_type.json" '{}'

log ""
log "BridgeFire initialization complete."
log "Next steps:"
log "1. Edit: $ROOT/config/agents.default.json"
log "2. Review: $ROOT/config/bridgefire.config.json"
log "3. Run doctor after creating doctor_bridgefire.py"
log "4. Validate workflow files in: $ROOT/config/workflows/"
