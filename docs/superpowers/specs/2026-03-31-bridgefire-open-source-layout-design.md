# BridgeFire Open-Source Layout Design

**Date:** 2026-03-31

**Goal**

Restructure the current review workspace into a GitHub-friendly BridgeFire Core source repository with clear `plugin/`, `skill/`, `tests/`, and `docs/` boundaries, while preserving the already-fixed runtime behavior and keeping the existing packaging script usable.

## Design

### 1. Canonical Source Layout

The runtime source will live under `plugin/`, matching the assumptions already embedded in `scripts/assemble_release.py`. The skill package will live under `skill/bridgefire-core/`. Regression tests will move to a top-level `tests/` directory so they are part of the source repository but not bundled into release packages by default.

### 2. Repository-Facing Documentation

Add a root `README.md` that explains what BridgeFire Core is, its OpenClaw-oriented scope, the repository layout, local validation commands, and how release packaging works. Add `.gitignore` rules so temporary review/runtime directories, Python caches, and release output do not get committed accidentally.

### 3. Keep Existing Internal Docs

Preserve the design and plan documents under `docs/superpowers/` for development traceability, but make the root README the primary entry point for GitHub readers.

## Validation Plan

- Run the existing regression tests from their new location
- Run the workflow validators again against the new `plugin/` paths
- Run `scripts/assemble_release.py` from the new canonical layout and confirm it produces `release/plugin-package/bridgefire-core` and `release/skill-package/bridgefire-core`

## Risks

- A license file is still a separate product/legal decision. The repository can be structured and documented now, but license selection should be confirmed explicitly before public release.
