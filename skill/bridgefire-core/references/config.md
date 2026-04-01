# BridgeFire Config Guide

## Main config files
BridgeFire Core uses three primary user-facing config surfaces:

1. `config/bridgefire.config.json`
2. `config/agents.default.json`
3. `config/workflows/*.json`

## Key principles
- Keep workflow specs generic.
- Map `agent_role` to real agents in `agents.default.json`.
- Do not hardcode machine-specific paths into workflow specs.
- Keep environment-specific values in config files, not schemas or examples.

## What users usually edit first
### `bridgefire.config.json`
- state/log/tmp roots
- workflow registry
- dispatch mode
- supervisor settings

### `agents.default.json`
- `agent_id`
- `account_id`
- `session_key_pattern`

### workflow files
- stage definitions
- transitions
- required fields
- guards

## Validation
After any config change, run:
- `validate_config.py`
- `validate_workflow_spec.py`
- `doctor_bridgefire.py`
