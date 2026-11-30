---
name: swarm
description: "Fan out N parallel workers, drain them, and return one report. Use for /swarm, 'swarm this', or parallel coverage, races, gauntlets, and exploration."
---

# Swarm

Open a todolist with one entry per phase before launching anything.

1. Frame
2. Choose lane
3. Fan out
4. Aggregate
5. Report

Read the execution router at `skills/poteto-mode/references/execution-router.md` before spawning. The lane is part of the swarm contract.

## Phase A: Frame

1. State the done predicate and the artifact or report the swarm must return.
2. Choose the shape. Partition into slices, race N workers on identical briefs, or mix both. For a race or mixed shape, declare `first pass`, `rank all`, or `best-of` before spawning.
3. Declare required capabilities: `same-machine`, `low-cost`, `vm-isolation`, `cross-platform`, `durable`, `inspect-events`, or `parallel-fanout`. A platform-sensitive or crash-resumable swarm has cloud requirements. A same-checkout verification sweep is usually local work.
4. Give each worker its own writable output when it writes. Cloud children already have separate VMs and checkouts. Local writers get separate git worktrees or private output directories. When workers verify or measure commits, each brief names the exact SHAs. A measurement brief also names the method: sample count, what one sample is, and order.

## Phase B: Choose lane

### cloud-native

Use direct cloud orchestration when the current session is already in Devin Cloud.

- Pick worker modes from `cloud_modes` in `~/.devin/rules/pstack-models.md`. Legacy top-level role lines still count as cloud modes. If the rule or `swarm workers` line is missing, use `normal`.
- For `auto` or `inherit-parent`, omit `devin_mode` so workers inherit the parent mode.
- For one to four workers, use one `devin_session_create` batch with `notify_on_response: true` on every spec. For five or more workers, a race you may rerun, or any pipeline, invoke `dynamic-workflows` and use `run_workflow` so a crash resumes instead of respawning the swarm.
- If cloud session creation rejects a mode, use the closest available mode below it on `ultra` > `fusion` > `normal` > `fast` > `fast-ultra` > `lite` and say so.

### cloud-via-mcp

Use the connected `devin-cloud` MCP server when the current session is local and the swarm needs cloud capabilities. The workers are real cloud sessions. Apply the `cloud-native` mode and batching rules through the MCP tools. Do not treat the MCP tool names as local built-ins.

### local-subagent

Use `run_subagent` when the work is same-machine exploration, editing, verification, UI control, or low-cost fan-out and no cloud-only requirement exists.

- Pick the profile from `local_profiles` in `~/.devin/rules/pstack-models.md`, normally the `swarm workers` line. If no rule exists, use `devin-pstack:poteto-agent` for write-capable workers and `subagent_explore` for read-only workers.
- Never pass `devin_mode` to a local subagent.
- Prefer foreground for writers unless permissions are preflighted. Background workers cannot request new permission.
- Keep local fan-out small enough for the machine. Without a cloud lane there is no dynamic workflow journal, no VM isolation, and no cross-platform matrix. If the swarm contract needs those, use the blocked contract instead of pretending parity.

### blocked

If the declared capabilities require a missing lane, stop before spawning. Report the capability, missing lane, and next unlock. Do not spawn a partial swarm whose result will look like full coverage.

## Phase C: Fan out

Spawn all workers as close to simultaneously as the lane allows. Every brief stands alone. Include:

1. Goal and done predicate.
2. Lane and isolation path.
3. Exact slice or race arm.
4. Repo, branch, worktree, or output directory.
5. Verification method.
6. Result contract: `PASS`, `ISSUES`, or `BLOCKED`, with evidence.

A worker that can prove a defect reports `ISSUES` and lists every issue it can prove, not only the first. If a worker drops out, proceed with N-1 and note it.

## Phase D: Aggregate

Read settled worker results through the same lane that spawned them. In cloud lanes use cloud session status, messages, structured output, or events. In the local lane use `read_subagent`. Drop a result that does not record the SHAs and method its brief names, and respawn that worker once. After a second miss, record a gap. A gap does not count as a pass.

For coverage, every required slice needs a result. For a race, apply the selection rule declared up front. Do not paste raw worker dumps.

## Phase E: Report

Return one consolidated in-chat report with:

- Lane and why it was chosen.
- Result table.
- Issue one-liners with evidence.
- Gaps or dropouts.
- Race rule when used.
- Any cloud-only coverage that remained blocked.
