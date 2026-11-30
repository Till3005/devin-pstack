### Autonomous run

**You own the exit condition. Define done, then drive to it without stopping.**

1. State the exit condition as a checkable predicate before the first iteration: tests green, repro fixed, all N PRs merged, pixel-diff zero.
2. Choose the execution lane before choosing the wake mechanism, per `../references/execution-router.md`.
   - `cloud-native`: use Devin's durable primitives. `devin_reminder_manage` fires this session on an RRULE with `COUNT` or `UNTIL`, `git_take_over_pr` wakes on PR comments, CI changes, and pushes, `git_pr_checks` waits inside the turn, and `devin_automation_manage` runs durable scheduled or event-triggered automation.
   - `cloud-via-mcp`: durability belongs to cloud child sessions, schedules, or automations controlled through the connected `devin-cloud` MCP server. The local parent may coordinate, but it is not the durable owner.
   - `local-subagent`: use local workers only while this Desktop session remains open. `/goal` or interactive continuation can keep a local loop moving, but laptop close, app restart, and session end are not cloud durability. Never claim otherwise.
   - `blocked`: if the user asked for unattended or laptop-closed execution and no cloud lane exists, stop before side effects and name the missing cloud lane.
3. Match the wake mechanism to the event. An event to watch gets the cloud takeover/notification path or a watcher cloud child with a long reminder heartbeat as fallback. No event gets a fixed-interval reminder sized to when the result is worth re-checking. Delete each reminder once its job is done. Pick each worker's cost for the job per the Subagents section.
4. Each iteration makes the smallest change the evidence justifies, verifies it against the predicate, commits if it advanced, and discards changes that did not help. Belt-and-suspenders that "might help" gets reverted, not left to ride. Sequence the work via the **sequence-verifiable-units** principle skill.
5. Mid-run discoveries that support the goal are yours. Address broken skills, related bugs, flaky verifiers, review noise, tooling failures, orphaned follow-ups, and fixable drift yourself via poteto-mode. Put out-of-band fixes in their own PR. Do not park reversible work for the human or use the structured question tool. Surface only irreversible actions, genuine product or preference calls no experiment can settle, or a real dead end. Keep the predicate as the main drive, and return to it after each side fix.
6. Checkpoint every iteration via the **show-me-your-work** skill, one row for what changed and whether the predicate moved.
7. Stop when the predicate is met. A plateau is not a stop, so keep going and pivot your approach to push past it. Surface a genuine dead end rather than spinning, and never relax the predicate to declare victory.

**Reply:** the lane, durability boundary, exit condition, iterations run, what landed, what was discarded, and final predicate state.
