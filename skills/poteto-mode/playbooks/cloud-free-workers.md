### Cloud free workers

**You own the briefs and the drain. The human owns the start click — that boundary is the compliance, not a courtesy.**

Free-mode cloud sessions (the "Free (powered by SWE-2)" picker entry) spend zero plan quota but cannot be started by any script: the server rejects API, CLI, and pty-driven starts, and every session those paths produce is a paid one regardless of what the picker shows. Only a human in the webapp, Desktop, Slack, Teams, or mobile app can start one. Automation's half is preparing briefs a paste can carry, draining results over the v3 API (which works on sessions of any origin), and feeding follow-ups through `scripts/cloud_session.py send`.

Use this when fan-out work fits public-repo or independent text artifacts, zero quota matters more than convenience, and the user is present to click start. Otherwise a paid-mode swarm or `local-full` subagents cost less coordination than they cost quota.

1. **Prepare N briefs, N ≤ the plan's free concurrency cap (Pro 2, Max 4).** Each stands alone like any worker brief, plus two extras: it opens with `WORKER <nonce>:` on the first line so the session's auto-title carries the nonce, and it ends with the report-back contract — the worker's final message is the structured result. Template below.
2. **Hand the user the batch.** They start one free session per brief in the webapp or Desktop, picking Free (powered by SWE-2), and paste one brief each. Never automate the start click or drive the picker — the human start is the only compliant path, and a scripted start burns paid quota instead.
3. **Find the workers.** `scripts/cloud_session.py list` and match sessions by the nonce in their titles; record each session id. The user can also paste session URLs back — the trailing id is all drain needs. Title matching works only for freshly-pasted sessions: a session's title is set by the paste that created it and never changes on reuse, so a second batch sent into parked sessions correlates by the recorded session-id ↔ nonce mapping, not by `list` titles.
4. **Drain.** `scripts/cloud_session.py drain <session_id>` polls until the session settles, then prints the final assistant message(s) — the result contract. A session that idles mid-task can suspend before finishing: `timed_out: true`, a running `status`, or a missing `RESULT:` block means the verdict is absent, not failed, and `truncated: true` on the event means the tail was cut at 4000 chars — nudge it with `scripts/cloud_session.py send <session_id> <text>` (free sessions pass its mode gate unflagged), asking for a condensed resend if truncated, or record a gap.
5. **Synthesize.** Apply the swarm aggregation contract: every brief gets a verdict, dropouts are named, raw transcripts are never pasted.

Brief template:

```text
WORKER <nonce>: <one-line goal>
Repo: <public clone URL or pushed branch>. Do not push to main; open a PR or report text.
Task: <fully self-contained scope — a cloud worker cannot see local uncommitted state>
Verify: <a check the worker can run and pass/fail>
Budget: <N> minutes wall-clock. At the cap, stop and post RESULT with whatever is proven — silence past budget reads as wandering.
Permissions: if a tool stalls on an interactive grant, record it and move on — never wait for it.
Finish with a final message shaped exactly — post it as a normal
message in your OWN transcript, the artifact `drain` reads; a reply to
a cross-session `devin_session_interact` message routes to the sender
as a live event and is never recorded in your transcript. The event
stream truncates message text at 4000 chars — keep the whole report
under the cap:
RESULT: PASS|ISSUES|BLOCKED
<summary lines with evidence>
```

