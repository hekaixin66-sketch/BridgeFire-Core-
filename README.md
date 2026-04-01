# BridgeFire Core

BridgeFire Core is a generic long-running workflow orchestration runtime for OpenClaw-style environments.

It provides:

- configurable multi-stage workflows
- `task / event / reduce` state progression
- minimal dispatch and result writeback bridging
- workflow-scoped memory capture
- install and validation tooling through `init`, `validate`, `doctor`, and release assembly scripts

## Status

This repository reflects the current BridgeFire Core preview source layout for development and open-source review.

The project is currently oriented toward OpenClaw workspace conventions:

- default workspace root: `~/.openclaw/workspace/bridgefire`
- file-based state and config layout
- session dispatch bridging through tool intents

## Repository Layout

- `plugin/`: runtime package source, templates, schemas, examples, and operational scripts
- `skill/bridgefire-core/`: BridgeFire skill package and reference docs
- `tests/`: regression tests for the runtime package
- `docs/`: internal design and implementation notes

## Local Validation

Run the regression suite:

```bash
python -m unittest discover -s tests -p "test_review_fixes.py" -v
```

Validate the bundled example workflows:

```bash
python plugin/scripts/validate_workflow_spec.py --workflow plugin/examples/demo-content-workflow.json --agents plugin/templates/agents.default.json --json
python plugin/scripts/validate_workflow_spec.py --workflow plugin/examples/review-pipeline-workflow.json --agents plugin/templates/agents.default.json --json
```

## OpenClaw-Oriented Installation Flow

Initialize a BridgeFire workspace:

```bash
bash plugin/scripts/init_bridgefire.sh --root ~/.openclaw/workspace/bridgefire
```

Run doctor:

```bash
python plugin/scripts/doctor_bridgefire.py --root ~/.openclaw/workspace/bridgefire --plugin-root ./plugin
```

Validate config:

```bash
python plugin/scripts/validate_config.py --config ~/.openclaw/workspace/bridgefire/config/bridgefire.config.json
```

Validate the demo workflow:

```bash
python plugin/scripts/validate_workflow_spec.py --workflow ~/.openclaw/workspace/bridgefire/config/workflows/demo-content-workflow.json --agents ~/.openclaw/workspace/bridgefire/config/agents.default.json
```

## Build Release Packages

Assemble releasable package directories from the source tree:

```bash
python plugin/scripts/assemble_release.py --root . --clean
```

This writes:

- `release/plugin-package/bridgefire-core`
- `release/skill-package/bridgefire-core`

## Notes

- The runtime and skill content are intended to stay workflow-agnostic.
- The current preview is designed for OpenClaw integration, not as a fully productized cross-platform plugin installer yet.
- This repository is released under the MIT License. See `LICENSE`.
