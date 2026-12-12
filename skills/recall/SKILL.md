---
name: recall
description: "Reconstruct your recent working context from your own chat history, live state, and the shared record (user reports, prior fixes, incidents), then hand back a tight current-state brief. Use for 'recall my work on X', 'catch me up', 'what have I been working on', 'where did I leave off', before starting or resuming work."
---

# Recall

**Before you start or resume work, rebuild the user's recent working context and hand back a tight capsule of where things stand now and what to do next.**

Keep it tight and on-topic. Read only what the in-scope threads need, then stop.

Your context lives in two records. Your own chat history holds what you did and decided. The shared record holds what happened around the same code under other names: user reports, shipped and reverted fixes, errors still firing in prod. That second record lives in source control, the issue tracker, chat and issue channels, long-form docs, and error tracking.

## 1. Classify, then route

One specific prior chat to resume is the `session-pickup` playbook, not this skill. Turning habits into a durable skill is `automate-me`. A human-readable summary of your work is a different task. Recall loads working context across recent chats before acting. If the user already gave a full state capsule with paths, branch, and the change, use it and skip the mining.

## 2. Lock scope

Pin the window, the topic if named, and the workspace. "Recent" is a real range, default the last 7 days. Default the workspace to the active one. State the scope back. Never read another project's transcripts without being asked. Never quietly turn "all" into "recent N".

## 3. Choose history lanes

Read the execution router at `../poteto-mode/references/execution-router.md`. Recall can use two history sources:

- **Local Desktop history.** Use the read-only adapter at `scripts/local_sessions.py`. It reads `~/.local/share/devin/cli/sessions.db` or the platform equivalent, probes the schema, filters to the requested workspace and time window, and never writes to the database. Parent-folder sessions are excluded unless the caller explicitly passes `--include-parent-workspaces`; cross-project history requires `--all-workspaces`. `list` enumerates recent sessions without a query term; `search` finds them by content. For a session worth reopening, `get` returns the main-chain transcript and `events` returns the typed tool-call timeline (inputs, outputs, diff sizes, exit codes, timing); `files` aggregates every file read and edited, `commands` lists shell commands with exit codes, and `subagents` resolves the session's subagent structure.
- **Cloud history.** Cloud search runs only in a `cloud-native` session: direct `devin_session_search`, `devin_session_interact`, and `devin_session_events`. A local session cannot search cloud history, but it can read a known cloud session through `scripts/cloud_session.py` — `status`, `messages`, and `drain` work on sessions of any origin, the ad-hoc read path the execution router sanctions.

Treat the local database schema as private and unstable. If the adapter returns anything other than `schema-probed`, fall back to `devin list --format json` when the CLI is authenticated (command shape UNPROVEN), plus user-supplied exports. Mark event-level local evidence unavailable.

## 4. Mine the in-scope history

Start with local history when running in Devin Desktop:

```bash
python3 scripts/local_sessions.py search \
  --query "<topic keywords>" \
  --days <window> \
  --workspace "$PWD" \
  --limit 10
```

Use several short queries when the topic has synonyms, file names, PR names, or product names. Do not use `--all-workspaces` unless the user explicitly asked for cross-project recall.

An empty result is not yet a finding. Sessions that ran from a parent folder of the workspace are excluded by default, so rerun the search with `--include-parent-workspaces` before concluding there is no history.

When a cloud lane is available, also search cloud history for the same window and workspace. Label every result by source: `local` or `cloud`. Merge duplicates when a session appears in both.

For one or two candidate chats, read them directly. For more, fan out across slices using the lane selected by the execution router. Each mining worker reads only its assigned sessions, skips the current session plus obvious noise, and returns one block per chat: topic, the user's goal, decisions, open threads, struggles and corrections, and artifacts, each citing the session id. Raw transcripts stay in workers. The main thread gets only findings. Pick worker cost per the Subagents section of **poteto-mode**.

Mining a session means its events, not just its words. For each in-scope session, `scripts/local_sessions.py events --session-id <id>` yields the ordered tool-call timeline — what ran, in what order, and what came back — while `files` and `commands --failed-only` name the concrete artifacts touched and the commands that broke. That is the difference between "the session discussed X" and "the session ran `pytest -x`, it failed twice, and it edited these three files". Prefer event evidence over message claims whenever `tool_evidence_status` is `available`.

## 5. Sweep the shared record

Whenever the topic names a feature, file, subsystem, area, or bug, sweep the shared record. This is the default, not a judgment call, and "my work on X" does not exempt it.

Spawn one investigator per available source, in parallel with history mining when possible. Ask each: what is the current state, what has been tried and did not hold, and what are users still reporting. Null results are findings. Skip an unavailable source and say so. Skip this step only for pure activity recall with no named target.

## 6. Verify against live state

Take the PRs, branches, tickets, and incidents that mining surfaced and check them with local `git` and `gh` when available. In cloud lanes, cloud PR and review tools may add live state that local `gh` cannot. When the answer hinges on what an agent actually did, read the detailed event stream through the same lane that owns the session, not a summary.

## 7. Write the brief

Lead with the capsule, then thread status, then problems, then the next move. Deeper detail goes below or gets cut.

- **Capsule.** At most 5 bullets. What this work is and where it stands overall.
- **Threads.** One line each, prefixed with exactly one status tag: `[merged #N]`, `[open PR #N]`, `[in flight <branch>]`, `[verified, uncommitted]`, `[reverted #N]`, or `[planned, not started]`. A thread with no tag is not done yet, so tag it.
- **Problems.** At most 5 recurring problems. Include symptoms users keep reporting and any fix that shipped and was reverted.
- **Next move.** The single most useful next action, concrete.

An adjacent feature or ticket stays out unless it blocks this one. When the capsule and thread lines outgrow a screen, cut detail before cutting threads. Write through the **unslop** skill. Cite local findings by local session id, cloud findings by cloud session id, and shared-record findings by source. Sanitize private context before any public output.

**Reply:** the brief, to the contract above.
