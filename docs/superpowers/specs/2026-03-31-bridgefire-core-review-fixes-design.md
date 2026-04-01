# BridgeFire Core Review Fixes Design

**Date:** 2026-03-31

**Goal**

Repair the current BridgeFire Core preview source so that the shipped package metadata is self-consistent, the runtime can advance non-demo workflows correctly, the doctor command works on machines without `python3` on `PATH`, reducer replay preserves the task brief, and memory writes cannot escape the memory root.

**Scope**

- Source under [review_extract_plugin/bridgefire-core](/E:/daimaku/bridgefire/review_extract_plugin/bridgefire-core)
- Source under [review_extract_skill/bridgefire-core](/E:/daimaku/bridgefire/review_extract_skill/bridgefire-core) only if documentation needs small follow-up alignment
- Add minimal automated regression tests in-repo

**Non-Goals**

- Reorganizing the entire repository into a new canonical `plugin/` + `skill/` source layout
- Rebuilding the release packaging pipeline beyond the manifest/path fixes required for this patch
- Broad product changes to workflow semantics beyond fixing currently broken generic progression behavior

## Design

### 1. Packaging and Interpreter Compatibility

`manifest.json` will be updated to describe the archive that is actually shipped today, rather than a future `dist/` or `plugin/` layout that does not exist in the package. This keeps loaders and downstream tooling from resolving dead paths.

All Python scripts that invoke sibling scripts through subprocesses will switch from hardcoded `python3` to `sys.executable`. That keeps execution consistent with the interpreter that launched the parent script and avoids Windows failures where only `python` is available.

### 2. Generic Reducer Progression

`reduce_task.py` will stop hardcoding only the demo workflow's stage transitions. Instead, it will load the workflow spec for the task's `workflow_type`, derive the current stage and next stage from the workflow transitions, and update task status generically based on the incoming event type.

The reducer will still preserve a small amount of stage-specific artifact writeback logic where needed, but the workflow advancement itself will become data-driven so the shipped `review-pipeline-workflow.json` can execute instead of stalling at `review`.

### 3. Replay Fidelity

When replaying from events, the `task_created` event will restore the initial brief fields and core task metadata fully enough that a reconstructed task remains equivalent to the original created task for orchestration purposes. This specifically includes `artifacts.brief.topic` and `artifacts.brief.goal`.

### 4. Memory Path Safety

`memory_write.py` will normalize and validate memory owners before constructing the output path. Owners that would traverse upward, resolve to absolute paths, or otherwise escape their scoped memory directory will be rejected instead of written.

### 5. Regression Coverage

A lightweight Python regression test module will cover:

- manifest paths resolve inside the shipped package
- reducer advances the review pipeline workflow correctly
- reducer replay preserves brief fields
- helper functions use the current interpreter rather than `python3`
- memory owner validation blocks traversal attempts

## Validation Plan

- Run the new regression tests directly with Python's `unittest`
- Run `python -m py_compile` across all BridgeFire scripts
- Re-run `validate_workflow_spec.py` against both example workflows
- Re-run a local reducer replay scenario proving `review_feedback` advances to `revise`

## Risks and Tradeoffs

- Making reducer progression generic without rewriting the whole runtime means some artifact writeback remains event-name aware for now; that is acceptable for this patch because the primary breakage is progression, not full artifact normalization.
- Manifest changes will align with the current zip-based preview package, not an eventual future release structure. If you later restore a `plugin/` build layout, the manifest should be revisited again at packaging time.
