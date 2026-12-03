### Cloud free workers

**You own the briefs and the drain. The human owns the start click — that boundary is the compliance, not a courtesy.**

Free-mode cloud sessions (the "Free (powered by SWE-2)" picker entry) spend zero plan quota but cannot be started by any script: the server rejects API, CLI, and pty-driven starts, and every session those paths produce is a paid one regardless of what the picker shows. Only a human in the webapp, Desktop, Slack, Teams, or mobile app can start one. Automation's half is preparing briefs a paste can carry, draining results over the v3 API (which works on sessions of any origin), and feeding follow-ups through `scripts/cloud_session.py send`.

Use this when fan-out work fits public-repo or independent text artifacts, zero quota matters more than convenience, and the user is present to click start. Otherwise a paid-mode swarm or `local-full` subagents cost less coordination than they cost quota.

1. **Prepare N briefs, N ≤ the plan's free concurrency cap (Pro 2, Max 4).** Each stands alone like any worker brief, plus two extras: it opens with `WORKER <nonce>:` on the first line so the session's auto-title carries the nonce, and it ends with the report-back contract — the worker's final message is the structured result. Template below.
2. **Hand the user the batch.** They start one free session per brief in the webapp or Desktop, picking Free (powered by SWE-2), and paste one brief each. Never automate the start click or drive the picker — the human start is the only compliant path, and a scripted start burns paid quota instead.
3. **Find the workers.** `scripts/cloud_session.py list` and match sessions by the nonce in their titles; record each session id. The user can also paste session URLs back — the trailing id is all drain needs.
4. **Drain.** `scripts/cloud_session.py drain <session_id>` polls until the session suspends or exits, then prints the final assistant message(s) — the result contract. A session that idles mid-task can suspend before finishing: `timed_out: true`, a running `status`, or a missing `RESULT:` block means the verdict is absent, not failed, and `truncated: true` on the event means the tail was cut at 4000 chars — nudge it with `scripts/cloud_session.py send <session_id> <text>` (free sessions pass its mode gate unflagged), asking for a condensed resend if truncated, or record a gap.
5. **Synthesize.** Apply the swarm aggregation contract: every brief gets a verdict, dropouts are named, raw transcripts are never pasted.

Brief template:

```text
WORKER <nonce>: <one-line goal>
Repo: <public clone URL or pushed branch>. Do not push to main; open a PR or report text.
Task: <fully self-contained scope — a cloud worker cannot see local uncommitted state>
Verify: <a check the worker can run and pass/fail>
Finish with a final message shaped exactly (the event stream truncates
message text at 4000 chars — keep the whole report under the cap):
RESULT: PASS|ISSUES|BLOCKED
<summary lines with evidence>
```

Constraints: secrets never go in briefs — cloud workers get a fresh VM with no local credentials and nothing the brief does not carry. Point them at pushed branches and public state only. There is no `notify_on_response` or `run_workflow` on this substrate — in `local-full` terms the drain poll is the whole coordination, so keep N small and tasks independent.

**Reply:** the briefs handed off, the session ids matched to nonces, each worker's verdict with evidence, and any suspensions or gaps.
