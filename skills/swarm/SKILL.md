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

Read the execution router at `../poteto-mode/references/execution-router.md` before spawning. The lane is part of the swarm contract.

## Phase A: Frame

1. State the done predicate and the artifact or report the swarm must return.
2. Choose the shape. Partition into slices, race N workers on identical briefs, or mix both. For a race or mixed shape, declare `first pass`, `rank all`, or `best-of` before spawning.
3. Declare required capabilities: `same-machine`, `low-cost`, `vm-isolation`, `cross-platform`, `durable`, `inspect-events`, or `parallel-fanout`. A platform-sensitive or crash-resumable swarm has cloud requirements. A same-checkout verification sweep is usually local work.
4. Give each worker its own writable output when it writes. Cloud children already have separate VMs and checkouts. Local writers get separate git worktrees or private output directories. When workers verify or measure commits, each brief names the exact SHAs. A measurement brief also names the method: sample count, what one sample is, and order.

## Phase B: Choose lane

### cloud-native

Use direct cloud orchestration when the current session is already in Devin Cloud.

- Cloud workers spend real plan quota. Before spawning, ask the user with the structured question tool, presenting the concrete options with their cost class — free-mode SWE-2.x (zero quota, Pro 2 / Max 4 concurrent) versus the paid modes `lite`/`fast`/`normal`/`fusion`/`ultra` — and proceed only on explicit approval with the user-chosen model. Modes the user pre-approved in `~/.devin/rules/pstack-models.md` count as an approved envelope; anything outside it gets asked, never defaulted.
- Pick worker modes from `cloud_modes` in `~/.devin/rules/pstack-models.md`. Legacy top-level role lines still count as cloud modes. If the rule or `swarm workers` line is missing, use `normal`.
- For `auto` or `inherit-parent`, omit `devin_mode` so workers inherit the parent mode.
- For one to four workers, use one `devin_session_create` batch with `notify_on_response: true` on every spec. For five or more workers, a race you may rerun, or any pipeline, use `run_workflow` so a crash resumes instead of respawning the swarm.
- If cloud session creation rejects a mode, use the closest available mode below it on `ultra` > `fusion` > `normal` > `fast` > `fast-ultra` > `lite` and say so.

### local-full

Use `run_subagent` when the current session is local. This is the only local lane; there is no cloud fallback. (`scripts/cloud_session.py` can create a cloud session from local over the v3 API, but it stays control-plane-only: such a child is outside the swarm contract — no `notify_on_response`, no `run_workflow`, no `read_subagent` drain — so it is an explicit side channel for cloud-resident work, never a swarm worker.) The opt-in `cloud-free` worker substrate below is the one sanctioned exception.

- Pick the profile from `local_profiles` in `~/.devin/rules/pstack-models.md`, normally the `swarm workers` line. If no rule exists, use the plugin's write-capable delegate profile for write workers — `poteto-agent` or `devin-pstack:poteto-agent`, whichever form your session exposes — and `subagent_explore` for read-only workers.
- Never pass `devin_mode` to a local subagent.
- Prefer foreground for writers unless permissions are preflighted. Background workers cannot request new permission.
- Keep local fan-out sized to the machine. Strong isolation is available: seatbelt sandbox or Docker per worker when the task needs it (probe first). Platform-sensitive swarms can use Docker Linux lanes; Windows coverage is physically impossible and must be stated as a gap, never faked.

#### cloud-free workers

An opt-in worker substrate under `local-full`, not a lane and never an automatic fallback: the caller chooses it explicitly when `low-cost` and `parallel-fanout` are both declared and local rate limits bind. It spawns free-mode SWE-2.x cloud sessions through `scripts/cloud_free_session.py` — zero plan quota, concurrency-capped at Pro 2 / Max 4. Zero quota does not skip approval: ask the user with the structured question tool, naming the free model (`SWE-2.1` / `SWE-2 Flash`) and the slot count, and proceed only on explicit approval or a pre-approved `pstack-models.md` envelope with caps.

- Spawn one background process per worker: `scripts/cloud_free_session.py run --prompt-file brief-i.txt > out/worker-i.transcript 2> out/worker-i.err &`, with N ≤ the plan's free concurrency cap.
- `cloud_free_session.py` never emits the session id (a known gap — TODO: the script should print it). Drain by `wait`ing each pid, parsing the worker's final `RESULT:` block from its transcript file, and matching the session in `scripts/cloud_session.py list` by `created_at` for the authoritative `status`/`messages` check. `devin_mode: null` on read-back is the proof no paid mode was billed.
- Exit 4/5 (model failed to set / no turn) means the worker never ran — respawn once. Exit 3 (timeout) may still finish server-side; verify with `status` before recording a gap.
- Briefs carry the same standalone contract as local workers plus a `RESULT: PASS|ISSUES|BLOCKED` block the worker must end with. Keep cloud-free workers on public-repo work whose output is text or a PR — nothing local reaches the cloud VM, and there is no `notify_on_response` or `run_workflow` resume.

### blocked

Blocked is reserved for physical impossibilities and cloud-resident resources. If the declared capabilities hit one, stop before spawning. Report the capability, missing lane, and next unlock. Do not spawn a partial swarm whose result will look like full coverage.

A caller without spawn capability — such as a child session, where `run_subagent` is absent — cannot fan out. It simulates the swarm serially, running each brief itself under the same result contract, and says so in the report.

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
