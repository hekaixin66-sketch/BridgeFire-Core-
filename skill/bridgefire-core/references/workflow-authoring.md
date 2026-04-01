# Workflow Authoring

## Minimum valid workflow
A workflow should define:
- `workflow_type`
- `version`
- `entry_stage`
- `stages`
- `transitions`

## Stage authoring rules
Each stage should clearly define:
- `id`
- `agent_role`
- `required_fields`

Recommended additional fields:
- `lane`
- `timeout_seconds`
- `success_events`
- `failure_events`
- `input_artifacts`
- `output_artifacts`
- `guards`
- `memory_reads`
- `memory_writes`

## Portability rules
- Use logical `agent_role`, not concrete machine-specific session keys.
- Keep artifacts generic.
- Keep business-specific assumptions out of core demo workflows.

## Good workflow pattern
For async-capable publishing or execution systems, prefer:
- `submit`
- `verify`

Instead of collapsing both into a single success stage.

## Validation
Always run workflow validation after editing a workflow file.
