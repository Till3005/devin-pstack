# Devin harness notes

pstack was written for Cursor. devin-pstack keeps the user-facing skill names but routes execution through the capabilities that exist in the current Devin surface. Read this file once, then use the execution router for detailed lane rules: `skills/poteto-mode/references/execution-router.md`.

## Cloud tool verification

The cloud-lane tool names referenced by skills (`devin_session_create`, `devin_session_search`, `devin_session_interact`, `devin_session_events`, `devin_reminder_manage`, `devin_automation_manage`) were verified against the official Devin MCP documentation (docs.devin.ai/work-with-devin/devin-mcp, 2026-12-01), then verified live inside a cloud session on 2026-12-03 (`8714671f4a44403cb987cf5de1faccd0`; full 121-tool catalog in [cloud-tool-surface.md](./cloud-tool-surface.md)). The reminder semantics the playbooks use — RRULE with mandatory `UNTIL`, `COUNT=1` for one-shot — match the documented API, and a one-shot reminder was observed waking the session ~1 minute after schedule. `run_workflow` was executed for real in the round-2 probe (session `a487374b`): a one-agent workflow spawned a lite child session and round-tripped a sentinel through structured output. Full parameter and script shapes are in [cloud-tool-surface.md](./cloud-tool-surface.md). One environment gotcha measured there: the workflow shim's `_bootstrap.py` requires `python3` to resolve to ≥3.10 (`int | None` syntax) — a session box whose `python3` is macOS system 3.9 crashes the shim before the script runs. The MCP also exposes a `wait` primitive that blocks until child sessions finish in one call; cloud playbooks currently pace coordination with reminder heartbeats, which is correct but conservative — adopting the wait primitive is a noted enhancement, pending cloud-session behavioral verification.

Round 4 of the same verification arc (free-for-teams session `08043ad6`) closed the mutating-git gap against the disposable private repo `Till3005/pstack-probe-sandbox` — `git_create_pr`, `git_comment_on_pr`, `git_take_over_pr`, `git_stack`, `git_pr_events`, and `git_close_pr` all exercised end to end; verbatim schemas live in [cloud-tool-surface.md](./cloud-tool-surface.md). Two durable environment facts measured there: `gh` inside a cloud session is unauthenticated (`To get started with GitHub CLI, please run: gh auth login` / `populate the GH_TOKEN environment variable`), so the `git_*` tools are the sole git control plane in cloud; and `git_explain_repo_access` requires an account ID.

Round 5 (same session) swept the 29 never-probed tools — verdicts in [verification-matrix.md](./verification-matrix.md). Two facts change how orchestration should be designed. First, `devin_session_interact` is a session-internal control plane: its schema takes `action: get|message|sleep|terminate|archive|unarchive|get_messages|get_attachments|set_tags|rename|forward_to_slack` with `session_id: str|list`, so any cloud session can read, message, and control other sessions without the REST API — cloud-side orchestration can live inside a free session. Second, cloud sessions have a permission-pending boundary: `devin_shared_file_manage` `subscribe`/`delete` returned `Permission requested... This action has NOT happened yet` — mutations of that class stall on an interactive grant, so unattended probes must treat them as non-completing.

Round 6–7 (same session, still zero-quota) made `devin_session_interact` behavioral. `get` on self returns full fields including the `pull_requests` list; `get_messages` paginates by cursor; `message` sends verified end to end — none carried mode/billing restriction text. Cross-session wake is real and fast: a `message` to a parked `free-for-teams` sibling woke it, the sibling executed, and its reply arrived in ~15 seconds. The harvest caveat: that reply routed to the sender session as a live event and was never recorded in the sibling's own transcript (confirmed absent via both REST `messages` and interact `get_messages`), and `waiting_for_user` cannot distinguish answered-correctly from parked — interact replies are an ephemeral sender-side channel, so durable harvest needs worker-posted transcript messages plus content verification, never status alone. Negative control: a bogus session id returns a clean `HTTP 403 Forbidden` surfaced as an MCP tool error. Mutating-action schemas captured without invocation: `terminate(archive_on_terminate?)`, `sleep`, `archive`/`unarchive(mark_done?)`, `rename(title)`, `set_tags` (full replacement), `forward_to_slack(request_id, channel?, thread_ts?)`, `message(message|forward_user_message_ids, attachment_urls?, notify_on_response?)` — of these only `message` was exercised, for plain sends.