Constraints: secrets never go in briefs — cloud workers get a fresh VM with no local credentials and nothing the brief does not carry. Point them at pushed branches and public state only. Git work goes through the `git_*` tools — `gh` is unauthenticated inside cloud sessions. Cloud sessions stamp their own commit provenance: the platform appends `Generated with [Devin](https://devin.ai)` and its own `Co-Authored-By` trailer to commits a cloud worker makes — verified on merged PR #3, where all four commits carry `Generated with [Devin]` once and `Co-Authored-By: Devin AI`, while the two commits whose brief demanded the repo's manual trailer carry a second `Co-Authored-By: Devin` line. So briefs for cloud workers must not ask for a manual `Co-Authored-By` or `Generated-with` line — omit trailer instructions for cloud, or every commit lands with duplicated provenance. Which other environments auto-append is UNPROVEN; the local commit convention is unchanged. There is no `notify_on_response` or `run_workflow` on this substrate — interact's `message` schema does carry a `notify_on_response?` flag (captured 2026-12-03, never invoked) — in `local-full` terms the drain poll is the whole coordination, so keep N small and tasks independent.

#### Orchestration

Pick the coordinator by where it must stay awake:

- **Local driver (verified — the default above).** The local pstack session drives workers through `scripts/cloud_session.py list`/`drain`/`send` over the v3 API. Preferred for interactive use: the coordinator sees local state, and the human is already present for the start clicks.
- **Cloud coordinator (mechanism-proven 2026-12-03; mission-proven pending).** A coordinator cloud session drives sibling sessions in-session through `devin_session_interact` — `get` (full fields incl. `pull_requests`), `get_messages` (cursor-paginated), and `message` verified end to end inside a `free-for-teams` session with no mode or billing restriction text, and `session_id` accepting a list — cloud-side orchestration without the REST API, the fit for unattended cloud fleets where no local driver stays awake. A `message` to a parked sibling woke it, executed, and drew a reply in ~15 seconds; a bogus session id fails cleanly (HTTP 403 via MCP tool error). Unproven still: a sibling driven through a full production mission, and every mutating action (`sleep`/`terminate`/`archive`/`unarchive`/`set_tags`/`rename`/`forward_to_slack` — schemas captured, never invoked). Its own start obeys the same rule: a free coordinator is human-started, a scripted one is paid. The harvest caveat under the conductor lane below is its critical operating rule.

**Permission-pending boundary.** Some mutations stall on an interactive grant instead of executing — `devin_shared_file_manage` `subscribe`/`delete` returned `Permission requested... This action has NOT happened yet`. Briefs must tell workers to record a pending grant and continue, never block on it: from the drain side a stalled worker looks like a suspended session, not a completed wait.

#### Free-fleet orchestration

One driver runs many missions through the workers above: the loop below is the controller, git is the checkpoint, and live session status plus PR state is the truth. Ops state lives on an orphan branch `fleet` (name configurable) in the working repo — created at use time, never merged, quarantined from the product tree. A driver that lost the branch could rebuild it from `list`/`status` and open PRs, minus the authored briefs. The human's standing share: push mission files to `fleet` (hand-authored, or a local task that turns a backlog into missions), read `fleet.md`, click merge.

Layout, created on first use:

```text
branch `fleet` (orphan):
  DRIVER                  # single-writer lease: lane, session_id, claimed_at, heartbeat
  fleet.md                # roster + mission table, rewritten each cycle
  missions/queue/<id>.md  # authored briefs, unassigned or in-flight
  missions/done/<id>.md   # terminal — git mv is the transition
```

A mission file's frontmatter carries authoring-time facts only — no status field, because state is derived each cycle from directory + live status + PR state and nothing can go stale. The mission file is the ops record, not the payload: its `---` frontmatter would displace `WORKER <nonce>:` from line 1 if sent verbatim, so the injectable brief is derived by stripping the frontmatter (or carried as its own artifact). What `send` delivers is the body, whose first line is `WORKER <nonce>:` per the contract above:

```text
---
id: m017-validate-lane-docs
nonce: m017-f3a2                        # unique per mission; echoed in RESULT
repo: Till3005/devin-pstack
requires: [m012]                        # hard ordering: deps in done/ or merged
conflicts: ["skills/poteto-mode/**"]    # advisory only — biases assignment, never blocks
max_rounds: 2                           # review-fix cap before failed
budget_min: 30                          # wall-clock cap; the driver interrupts past it
type: task | review                     # review adds target_pr: <url>
---
<brief body — the contract above, under the 4000-char cap>
```

