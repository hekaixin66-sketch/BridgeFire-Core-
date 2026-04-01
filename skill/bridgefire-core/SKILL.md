---
name: bridgefire-core
description: Install, initialize, configure, validate, and operate BridgeFire Core for long-running workflow orchestration, distributed memory, task/event reduction, supervisor-based recovery, tool-intent bridging, and user-defined workflow specs in OpenClaw. Use when users want to set up a reusable orchestration runtime, add configurable multi-stage workflows, validate BridgeFire config/workflow files, run health checks, or troubleshoot BridgeFire task pipelines. Do not use for business-specific workflow content generation itself; use it to install and manage the generic orchestration system.
---

# BridgeFire Core

BridgeFire Core is a generic orchestration runtime for OpenClaw.

It provides:

- long-running multi-stage workflows
- task / event / reduce model
- distributed memory
- tool-intent bridge
- timeout recovery and reply capture
- supervisor-based repair and resume
- user-defined workflow specs
- async submit -> status polling -> verification workflow patterns

This skill is for **installation, initialization, configuration, validation, and troubleshooting**.

It is **not** for writing domain-specific business content itself.

## When to use this skill

Use this skill when the user wants to:

- install BridgeFire Core into OpenClaw
- initialize the BridgeFire directory structure
- configure agents / roles / workflow registry
- author or validate a workflow spec
- validate a BridgeFire config file
- run a doctor/health check
- troubleshoot why a workflow is not advancing
- package BridgeFire for reuse or distribution

Do not use this skill just because a user wants a generic workflow executed; use it when they want to **set up or manage the BridgeFire system**.

## Core model

BridgeFire separates the system into:

1. **Plugin/runtime**
   - task engine
   - workflow engine
   - memory engine
   - guards
   - supervisor
   - dispatch / intent bridge

2. **Skill**
   - install guide
   - config guidance
   - workflow authoring guidance
   - troubleshooting

3. **Workflow specs**
   - user-defined stages
   - transitions
   - guards
   - memory policy
   - dispatch policy

BridgeFire should remain **workflow-agnostic**.
Do not hardcode a user’s business workflow into core packaging.

## Expected install layout

A standard BridgeFire workspace layout looks like:

- `bridgefire/config/`
- `bridgefire/config/workflows/`
- `bridgefire/state/`
- `bridgefire/logs/`
- `bridgefire/tmp/`

Default files usually include:

- `bridgefire.config.json`
- `agents.default.json`
- `demo-content-workflow.json`

## Standard operating sequence

When setting up BridgeFire for a user, follow this order:

1. confirm desired install root
2. initialize directories and default files
3. validate config
4. validate workflows
5. run doctor
6. only then start supervisor/runtime flows

Do not skip validation if configuration was just created or edited.

## Configuration model

BridgeFire uses:

- `bridgefire.config.json` for global runtime config
- `agents.default.json` for role -> agent mapping
- `config/workflows/*.json` for workflow specs

Important principle:

- workflow files use `agent_role`
- config files map `agent_role` -> concrete `agent_id`

This keeps workflows portable across different OpenClaw installs.

## Workflow authoring principles

A valid workflow should define:

- `workflow_type`
- `version`
- `entry_stage`
- `stages`
- `transitions`

Each stage should clearly define:

- stage id
- agent_role
- required_fields
- success/failure events
- input/output artifacts
- optional guards
- optional memory reads/writes

Keep workflow specs generic and reusable.
Avoid embedding environment-specific session keys or machine-specific paths in workflow files.

## Validation and diagnostics

Prefer these checks in order:

1. config validation
2. workflow validation
3. doctor report

Typical tools:

- `validate_config.py`
- `validate_workflow_spec.py`
- `doctor_bridgefire.py`

If a workflow is not progressing, inspect in this order:

1. config validity
2. workflow stage/transition validity
3. state directory and indexes
4. dispatch/reply capture status
5. guard-triggered blocking

## Guardrails

When helping install or package BridgeFire:

- keep business-specific workflows out of core
- do not hardcode the author’s local machine paths
- prefer config-driven role mapping
- do not silently overwrite user config unless explicitly requested
- preserve portability across OpenClaw environments

For destructive actions like deleting user state or overwriting config, ask first.
