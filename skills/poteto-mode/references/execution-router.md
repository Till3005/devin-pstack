# Execution router

Read this before any pstack skill spawns workers, schedules work, inspects memory, or touches PR state. Canonical contract; do not duplicate conflicting rules elsewhere.

## Lanes

| Lane | Meaning |
| --- | --- |
| `cloud-native` | The current session IS a Devin Cloud session. Use direct cloud tools. Unchanged upstream behavior. |
| `local-full` | The current session is Desktop/CLI local. Everything runs locally. There is no cloud dependency. |
| `blocked` | Physical impossibility or a cloud-resident resource. Stop before side effects. |

There is no cloud-proxy lane. Local sessions never control cloud resources remotely.

### Sub-modes of `local-full`

The lane is always `local-full`; playbooks use two sub-mode labels to say how long work lives:

- `local-interactive`: work happens during the open user turn — `gh` polling, in-session subagents.
- `local-unattended`: work survives the turn end through launchd jobs resuming the session headlessly (`scripts/local_schedule.py`). Without CLI auth it degrades to session-scoped operation and says so.

## Detection

1. Cloud orchestration tools directly available → `cloud-native`.
2. Otherwise local → `local-full`.
3. `blocked` only for the cases below.

Machine-checkable aid:

```bash
python3 scripts/route_execution.py --capabilities <probe.json> --require <capability>
```

## Requirement mapping in local-full

| Requirement | Local implementation |
| --- | --- |
| Fan-out, edits, verification, UI control | `run_subagent`, one worktree per writer |
| Strong isolation | `--sandbox` seatbelt for headless workers; Docker container when dependency/port/filesystem isolation is needed; probe first, degrade to worktree with the gap named |
| Durable/unattended runs | launchd LaunchAgent running `caffeinate devin -r <session> -p` or `devin -p` headlessly, `--permission-mode accept-edits` or `smart` per user choice; use `scripts/local_schedule.py` |
| PR watching / live takeover | launchd watcher or open-turn loop using `gh`; the watcher session fixes and pushes, not just reports |
| Review triage | `gh api` review comments + local triage |
| Fleet | macOS native lane + Linux lanes in Docker; Windows is a coverage gap stated in the report |
| Automations | launchd triggers installed per automation (`scripts/local_schedule.py`); benny runs as headless triage sessions |
| Local memory/recall | `scripts/local_sessions.py`, read-only, schema-probed |

## The only blocked cases

- `lid-closed-durability` — a sleeping or powered-off Mac runs nothing. Caffeinate covers idle sleep during scheduled windows only.
- `windows-platform` — no Windows machine exists locally.
- `cloud-history`, `cloud-agent-modes` — these name cloud-resident resources. Run inside a cloud session for them; local does not proxy cloud.

Two further paths return `blocked` without naming a lane impossibility: a requirement the router does not know, and a local prerequisite the probe reported missing — `run_subagent` absent or disabled, or the launchd scheduler unavailable for `durable`, `automations`, or `live-pr-takeover`. The unlock is enabling the prerequisite or correcting the requirement, not new hardware.

Blocked shape:

```
BLOCKED: <capability> is physically impossible or cloud-resident.
Missing: <hardware or cloud session>.
No side effects were run.
Next unlock: <smallest user action>.
```

## Worker briefs

Every worker brief stands alone: goal and done predicate, lane, exact and forbidden scope, worktree/container/output dir, verification method, result contract `PASS`/`ISSUES`/`BLOCKED` with evidence. Local subagents never rely on parent conversation history.

## Permissions and unattended runs

- Interactive foreground is the default for writers.
- Unattended launchd jobs use `--permission-mode accept-edits` (default) or `smart` when the user chose it. Never `dangerous`.
- Headless jobs require one-time `devin auth login` for the CLI user. Verify with `python3 scripts/local_schedule.py probe` before scheduling.
- Never enable Bypass.

## Model boundary

Local uses subagent profile `model` fields or the default subagent model. Cloud agent modes exist only in cloud sessions. `inherit-parent`/`auto` are pstack aliases, not Devin modes.
