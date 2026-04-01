# Install BridgeFire Core

## Goal
Install BridgeFire Core into an OpenClaw workspace and create a usable initial layout.

## Recommended sequence
1. Ensure the BridgeFire Core package is present in the workspace.
2. Run the init script:
   - `bash plugin/scripts/init_bridgefire.sh`
   - optionally pass `--root <path>`
3. Confirm these files exist:
   - `config/bridgefire.config.json`
   - `config/agents.default.json`
   - `config/workflows/demo-content-workflow.json`
4. Run doctor:
   - `python plugin/scripts/doctor_bridgefire.py --root <bridgefire-root>`
5. Only after doctor reports healthy/degraded should you continue editing configs or starting runtime services.

## Notes
- Do not overwrite user config silently unless explicitly requested.
- Default root should be separate from unrelated workspace state.
- Treat init + doctor as the minimum installation handshake.