The worker's RESULT block gains lines so harvest is exact-match, not heuristic:

```text
RESULT: PASS|ISSUES|BLOCKED    # reviews: MERGE-READY | FIX: <findings> | REJECT
NONCE: m017-f3a2
PR: <url>
BRANCH: <name>
```

Derived lifecycle: `queued` (in `missions/queue/`, `requires` met) → `assigned` (fleet.md row stamped, brief sent) → `running` → `delivered` (settled with a matching-NONCE RESULT) → `reviewing`/`fixing` → `done`. `stalled` earns one nudge; `orphaned` requeues. Terminal states — each a `git mv` into `done/`, the fleet.md row carrying which: `done` (delivered and reviewed through to a mergeable or merged PR), `done-negative` (`RESULT: BLOCKED`, or `ISSUES` with no `PR:` — a legitimate terminal, the honest negative: the premise was falsified or impossible, which is a completed mission, recorded so it never requeues — trust it, never retry the premise), `failed` (RESULT absent past the nudge cap, or `max_rounds` exceeded).

Driver cycle — every step derives from current state, so a rerun after a crash converges:

1. `git pull` the ops branch; read `DRIVER`. A foreign heartbeat younger than two cycle intervals → stand down this cycle. Stale or absent → write your own claim and drive. Two drivers' worst case is a duplicate brief send — harmless, since a re-sent brief re-wakes a parked worker into the same task.
2. Refresh each rostered session (`status`). Dead (404/archived/unresolvable) → roster dead; its mission requeues with a continuation brief ("prior worker died; continue branch `<b>`; PR `<url>` if opened") — branch and PR come from live reads.
3. Harvest settled workers (`drain`; `messages` for one already parked): match `NONCE:` to a mission; `git mv` terminal missions to `done/`. Settled without a RESULT → one "reply RESULT:" nudge; a second stall fails the mission and frees the slot. A worker still `working` past its mission's `budget_min` is wandering, not slow — `send` a redirect or demand the RESULT now; never wait for self-termination. Mind `messages --limit N`: it pages from the head of the event stream — the N oldest events, with `has_next_page` flagging the rest — so the tail of a long session is `messages --tail`, which walks the cursor to the end and keeps the newest `--limit` events — or `drain`, the settle-aware read.
4. Assign: idle worker × eligible queued mission. Stamp the fleet.md row and push, then `send` the brief — the mission file's body, frontmatter stripped — mark-then-send means a crash between the two re-derives, and a duplicate send is harmless. `conflicts:` overlap with in-flight work biases the pick, never blocks it.
5. Review: delivered PRs get a `type: review` mission on a different worker; `FIX:` returns to the implementer (its checkout and PR are costly to move), `round` capped by `max_rounds`. Fleet under two sessions or all busy → a local `run_subagent` reviews the fetched branch.
6. Checkpoint: rewrite `fleet.md`, refresh the `DRIVER` heartbeat, push.
7. Wait, repeat — an interactive run, or a `scripts/local_schedule.py` tick (arming UNPROVEN on this install).

Failure semantics, measured U10 on `08043ad6`/`264cfbac` (zero quota). Impossible missions are fast honest negatives — a clone-and-edit brief against a nonexistent repo settled `RESULT: BLOCKED` with the verbatim git error 62s after send; trust the verdict and record `done-negative`. The dangerous case is the vague contract-free brief: one never settled in 12 minutes, held `working` with a silent transcript, and autonomously opened an unplanned PR — contract precision is the safety boundary, which is why `Budget:`/`budget_min` is a template field and not advice. `send` is the interrupt: 3s ack, ~45s end-to-end measured from delivery, so a driver can and should redirect a running or wandering worker. Reuse is safe — 15 missions over 11.7h on one slot showed flat ack latency and zero instruction drift — but the first `send` into a long-parked slot pays a one-time ~2min cold ack, so pre-warm rostered slots before assigning. Detection signatures: settled with `RESULT: BLOCKED` is the honest negative; `working` plus transcript silence is ambiguous — the only outside observables are the `pull_requests` delta and the wall clock.

