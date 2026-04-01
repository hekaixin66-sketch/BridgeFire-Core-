import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
ROOT = REPO_ROOT / "plugin"
SCRIPTS = ROOT / "scripts"
EXAMPLES = ROOT / "examples"
TEMPLATES = ROOT / "templates"
MANIFEST = ROOT / "manifest.json"


def run_command(args, *, env=None, cwd=None, check=True):
    proc = subprocess.run(args, text=True, capture_output=True, env=env, cwd=cwd)
    if check and proc.returncode != 0:
        raise AssertionError(
            f"command failed: {args}\nstdout={proc.stdout}\nstderr={proc.stderr}"
        )
    return proc


def today_task_id():
    return f"task_{datetime.now().strftime('%Y%m%d')}_001"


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
            run_command(
                [
                    sys.executable,
                    str(SCRIPTS / "create_task.py"),
                    "--state-root",
                    str(state_root),
                    "--workflow-type",
                    "review-pipeline-workflow",
                    "--workflow-file",
                    str(EXAMPLES / "review-pipeline-workflow.json"),
                    "Topic",
                    "group-a",
                ]
            )
            task_id = today_task_id()
            run_command(
                [
                    sys.executable,
                    str(SCRIPTS / "append_event.py"),
                    "--state-root",
                    str(state_root),
                    task_id,
                    "draft_done",
                    "writer-agent",
                    "stage=draft",
                    "content=hello",
                ]
            )
            run_command(
                [
                    sys.executable,
                    str(SCRIPTS / "reduce_task.py"),
                    "--state-root",
                    str(state_root),
                    "--workflow",
                    str(EXAMPLES / "review-pipeline-workflow.json"),
                    task_id,
                ]
            )
            run_command(
                [
                    sys.executable,
                    str(SCRIPTS / "append_event.py"),
                    "--state-root",
                    str(state_root),
                    task_id,
                    "review_feedback",
                    "reviewer-agent",
                    "stage=review",
                    "comments=needs changes",
                ]
            )
            run_command(
                [
                    sys.executable,
                    str(SCRIPTS / "reduce_task.py"),
                    "--state-root",
                    str(state_root),
                    "--workflow",
                    str(EXAMPLES / "review-pipeline-workflow.json"),
                    task_id,
                ]
            )
            task = json.loads(
                (state_root / "tasks" / f"{task_id}.json").read_text(encoding="utf-8")
            )
            self.assertEqual("revise", task["status"]["current_stage"])

    def test_reduce_task_replay_preserves_brief(self):
        with tempfile.TemporaryDirectory() as td:
            state_root = Path(td) / "state"
            run_command(
                [
                    sys.executable,
                    str(SCRIPTS / "create_task.py"),
                    "--state-root",
                    str(state_root),
                    "--workflow-file",
                    str(EXAMPLES / "demo-content-workflow.json"),
                    "Topic A",
                    "group-a",
                ]
            )
            task_id = today_task_id()
            run_command(
                [
                    sys.executable,
                    str(SCRIPTS / "reduce_task.py"),
                    "--state-root",
                    str(state_root),
                    "--workflow",
                    str(EXAMPLES / "demo-content-workflow.json"),
                    task_id,
                ]
            )
            task = json.loads(
                (state_root / "tasks" / f"{task_id}.json").read_text(encoding="utf-8")
            )
            self.assertEqual("Topic A", task["artifacts"]["brief"]["topic"])
            self.assertEqual(
                "Run a generic BridgeFire workflow",
                task["artifacts"]["brief"]["goal"],
            )

    def test_doctor_works_without_python3_on_path(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "bridgefire"
            (root / "config" / "workflows").mkdir(parents=True)
            for rel in [
                "state/tasks",
                "state/events",
                "state/memory/agent",
                "state/memory/group",
                "state/memory/user",
                "state/memory/workflow",
                "state/memory/system",
                "state/indexes",
                "state/tool_intents",
                "logs",
                "tmp",
            ]:
                (root / rel).mkdir(parents=True, exist_ok=True)
            (root / "state" / "indexes" / "active_tasks.json").write_text(
                '{"active": []}\n', encoding="utf-8"
            )
            (root / "state" / "indexes" / "tasks_by_chat.json").write_text(
                '{}\n', encoding="utf-8"
            )
            (root / "state" / "indexes" / "tasks_by_workflow_type.json").write_text(
                '{}\n', encoding="utf-8"
            )
            shutil.copy2(
                TEMPLATES / "agents.default.json",
                root / "config" / "agents.default.json",
            )
            shutil.copy2(
                EXAMPLES / "demo-content-workflow.json",
                root / "config" / "workflows" / "demo-content-workflow.json",
            )
            cfg = json.loads(
                (TEMPLATES / "bridgefire.config.default.json").read_text(
                    encoding="utf-8"
                )
            )
            cfg["bridgefire"]["workspace_root"] = str(root)
            cfg["paths"]["state_root"] = str(root / "state")
            cfg["paths"]["workflows_root"] = str(root / "config" / "workflows")
            cfg["paths"]["logs_root"] = str(root / "logs")
            cfg["paths"]["tmp_root"] = str(root / "tmp")
            cfg["agents"]["roles_file"] = str(root / "config" / "agents.default.json")
            cfg["workflows"]["registry"]["demo-content-workflow"]["path"] = str(
                root / "config" / "workflows" / "demo-content-workflow.json"
            )
            (root / "config" / "bridgefire.config.json").write_text(
                json.dumps(cfg, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            env = os.environ.copy()
            env["PATH"] = tempfile.mkdtemp()
            proc = run_command(
                [
                    sys.executable,
                    str(SCRIPTS / "doctor_bridgefire.py"),
                    "--root",
                    str(root),
                    "--plugin-root",
                    str(ROOT),
                    "--json",
                ],
                env=env,
                check=False,
            )
            self.assertEqual(0, proc.returncode, proc.stderr)
            report = json.loads(proc.stdout)
            self.assertEqual("healthy", report["status"])

    def test_memory_write_rejects_path_escape(self):
        with tempfile.TemporaryDirectory() as td:
            state_root = Path(td) / "state"
            proc = run_command(
                [
                    sys.executable,
                    str(SCRIPTS / "memory_write.py"),
                    "--state-root",
                    str(state_root),
                    "workflow",
                    "..\\..\\escape\\wf",
                    "lesson",
                    "content=test",
                ],
                check=False,
            )
            self.assertNotEqual(0, proc.returncode)
            self.assertFalse((state_root / "escape" / "wf.json").exists())


if __name__ == "__main__":
    unittest.main()
