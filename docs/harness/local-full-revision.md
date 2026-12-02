> **Status: superseded design record.** Kept for decision history. The implemented truth is `execution-router.md` and `verification-matrix.md`; items described here as deliverables may not exist.
# Full-local revision: Devin Desktop local as a complete solution

Supersedes the hybrid lane design for local sessions. User decisions (2026-12-01):

1. **Durability**: Mac awake = overnight unattended runs must work locally. Lid-closed sleep is an accepted physical limit.
2. **Isolation**: lightest optimal — worktree by default, seatbelt sandbox / Docker when stronger isolation is needed and available.
3. **Cloud boundary**: in a Cloud session use cloud-native; in a local session there is NO cloud dependency. `cloud-via-mcp` is removed.

## Measured local primitives (2026-12-01, this machine)

| Primitive | Status | Use |
| --- | --- | --- |
| `devin -p "prompt"` | present (CLI 3000.14.30833) | Headless non-interactive sessions |
| `devin -r <id> -p` | present | Resume a session headlessly — multi-step unattended runs |
| `--permission-mode` | present: auto / accept-edits / smart / dangerous | Unattended permission posture; never `dangerous` in pstack |
| `--sandbox` | present, macOS seatbelt | Lightweight worker isolation without Docker |
| `--export` | present | Audit trail export for unattended runs |
| Docker | running, 29.5.2 | Linux fleet matrix + strong worker isolation when needed |
| launchd / launchctl | present | OS-level scheduling, survives terminal close, runs while Mac awake |
| caffeinate | present | Prevent idle sleep during unattended runs |
| gh | authenticated | PR watching, review triage, CI polling |
| sessions.db | schema-probed | Local recall (already built) |

## Lanes (revised)

| Lane | Meaning |
| --- | --- |
| `cloud-native` | Current session IS a Cloud session. Direct cloud tools. Unchanged. |
| `local-full` | Current session is Desktop/CLI local. ALL work is local: subagents, worktrees, sandbox/Docker isolation, launchd scheduling, gh PR loops, sessions.db memory. |
| `blocked` | Physical impossibility only: lid-closed execution, Windows platform matrix without a Windows machine. Everything else must have a local path. |

`cloud-via-mcp` is deleted. `.mcp.json` and the devin-cloud server declaration are removed. MCP may still be used for non-cloud tools, but never as a cloud control plane.

## Capability mapping (local-full)

| Capability | Local implementation |
| --- | --- |
| Fan-out | `run_subagent` + per-writer worktrees (default) |
| Strong isolation | `--sandbox` seatbelt for headless workers; Docker container when the task needs dependency/port/filesystem isolation |
| Unattended runs | launchd LaunchAgent running `caffeinate devin -r <id> -p "<checkin>"` or `devin -p` on schedule; `--permission-mode accept-edits` or `smart` per user choice |
| Autopilot | Owner session + launchd heartbeat checkins; verifier fan-out via run_subagent; merge decisions require verifier verdicts as before |
| PR watching | launchd watcher job: headless session runs gh checks, fixes, pushes; or open-turn gh loop for interactive babysit |
| Review triage | gh api review comments + local triage loop |
| Fleet | macOS native lane + Docker Linux lanes (distros/runtimes); Windows = blocked with explicit coverage gap in report |
| Automations/benny | local automation registry (`~/.devin-pstack/automations/*.json`) + launchd triggers + headless sessions |
| Memory/recall | sessions.db adapter (built) |
| Cloud sessions | unchanged cloud-native path |

## Physical limits (the only honest blocked cases)

1. Mac asleep/off: nothing local runs. Mitigation: caffeinate during scheduled windows; user-facing docs must say so.
2. Windows verification on a Mac: impossible without a Windows machine. Fleet reports it as a coverage gap.

## Implementation order

1. Router rewrite + validator + tests
2. `scripts/local_schedule.py` — launchd job install/list/remove for headless devin sessions
3. `scripts/local_automations.py` — registry + trigger wiring
4. Probe update: docker/sandbox/headless/launchd detection
5. Skill rewrites: autopilot-full/stack, autonomous-run, babysit, shipping, fleet, benny setup, poteto-mode, setup-pstack, poteto-help
6. Delete `.mcp.json`; remove MCP references from docs/skills; docs rewrite
7. Validate, test, commit

## Activation requirement

Headless CLI sessions require CLI auth (`devin auth login`, browser flow). Desktop auth does not cover it. This is a one-time user action; everything else is repo-side.