## Execution lanes

| Lane | Where it runs | What it means |
| --- | --- | --- |
| `cloud-native` | Inside a Devin Cloud session | Direct cloud orchestration tools are available. Behavior is unchanged from a cloud session. |
| `local-full` | Devin Desktop or CLI locally | Everything runs locally: fan-out, durability, PR loops, isolation, automations, recall. No cloud dependency. |
| `blocked` | Any surface | Physical impossibility or a cloud-resident resource. The skill stops before side effects and names the unlock. |

There is no lane that proxies cloud control from a local session. Local sessions never depend on cloud access. The v3 sessions API below is an opt-in control plane a local session can call explicitly; it does not change which lane owns the work.

## Cloud control plane (v3 API)

Measured facts, verified 2026-12-03 against the live API:

- `devin --cloud -p --model X` silently ignores `--model`: a session created that way reads back `devin_mode: fusion`. The CLI offers no mode control for cloud sessions.
- The real control plane is `POST https://api.devin.ai/v3/organizations/{org_id}/sessions` with a JSON body `{"prompt": ..., "devin_mode": "lite"}`. Auth is the personal token on the `windsurf_api_key` line of `~/.local/share/devin/credentials.toml` (Bearer); the org id is `devin.org_id` in `~/.config/devin/config.json`.
- `acus_consumed` is not a cost meter on self-serve plans. Self-serve accounts (Free/Pro/Max/Teams) do not meter in ACU — ACU is the enterprise unit; self-serve consumes plan quota (Pro daily+weekly, Max weekly) then on-demand credits. A `lite` session reading `acus_consumed: 0.0` therefore proves nothing about cost, and an earlier revision of this doc wrongly cited that reading as "free". Lite is the cheapest API-selectable `devin_mode`, and like every API-created session it draws real quota. `create` therefore has no default mode: it requires an explicit `--mode` the user chose and a `--confirm-paid` flag attesting the user approved the spend, and refuses to run without both.
- Free cloud sessions exist but are human-started only (verified 2026-12-03). The "Free (powered by SWE-2)" entry in the webapp/Desktop agent picker — Pro gets 2 concurrent, Max 4 concurrent sessions at zero quota — can be opened only by a human there or from Slack/Teams/mobile. Every automated start path is server-rejected: the v3 API 422s the free names (`swe-2-1`, `swe-2-flash`, `free` all fail), `devin --cloud -p` cannot express it, and pty-driving the interactive CLI picker's SWE-2.x entries produces PAID preview sessions, not free ones — a session made that way reads back `selected_devin_mode: swe-2-flash-medium`, while a genuinely free session reads `free-for-teams` (`devin_mode: null` on both, so that field alone proves nothing). The picker lists `Fusion (default)`, `Ultra`, `Normal`, `Lite`, `SWE-2.1`, `SWE-2 Flash`, and `Gemini 4 Neon`; its named entries exist nowhere in the API schema, while `fast`/`fast-ultra` exist in the API enum but not the picker, and the schema's `swe-2-medium`/`swe-2-high`/`swe-2-max` are paid tiers rejected "not available for this user" on the probed account — the enum is stale relative to the product picker. Human-started sessions remain fully readable over the v3 API, which is what makes the zero-quota pattern below workable.
- Read endpoints: `GET /v3/organizations/{org}/sessions?first=N` (list, under `items`), `GET .../sessions/{id}` (detail: `devin_mode`, `status`, `acus_consumed`, parent/child ids), `GET .../sessions/{id}/messages?first=N` (transcript events, under `items`). Pagination is `first` (page size, max 200, default 100) plus `after=<end_cursor>` — `limit` is not a parameter and is silently ignored (an earlier revision of this doc named it; `scripts/cloud_session.py` was fixed 2026-12-03). Envelope: `{items, end_cursor, has_next_page, total?}`. Reads page from the head (oldest events first): `cloud_session.py messages --limit N` returns the N oldest events; `messages --tail` walks the cursor to the end of the transcript and keeps the newest `--limit` events.
- The event stream caps message text at exactly 4000 chars (verified 2026-12-03): a longer assistant message arrives with `truncated: true` and its tail silently cut. Brief authors must budget structured final reports under 4000 chars or split them across messages — a drained RESULT block can lose its evidence section to the cap. Re-validated in round 4: a report budgeted under the cap landed complete at 3631 chars, `truncated: false`.
- One write endpoint complements them: `POST .../sessions/{id}/messages` with body `{"message": "<text>"}` injects a user-source message into an existing session (verified live 2026-12-03: HTTP 200, response is the session object). Injecting creates nothing, but it wakes the target into working — free for `free-for-teams` sessions, quota-spending for any other `selected_devin_mode`.
- Cloud sessions run server-side. Killing the local CLI relay does not stop them; an idle session suspends rather than dies.

