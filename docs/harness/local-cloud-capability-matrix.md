# Local and cloud capability matrix

What each surface can actually do, measured on a real machine. Regenerate the probe artifacts before trusting this on another machine:

```bash
python3 scripts/probe_devin_local.py --json
python3 scripts/local_schedule.py probe
```

## Runtime matrix

| Capability | Cloud session | Desktop/CLI local session |
| --- | --- | --- |
| Spawn independent workers | Managed child sessions | `run_subagent` subagents |
| Isolation | VM per child | Worktree default; seatbelt sandbox or Docker when stronger isolation is needed |
| Parallel fan-out | Yes, large | Yes, sized to the machine |
| Worker resume | Yes | Foreground resume for live subagents |
| Inspect worker events | Cloud events API | `read_subagent` results + event-level local session database (typed tool calls, diffs, exit codes, timing) |
| Cross-platform fleet | Yes, machine types and outposts | macOS native + Linux lanes in Docker; Windows is a stated coverage gap |
| Agent modes / models | `devin_mode` modes | Local subagent profiles; never pass `devin_mode` locally |
| Durable scheduling | `devin_reminder_manage` | launchd jobs running `caffeinate devin -r <session> -p`, while the Mac is awake |
| Unattended PR watching | Live takeover notifications | launchd watcher or in-turn `gh` polling |
| Review triage | Devin Review | `gh api` review comments + local triage |
| Automations | `devin_automation_manage` | launchd-triggered headless triage sessions |
| Session recall | Cloud session search | Read-only schema-probed local session database |
| Local UI control | No | Yes |

## Hard limits of local execution (physical, not design)

1. A sleeping or powered-off Mac runs nothing. Lid-closed durability does not exist locally.
2. Windows platform verification is impossible on a Mac. Linux is covered through Docker.
3. Unattended headless execution requires one-time CLI auth. The standard SWE-2.1 family runs on the free tier once `HTTPS_PROXY` is set on proxy-dependent machines; without auth everything degrades to session-scoped operation. See `cli-auth.md`.

## Lane selection contract

1. Inside a cloud session → `cloud-native`.
2. In any local session → `local-full`. There is no cloud-proxy lane.
3. `blocked` only for the physical limits above or cloud-resident resources (cloud history, cloud agent modes).

A skill chooses the lane before naming tools in a worker brief. A local session never emits a bare cloud-only tool call as if it were locally available.

## Probe interpretation rules

- CLI auth and Desktop auth are separate. A logged-out shell CLI says nothing about Desktop.
- The local session database is an internal schema. Read it only after schema probing, always read-only, workspace-scoped.
- CLI authentication on Windsurf-flavored accounts requires the enterprise login path; see `docs/harness/cli-auth.md`.

## Baseline measured on this machine (2026-12-01)

| Probe | Result |
| --- | --- |
| CLI binary | Present at `~/.local/bin/devin` and inside Devin.app |
| Docker | 29.5.2 running; Linux execution verified; `/tmp` is not shared — mount workspace paths |
| launchd lifecycle | install/list/remove verified end to end |
| Parallel subagent fan-out | verified live with per-writer output isolation |
| Session database | schema-probed; tables include `sessions`, `message_nodes`, `message_search`, `tool_call_state`, `subagent_heads`, `live_row_times`, `session_window_tools`; event-level exploit documented in `sessions-db-evidence-map.md` |
| CLI auth | authenticates with `HTTPS_PROXY` on proxy-dependent machines; headless verified end-to-end on the free SWE-2.1 family |
