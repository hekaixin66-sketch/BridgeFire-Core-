# BridgeFire Core Review Fixes Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fix the five validated review findings in the current BridgeFire Core preview source and add regression coverage so the same failures do not return.

**Architecture:** Add a small regression test suite around the shipped standalone scripts, then make the runtime more data-driven where it is currently hardcoded. Keep the patch tightly scoped to the extracted BridgeFire source tree so the current preview package becomes internally consistent without a larger repository restructure.

**Tech Stack:** Python 3, `unittest`, standalone CLI scripts, JSON manifests/config/workflow files

---

## File Structure

- Modify: `review_extract_plugin/bridgefire-core/manifest.json`
- Modify: `review_extract_plugin/bridgefire-core/scripts/apply_intent_result.py`
- Modify: `review_extract_plugin/bridgefire-core/scripts/capture_memory_candidates.py`
- Modify: `review_extract_plugin/bridgefire-core/scripts/create_task.py`
- Modify: `review_extract_plugin/bridgefire-core/scripts/dispatch_adapter.py`
- Modify: `review_extract_plugin/bridgefire-core/scripts/doctor_bridgefire.py`
- Modify: `review_extract_plugin/bridgefire-core/scripts/ingest_state_block.py`
- Modify: `review_extract_plugin/bridgefire-core/scripts/memory_write.py`
- Modify: `review_extract_plugin/bridgefire-core/scripts/reduce_task.py`
- Create: `review_extract_plugin/bridgefire-core/tests/test_review_fixes.py`

### Task 1: Write Regression Tests For The Five Findings

**Files:**
- Create: `review_extract_plugin/bridgefire-core/tests/test_review_fixes.py`
- Test: `review_extract_plugin/bridgefire-core/tests/test_review_fixes.py`

- [ ] **Step 1: Write the failing tests**

