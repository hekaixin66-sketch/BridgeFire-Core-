# Troubleshooting BridgeFire Core

## If init succeeds but doctor fails
Check in this order:
1. config file exists and is valid JSON
2. agents file exists and has roles
3. workflow files exist
4. workflow transitions are valid
5. state directories and indexes exist

## If workflow validation fails
Typical causes:
- missing `entry_stage`
- unresolved `agent_role`
- unresolved guard
- unresolved artifact
- duplicate transition keys
- no terminal path

## If doctor reports degraded
Typical causes:
- optional files missing
- partial state initialization
- disabled workflows in registry
- non-fatal warnings from workflow semantics

## If task pipelines do not advance
Inspect in this order:
1. config validity
2. workflow validity
3. required fields emitted by the current stage
4. guard-triggered blocking
5. dispatch/reply capture status
6. supervisor recovery path

## Important reminder
Do not debug business logic first if the workflow/config/runtime layer is invalid.