`scripts/cloud_session.py` wraps this plane — `create --prompt|--prompt-file --mode MODE --confirm-paid [--title]`, `status <id>`, `messages <id> [--tail]`, `list`, `discover <nonce>`, `drain <id>`, `send <id> <text>|--file <f> [--confirm-paid]`. It is the local lane's lever for creating, inspecting, or feeding a cloud session. `send` fetches the session first: `free-for-teams` targets pass ungated, any other `selected_devin_mode` (or an absent one) exits 2 without `--confirm-paid`, because the message wakes the session into paid work. A session spawned through it is fire-and-poll: no `notify_on_response`, no `run_workflow`, so `drain` is the read-back lever — it polls `status` until the session settles (or `--timeout`), then prints the session's final assistant message(s). The read endpoints work on sessions of any origin, including human-started free ones. Never print the token; the script never does.

The zero-quota path is not a script at all: only a human can open a free session, so the pattern splits at the start. The user opens N free sessions in the webapp/Desktop picker (N ≤ plan cap, Pro 2 / Max 4) and pastes prepared briefs; automation then works the read API plus `send` — `cloud_session.py drain <id>` polls to settlement and returns the final assistant message(s), `list` matches workers by a nonce in the session title, and `send <id> <text>` injects follow-ups or nudges (free sessions pass its mode gate unflagged). The `cloud-free-workers` playbook (`skills/poteto-mode/playbooks/cloud-free-workers.md`) owns the operational contract; never automate the start click — the human start is the compliance boundary, and a scripted start is a paid session.

`scripts/cloud_pty_session.py` is not a free lever (renamed from `cloud_free_session.py`, which carried the false claim in its name; corrected 2026-12-03 — an earlier revision of this doc claimed free too). It drives the interactive `devin --cloud` picker under a pty, but the sessions it produces read back `selected_devin_mode: swe-2-*` — paid preview tiers, not `free-for-teams`. Its only honest use is as a paid-mode driver for picker-only models the v3 API cannot create, under the same explicit user approval as any paid session. Usage: `cloud_pty_session.py run --model "SWE-2 Flash"|"SWE-2.1" --prompt TEXT|--prompt-file F [--timeout N] [--dry-run]`; only SWE-2.x names are accepted. Measured mechanics it encodes (still accurate, devin 3000.16.11): the TUI refuses to draw until the driver answers `ESC[6n`, `ESC[?u`, and `ESC[c`; `/model` takes the full display name verbatim (`/model SWE-2 Flash Medium (Preview)`), with the picker order `Fusion → Ultra → Normal → Lite → SWE-2.1 → SWE-2 Flash → Gemini 4 Neon` as fallback; the prompt is sent only after `✓ Capability set to <name>` with no `Could not change the devin_version` unwind, because a wrong-model session burns real quota; completion rides the TUI's `OSC 7501` working→idle transitions with a `--quiet-secs` fallback, and `cloud_session.py status`/`drain` is the authoritative check.

Approval gating is layered honestly: `create` refuses without `--confirm-paid` and a user-chosen `--mode`; `cloud_pty_session.py` refuses without an explicit `--model`; and the human-started free path needs no script gate because the human's click is the approval. The scripts enforce the flags and check nothing else; approval remains the workflow layer's contract.

## Install

For normal use, tell Devin:

