### Autonomous run

**You own the exit condition. Define done, then drive to it without stopping.**

1. State the exit condition as a checkable predicate before the first iteration: tests green, repro fixed, all N PRs merged, pixel-diff zero.
2. Choose the execution lane before choosing the wake mechanism, per `../references/execution-router.md`.
   - `cloud-native`: use Devin's durable primitives. `devin_reminder_manage` fires this session on an RRULE with `COUNT` or `UNTIL`, `git_take_over_pr` wakes on PR comments, CI changes, and pushes, `git_pr_checks` waits inside the turn, and `devin_automation_manage` runs durable scheduled or event-triggered automation.
   - `local-full`: default durable mechanism is a launchd heartbeat installed with `scripts/local_schedule.py install --resume <session-id> --interval <seconds>`, waking this session headlessly while the Mac is awake. Probe first: if CLI auth is absent, degrade to session-scoped operation — the loop runs while this session is open, with no durability claims, and the one-time `devin auth login` activation is offered once as the upgrade. Never block the run on missing CLI auth. Lid-closed sleep stops everything either way; say so when arming.
   - `blocked`: only for lid-closed execution, which no local mechanism can provide.
3. Match the wake mechanism to the event. In `cloud-native` an event to watch gets the cloud takeover/notification path or a watcher cloud child with a long reminder heartbeat as fallback. In `local-full` an event to watch (a PR, a CI run, a deploy) gets a launchd watcher job whose headless session polls with `gh` or the service's CLI; size the interval to when the result is worth re-checking. Remove each launchd job once its job is done (`scripts/local_schedule.py remove`). Pick each worker's cost for the job per the Subagents section.
4. Each iteration makes the smallest change the evidence justifies, verifies it against the predicate, commits if it advanced, and discards changes that did not help. Belt-and-suspenders that "might help" gets reverted, not left to ride. Sequence the work via the **sequence-verifiable-units** principle skill.
5. Mid-run discoveries that support the goal are yours. Address broken skills, related bugs, flaky verifiers, review noise, tooling failures, orphaned follow-ups, and fixable drift yourself via poteto-mode. Put out-of-band fixes in their own PR. Do not park reversible work for the human or use the structured question tool. Surface only irreversible actions, genuine product or preference calls no experiment can settle, or a real dead end. Keep the predicate as the main drive, and return to it after each side fix.
6. Checkpoint every iteration via the **show-me-your-work** skill, one row for what changed and whether the predicate moved.
7. Stop when the predicate is met. A plateau is not a stop, so keep going and pivot your approach to push past it. Surface a genuine dead end rather than spinning, and never relax the predicate to declare victory.

**Reply:** the lane, durability boundary, exit condition, iterations run, what landed, what was discarded, and final predicate state.