```python
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
EXAMPLES = ROOT / "examples"
TEMPLATES = ROOT / "templates"
MANIFEST = ROOT / "manifest.json"


def run_json(args, *, env=None, cwd=None, check=True):
    proc = subprocess.run(args, text=True, capture_output=True, env=env, cwd=cwd)
    if check and proc.returncode != 0:
        raise AssertionError(f"command failed: {args}\nstdout={proc.stdout}\nstderr={proc.stderr}")
    return proc


class BridgeFireReviewFixesTest(unittest.TestCase):
    def test_manifest_paths_exist(self):
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        rel_paths = [manifest["entry"]]
        for group in ("schemas", "templates", "examples", "scripts"):
            rel_paths.extend(manifest["bundled"][group])
        missing = [rel for rel in rel_paths if not (ROOT / rel).exists()]
        self.assertEqual([], missing)

    def test_reduce_task_advances_review_pipeline(self):
        with tempfile.TemporaryDirectory() as td:
            state_root = Path(td) / "state"
            run_json([
                sys.executable,
                str(SCRIPTS / "create_task.py"),
                "--state-root", str(state_root),
                "--workflow-type", "review-pipeline-workflow",
                "--workflow-file", str(EXAMPLES / "review-pipeline-workflow.json"),
                "Topic",
                "group-a",
            ])
            task_id = "task_" + __import__("datetime").datetime.now().strftime("%Y%m%d") + "_001"
            run_json([
                sys.executable,
                str(SCRIPTS / "append_event.py"),
                "--state-root", str(state_root),
                task_id,
                "draft_done",
                "writer-agent",
                "stage=draft",
                "content=hello",
            ])
            run_json([
                sys.executable,
                str(SCRIPTS / "reduce_task.py"),
                "--state-root", str(state_root),
                "--workflow", str(EXAMPLES / "review-pipeline-workflow.json"),
                task_id,
            ])
            run_json([
                sys.executable,
                str(SCRIPTS / "append_event.py"),
                "--state-root", str(state_root),
                task_id,
                "review_feedback",
                "reviewer-agent",
                "stage=review",
                "comments=needs changes",
            ])
            run_json([
                sys.executable,
                str(SCRIPTS / "reduce_task.py"),
                "--state-root", str(state_root),
                "--workflow", str(EXAMPLES / "review-pipeline-workflow.json"),
                task_id,
            ])
            task = json.loads((state_root / "tasks" / f"{task_id}.json").read_text(encoding="utf-8"))
            self.assertEqual("revise", task["status"]["current_stage"])

    def test_reduce_task_replay_preserves_brief(self):
        with tempfile.TemporaryDirectory() as td:
            state_root = Path(td) / "state"
            run_json([
                sys.executable,
                str(SCRIPTS / "create_task.py"),
                "--state-root", str(state_root),
                "--workflow-file", str(EXAMPLES / "demo-content-workflow.json"),
                "Topic A",
                "group-a",
            ])
            task_id = "task_" + __import__("datetime").datetime.now().strftime("%Y%m%d") + "_001"
            run_json([
                sys.executable,
                str(SCRIPTS / "reduce_task.py"),
                "--state-root", str(state_root),
                "--workflow", str(EXAMPLES / "demo-content-workflow.json"),
                task_id,
            ])
            task = json.loads((state_root / "tasks" / f"{task_id}.json").read_text(encoding="utf-8"))
            self.assertEqual("Topic A", task["artifacts"]["brief"]["topic"])
            self.assertEqual("Run a generic BridgeFire workflow", task["artifacts"]["brief"]["goal"])

    def test_doctor_works_without_python3_on_path(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "bridgefire"
            (root / "config" / "workflows").mkdir(parents=True)
            for rel in [
                "state/tasks", "state/events", "state/memory/agent", "state/memory/group",
                "state/memory/user", "state/memory/workflow", "state/memory/system",
                "state/indexes", "state/tool_intents", "logs", "tmp"
            ]:
                (root / rel).mkdir(parents=True, exist_ok=True)
            (root / "state" / "indexes" / "active_tasks.json").write_text('{"active": []}\n', encoding="utf-8")
            (root / "state" / "indexes" / "tasks_by_chat.json").write_text('{}\n', encoding="utf-8")
            (root / "state" / "indexes" / "tasks_by_workflow_type.json").write_text('{}\n', encoding="utf-8")
            shutil.copy2(TEMPLATES / "agents.default.json", root / "config" / "agents.default.json")
            shutil.copy2(EXAMPLES / "demo-content-workflow.json", root / "config" / "workflows" / "demo-content-workflow.json")
            cfg = json.loads((TEMPLATES / "bridgefire.config.default.json").read_text(encoding="utf-8"))
            cfg["bridgefire"]["workspace_root"] = str(root)
            cfg["paths"]["state_root"] = str(root / "state")
            cfg["paths"]["workflows_root"] = str(root / "config" / "workflows")
            cfg["paths"]["logs_root"] = str(root / "logs")
            cfg["paths"]["tmp_root"] = str(root / "tmp")
            cfg["agents"]["roles_file"] = str(root / "config" / "agents.default.json")
            cfg["workflows"]["registry"]["demo-content-workflow"]["path"] = str(root / "config" / "workflows" / "demo-content-workflow.json")
            (root / "config" / "bridgefire.config.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            env = os.environ.copy()
            env["PATH"] = tempfile.mkdtemp()
            proc = run_json([
                sys.executable,
                str(SCRIPTS / "doctor_bridgefire.py"),
                "--root", str(root),
                "--plugin-root", str(ROOT),
                "--json",
            ], env=env, check=False)
            self.assertEqual(0, proc.returncode, proc.stderr)
            report = json.loads(proc.stdout)
            self.assertEqual("healthy", report["status"])

    def test_memory_write_rejects_path_escape(self):
        with tempfile.TemporaryDirectory() as td:
            state_root = Path(td) / "state"
            proc = run_json([
                sys.executable,
                str(SCRIPTS / "memory_write.py"),
                "--state-root", str(state_root),
                "workflow",
                "..\\..\\escape\\wf",
                "lesson",
                "content=test",
            ], check=False)
            self.assertNotEqual(0, proc.returncode)
            self.assertFalse((state_root / "escape" / "wf.json").exists())


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run test to verify it fails for the reviewed reasons**

Run: `python -m unittest discover -s review_extract_plugin/bridgefire-core/tests -p "test_review_fixes.py" -v`

Expected: multiple failures tied to the five findings, not syntax/import errors.

### Task 2: Fix Manifest Paths And Interpreter Reuse

**Files:**
- Modify: `review_extract_plugin/bridgefire-core/manifest.json`
- Modify: `review_extract_plugin/bridgefire-core/scripts/apply_intent_result.py`
- Modify: `review_extract_plugin/bridgefire-core/scripts/capture_memory_candidates.py`
- Modify: `review_extract_plugin/bridgefire-core/scripts/dispatch_adapter.py`
- Modify: `review_extract_plugin/bridgefire-core/scripts/doctor_bridgefire.py`
- Modify: `review_extract_plugin/bridgefire-core/scripts/ingest_state_block.py`

- [ ] **Step 1: Update the manifest to match the shipped zip layout**

```json
{
  "entry": "scripts/orchestrator.py",
  "bundled": {
    "schemas": [
      "schemas/workflow.schema.v1.json",
      "schemas/config.schema.v1.json"
    ]
  }
}
```

- [ ] **Step 2: Replace hardcoded `python3` subprocess calls with `sys.executable`**

```python
import sys

PYTHON = sys.executable or "python"

p = subprocess.run([PYTHON, str(plugin_root / "scripts/validate_config.py"), "--config", str(cfg), "--json"], text=True, capture_output=True)
```

- [ ] **Step 3: Run the focused tests**

Run: `python -m unittest discover -s review_extract_plugin/bridgefire-core/tests -p "test_review_fixes.py" -v`

Expected: manifest-path and doctor-interpreter failures disappear, reducer and memory tests still fail.

### Task 3: Make Reducer Progression Data-Driven And Preserve Brief Replay

**Files:**
- Modify: `review_extract_plugin/bridgefire-core/scripts/create_task.py`
- Modify: `review_extract_plugin/bridgefire-core/scripts/reduce_task.py`

- [ ] **Step 1: Extend task creation to persist workflow context**

```python
ap.add_argument("--workflow-file", default="")