```text
install the plugin from github.com/Till3005/devin-pstack
```

For local authoring, clone the repository and run:

```bash
devin plugins install --local /path/to/devin-pstack
```

A local folder install is linked, so edits apply to the next session. Managing plugins through the CLI requires the CLI to be signed in; installing through the Desktop app does not.

The plugin carries both manifests:

- `.devin-plugin/plugin.json` for Devin's native plugin format.
- root `plugin.json` for Agent Plugins compatibility.

The validator fails when shared fields drift.

## Spawning delegates

| Cursor | Devin Cloud | Devin Desktop local |
| --- | --- | --- |
| Task subagent / `poteto-agent` | Cloud child session | `run_subagent` with the plugin delegate profile (bare or namespaced per install) or a configured local profile |
| Cloud subagent | Native cloud child session | Not applicable locally; local subagents fill the role |
| Same-machine helper | Not the default | `run_subagent` foreground or background |

Local background subagents cannot request new permission. Use foreground for writers unless permissions were preflighted. Every writer gets its own git worktree or private output directory.

## Isolation ladder (local)

1. **Git worktree** — default for every writer. Zero extra dependencies.
2. **Seatbelt sandbox** — `--sandbox` on headless CLI workers, macOS-only process isolation.
3. **Docker container** — when the task needs dependency, port, or filesystem isolation, or a Linux environment. Probe `docker info` first; degrade gracefully when absent.

## Modes and models

Cloud agent modes and local model ids are different domains.

| Cursor | Cloud lane | Desktop local lane |
| --- | --- | --- |
| `model:` slug or effort name | `devin_mode`: `ultra`, `fusion`, `normal`, `fast`, `fast-ultra`, `lite`, `swe-2-medium`, `swe-2-high`, `swe-2-max` | Custom subagent profile `model` (a real `devin models` slug), or default subagent model |
| Role mapping | `cloud_modes` in `~/.devin/rules/pstack-models.md` | `local_profiles` in the same rule |

`run_subagent` takes a profile, not `devin_mode`. `/setup-pstack` writes the two sections separately. The `swe-2-*` modes are schema-valid but not enabled for every account; the server's rejection text is the authoritative mode list (verified 2026-12-03).

## Memory and recall

| Cursor | Cloud lane | Desktop local |
| --- | --- | --- |
| Transcript globbing | Cloud session search, messages, and events | Read-only local session database adapter |
| Session resume | Cloud session details and events | `scripts/local_sessions.py get` after schema probing |
| Cross-session habit mining | Cloud session search/events | Local session search, workspace-scoped |

The local adapter opens `~/.local/share/devin/cli/sessions.db` read-only, filters to the requested workspace and time window, and treats the schema as unstable internal data. It never writes to the database.

## PR and verification loops

| Need | Cloud lane | Local lane |
| --- | --- | --- |
| Open or update a PR | `git_*` tools — `gh` is unauthenticated in cloud sessions | `gh` — full parity |
| Interactive PR status | `git_pr_checks` and friends | `gh` polling during the open turn |
| Unattended PR watching | Live takeover notifications | launchd watcher resuming the session headlessly; degrades to in-session loop without CLI auth |
| Review triage | Devin Review | `gh api` review comments + local triage |
| Cross-platform verification | Cloud platform lanes | macOS native + Linux in Docker; Windows is a stated coverage gap |

## Durable work and automations

Cloud sessions use `devin_reminder_manage` and `devin_automation_manage` as before. Local sessions use the launchd durability layer: `scripts/local_schedule.py` installs jobs that run `caffeinate devin -r <session> -p` headlessly. Two physical limits are honest and permanent: a sleeping or powered-off Mac runs nothing, and CLI auth is a one-time activation step without which unattended modes degrade to session-scoped operation.

## Where Devin Cloud still exceeds local Desktop

- Lid-closed and powered-off durability. This is a hardware fact, not a feature gap.
- Windows platform verification from a Mac.
- Outpost pools and very large fan-out beyond one machine's resources.
- Dynamic workflows with journal and resume.
- Devin Review as a product (local triage is `gh`-based and functionally equivalent for review comments).

Everything else in the pstack workflow has a local implementation.
