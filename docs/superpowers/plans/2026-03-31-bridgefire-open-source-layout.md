# BridgeFire Open-Source Layout Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Reshape the current review workspace into a clean open-source repository layout that matches the BridgeFire packaging flow.

**Architecture:** Promote the extracted runtime into `plugin/`, the skill into `skill/bridgefire-core/`, move regression coverage to root `tests/`, and add GitHub-facing repository docs plus ignore rules. Keep package-generation behavior aligned with the new layout so the source tree and release tree stay consistent.

**Tech Stack:** Python 3, Markdown, JSON, PowerShell file operations

---

## File Structure

- Create: `plugin/`
- Create: `skill/bridgefire-core/`
- Create: `tests/test_review_fixes.py`
- Create: `README.md`
- Create: `.gitignore`
- Modify: `tests/test_review_fixes.py`
- Verify: `plugin/scripts/assemble_release.py`

### Task 1: Promote The Canonical Source Tree

**Files:**
- Create: `plugin/*`
- Create: `skill/bridgefire-core/*`
- Create: `tests/test_review_fixes.py`

- [ ] Copy the contents of `review_extract_plugin/bridgefire-core/` into `plugin/`
- [ ] Copy the contents of `review_extract_skill/bridgefire-core/` into `skill/bridgefire-core/`
- [ ] Move the regression test out of the package tree into `tests/test_review_fixes.py`
- [ ] Update the test file so it resolves `plugin/` as the runtime root instead of relying on `plugin/tests/`

### Task 2: Add Repository Docs And Ignore Rules

**Files:**
- Create: `README.md`
- Create: `.gitignore`

- [ ] Add a root README covering BridgeFire Core purpose, OpenClaw fit, repo layout, install/validation commands, and release packaging
- [ ] Add `.gitignore` entries for `__pycache__/`, `*.pyc`, `release/`, `review_runtime*/`, extracted preview zips if desired, and similar transient artifacts

### Task 3: Verify The New Layout

**Files:**
- Verify only

- [ ] Run `python -m unittest discover -s tests -p "test_review_fixes.py" -v`
- [ ] Run both workflow validators using `plugin/...` paths
- [ ] Run `python plugin/scripts/assemble_release.py --root . --clean`
- [ ] Confirm `release/plugin-package/bridgefire-core` and `release/skill-package/bridgefire-core` exist and contain the expected files