workflow_path = resolve_workflow_path(args.workflow_type, args.workflow_file)
if workflow_path:
    task.setdefault("meta", {})["workflow_path"] = str(workflow_path)
```

- [ ] **Step 2: Rework reducer progression to use workflow transitions**

```python
ap.add_argument("--workflow", default="")

workflow = load_workflow(workflow_path)
transition_index = {(t["from"], t["on"]): t["to"] for t in workflow.get("transitions", [])}
next_stage = transition_index.get((current_stage, event))
if next_stage in stage_ids:
    task["status"]["current_stage"] = next_stage
    task["status"]["workflow"] = "running"
elif next_stage in TERMINAL:
    task["status"]["current_stage"] = next_stage
    task["status"]["workflow"] = next_stage
```

- [ ] **Step 3: Restore brief fields during `task_created` replay**

```python
if event == "task_created":
    payload_set(task, ("artifacts", "brief", "topic"), data.get("topic", task["artifacts"]["brief"].get("topic")))
    payload_set(task, ("artifacts", "brief", "goal"), data.get("goal", task["artifacts"]["brief"].get("goal")))
```

- [ ] **Step 4: Run the focused reducer tests**

Run: `python -m unittest discover -s review_extract_plugin/bridgefire-core/tests -p "test_review_fixes.py" -v`

Expected: reducer progression and brief replay tests pass; memory traversal test still fails.

### Task 4: Harden Memory Owner Path Handling

**Files:**
- Modify: `review_extract_plugin/bridgefire-core/scripts/memory_write.py`

- [ ] **Step 1: Validate and normalize owners before building the path**

```python
from pathlib import PurePath


def normalize_owner(scope, owner):
    raw = owner.replace("\\", "/")
    parts = [part for part in raw.split("/") if part]
    if not parts or any(part in {".", ".."} for part in parts):
        raise ValueError(f"Invalid owner: {owner}")
    if raw.startswith("/") or PurePath(raw).is_absolute():
        raise ValueError(f"Invalid owner: {owner}")
    safe_name = "__".join(parts)
    return safe_name
```

- [ ] **Step 2: Use the normalized filename when writing memory**

```python
safe_owner = normalize_owner(args.scope, args.owner)
path = memory_root / args.scope / f"{safe_owner}.json"
```

- [ ] **Step 3: Run the test suite**

Run: `python -m unittest discover -s review_extract_plugin/bridgefire-core/tests -p "test_review_fixes.py" -v`

Expected: all regression tests pass.

### Task 5: Run Final Verification

**Files:**
- Verify only

- [ ] **Step 1: Check Python syntax for all scripts**

Run: `python -m py_compile review_extract_plugin/bridgefire-core/scripts/*.py`

Expected: no output, exit code 0

- [ ] **Step 2: Re-run workflow validators**

Run: `python review_extract_plugin/bridgefire-core/scripts/validate_workflow_spec.py --workflow review_extract_plugin/bridgefire-core/examples/demo-content-workflow.json --agents review_extract_plugin/bridgefire-core/templates/agents.default.json --json`

Expected: `"ok": true`

Run: `python review_extract_plugin/bridgefire-core/scripts/validate_workflow_spec.py --workflow review_extract_plugin/bridgefire-core/examples/review-pipeline-workflow.json --agents review_extract_plugin/bridgefire-core/templates/agents.default.json --json`

Expected: `"ok": true`

- [ ] **Step 3: Reproduce the original review-pipeline reducer scenario**

Run:

```bash
python review_extract_plugin/bridgefire-core/scripts/create_task.py --state-root review_runtime/state --workflow-type review-pipeline-workflow --workflow-file review_extract_plugin/bridgefire-core/examples/review-pipeline-workflow.json "Test topic" "test-group"
python review_extract_plugin/bridgefire-core/scripts/append_event.py --state-root review_runtime/state task_YYYYMMDD_001 draft_done writer-agent stage=draft content=hello
python review_extract_plugin/bridgefire-core/scripts/reduce_task.py --state-root review_runtime/state --workflow review_extract_plugin/bridgefire-core/examples/review-pipeline-workflow.json task_YYYYMMDD_001
python review_extract_plugin/bridgefire-core/scripts/append_event.py --state-root review_runtime/state task_YYYYMMDD_001 review_feedback reviewer-agent stage=review comments="needs changes"
python review_extract_plugin/bridgefire-core/scripts/reduce_task.py --state-root review_runtime/state --workflow review_extract_plugin/bridgefire-core/examples/review-pipeline-workflow.json task_YYYYMMDD_001
```

Expected: resulting task JSON shows `current_stage` as `revise`

- [ ] **Step 4: Report outcomes and residual risks**

Report:

```text
- fixed findings with file references
- verification commands run and results
- remaining limitation: broader packaging/source-layout cleanup is still out of scope for this patch
```
