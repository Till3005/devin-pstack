# Execution router

Read this before any pstack skill spawns workers, schedules work, inspects memory, or touches PR state. Canonical contract; do not duplicate conflicting rules elsewhere.

## Lanes

| Lane | Meaning |
| --- | --- |
| `cloud-native` | The current session IS a Devin Cloud session. Use direct cloud tools. Unchanged upstream behavior. |
| `local-full` | The current session is Desktop/CLI local. Everything runs locally. There is no cloud dependency. |
| `blocked` | Physical impossibility or a cloud-resident resource. Stop before side effects. |

There is no cloud-proxy lane: lane decisions never route local work through cloud, and local lanes never depend on it. One measured exception exists for direct control-plane calls, not lane execution: `scripts/cloud_session.py` reaches the v3 sessions API from a local session — it creates a cloud session with an explicit `devin_mode` (the CLI's `--model` flag is silently ignored for cloud sessions, which always read back `fusion`) and reads session status, messages, and `acus_consumed` (the enterprise meter — not a cost signal on self-serve plans). A session spawned that way is fire-and-poll, not a managed pstack worker: no `notify_on_response`, no `run_workflow`. Free-mode sessions cannot be created by any automated path — the server rejects API, CLI, and pty starts (verified 2026-12-03). `scripts/cloud_pty_session.py`'s pty drive of the interactive picker produces paid SWE-2.x preview sessions (`selected_devin_mode: swe-2-*`), not free ones; it is a paid-mode driver for picker-only models and needs the same explicit approval as any paid create. The actual zero-quota path is human-started: the user opens free sessions in the webapp/Desktop picker, and the read API drains them — `scripts/cloud_session.py drain` polls a session of any origin to its final assistant message(s). The `cloud-free-workers` playbook owns the pattern; swarm's `cloud-free workers` subsection consumes it. Every cloud session creation, paid or free, requires explicit prior user approval of the model: paid modes spend plan quota, free modes spend the plan's concurrency cap (Pro 2 / Max 4). Modes the user pre-approved in `~/.devin/rules/pstack-models.md` count as the approved envelope; unattended runs must name that envelope and its caps, never a silent default.

The documented bridge between lanes is `/handoff [task]`, typed at the prompt of a local session: it creates a cloud session carrying the repo and branch, the conversation, and the uncommitted diff including untracked files, then tracks it from the terminal or web app. From a cloud session `/handoff` (same as `/pickup`) goes the other way, fetching the session's pull-request branch into the local checkout. It is an operator move, not a spawn primitive — the agent cannot invoke it, the created session is one the operator watches rather than a managed pstack worker, it refuses when the org has no connected git provider (`devin setup` is the fix), and creating the cloud session carries the same cost-approval rule as any other.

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
| Strong isolation | `--sandbox` seatbelt for headless workers (always pairs with `autonomous` mode); Docker container when dependency/port/filesystem isolation is needed; probe first, degrade to worktree with the gap named |
| Durable/unattended runs | launchd LaunchAgent running `caffeinate devin -r <session> -p` or `devin -p` headlessly, `--permission-mode accept-edits` or `smart` per user choice, or `autonomous` for jobs that should run shell commands inside the OS sandbox; use `scripts/local_schedule.py` |
| PR watching / live takeover | launchd watcher or open-turn loop using `gh`; the watcher session fixes and pushes, not just reports |
| Review triage | `gh api` review comments + local triage |
| Fleet | macOS native lane + Linux lanes in Docker; Windows is a coverage gap stated in the report |
| Automations | launchd triggers installed per automation (`scripts/local_schedule.py`); benny runs as headless triage sessions |
| Local memory/recall | `scripts/local_sessions.py`, read-only, schema-probed |
| Zero-quota fan-out | Human-started free cloud workers: user starts N ≤ plan cap (Pro 2 / Max 4) sessions in the webapp/Desktop picker; automation prepares briefs and drains via `scripts/cloud_session.py drain` — see the `cloud-free-workers` playbook |

## The only blocked cases

- `lid-closed-durability` — a sleeping or powered-off Mac runs nothing. Caffeinate covers idle sleep during scheduled windows only. The documented escape is `/handoff`, which moves the task to a cloud VM that keeps running.
- `windows-platform` — no Windows machine exists locally.
- `cloud-history`, `cloud-agent-modes` — these name cloud-resident resources for lane purposes. Run inside a cloud session for them; `scripts/cloud_session.py` covers ad-hoc reads and creation over the v3 API but is a control-plane call, not a lane.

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
- Unattended launchd jobs use `--permission-mode accept-edits` (default), `smart` when the user chose it, or `autonomous` when the job's work is shell-bound: autonomous auto-approves shell commands inside the `--sandbox` boundary (workspace writable, everything else read-only) but `edit`/`write` tool calls still prompt, so headless file writes must go through shell commands. Never `dangerous`.
- Headless jobs require one-time `devin auth login` for the CLI user. Verify with `python3 scripts/local_schedule.py probe` before scheduling.
- Never enable Bypass.

## Model boundary

Local uses subagent profile `model` fields or the default subagent model. Cloud agent modes exist only in cloud sessions. `inherit-parent`/`auto` are pstack aliases, not Devin modes.