Adoption binds each worker slot once: the human pastes `WORKER fleetboot-<date>: reply exactly "READY"`, then the driver's adopt step — a `status` GET, the `free-for-teams` mode gate, a roster write — registers it. Only rostered sessions ever receive briefs; a dead slot re-binds with the same two gestures. Reuse is the normal path, not the exception: real operation re-binds parked sessions, which needs no fresh paste — the adopt step alone (`status` GET, mode gate, roster write) registers the slot for its next mission. Ownership check — learned 2026-04-26: a rostered slot may belong to another orchestrator (e.g. a factory session driving the fleet for its own project). Before injecting any brief into a session you did not most-recently drive, read its tail transcript for foreign missions (another orchestrator's nonces, unrelated repos). If foreign traffic exists, the slot is not yours — stand down and use another lane. Cross-orchestrator injection does not corrupt state, but workers deprioritize your mission mid-flight and your harvest timing becomes unpredictable. Two consequences, stated plainly: a reused session's title does not change, so nonce-in-title matching only ever works on fresh sessions; on a reused slot the roster's session-id ↔ mission mapping is the correlation key, and the nonce lives in the brief body and the RESULT's `NONCE:` line, not the title.

Workers never touch the ops branch: briefs fence them off `fleet`, off merges, and onto a per-mission branch prefix. Review runs cheapest-first — the Devin Review bot fires on every PR (every brief carries "respond to Devin Review comments"), then the different-worker review mission ("break this change; prove each finding with a run; no findings is a valid result" — same model, a second context not a second mind), then the local fallback, and the human merge last: the quality boundary, never automated. The reviewer's real job beyond findings is test-merging against fresh `origin/main`, since `conflicts:` no longer serializes anything.

Conductor lane — mechanism-proven 2026-12-03 (probes U6/U7 inside session `08043ad6`), mission-proven pending: a rostered worker promoted by `send` ("you are the conductor; ops state is on branch `fleet`; drive the roster") runs the same cycle over `devin_session_interact`. Proven: `get`/`get_messages`/`message` run restriction-free inside `free-for-teams`, and `message` to a parked sibling woke it and drew a reply in ~15 seconds. The critical operating rule is the harvest caveat: a sibling's reply to an interact `message` routes back to the sender session as a live event and is never recorded in the sibling's own transcript — both REST `messages` and interact `get_messages` showed it absent — and `waiting_for_user` cannot distinguish answered-correctly from parked. So the conductor captures replies live at send time, treats status as settle-signal only, and relies on the worker's self-posted transcript RESULT for the durable record — which is why the brief contract above demands a normal own-transcript message. Still unverified: a sibling driven through a full production mission, a worker's `git_*` writes reaching the orphan branch, the mutating actions (schemas captured, never invoked), and the poll loop surviving a long unattended run. Rotation is the designed answer to conductor context exhaustion: the conductor brief's final act sends the conductor brief to a rostered sibling, which writes a fresh `DRIVER` claim; the stale heartbeat stands the old conductor down. `extend_context` may stretch the interval — UNPROVEN.

Capacity is honest: 25–40 minutes per shipped mission (one implement+test+PR mission measured at 15, plus harvest latency, review, a fix round) — ~6–8 missions/hour on four workers, ~4–6 with a slot spent conducting. The shipped cap is human merge attention; surplus piles up as merge-ready PRs, not blockage.

**Reply:** the briefs handed off, the session ids matched to nonces, each worker's verdict with evidence, and any suspensions or gaps — for a fleet run, the `fleet` branch and its `fleet.md` dashboard are the report.
