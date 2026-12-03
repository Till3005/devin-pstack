# Devin harness notes

pstack was written for Cursor. devin-pstack keeps the user-facing skill names but routes execution through the capabilities that exist in the current Devin surface. Read this file once, then use the execution router for detailed lane rules: `skills/poteto-mode/references/execution-router.md`.

## Cloud tool verification

The cloud-lane tool names referenced by skills (`devin_session_create`, `devin_session_search`, `devin_session_interact`, `devin_session_events`, `devin_reminder_manage`, `devin_automation_manage`) were verified against the official Devin MCP documentation (docs.devin.ai/work-with-devin/devin-mcp, 2026-12-01), then verified live inside a cloud session on 2026-12-03 (`8714671f4a44403cb987cf5de1faccd0`; full 121-tool catalog in [cloud-tool-surface.md](./cloud-tool-surface.md)). The reminder semantics the playbooks use — RRULE with mandatory `UNTIL`, `COUNT=1` for one-shot — match the documented API, and a one-shot reminder was observed waking the session ~1 minute after schedule. `run_workflow` was executed for real in the round-2 probe (session `a487374b`): a one-agent workflow spawned a lite child session and round-tripped a sentinel through structured output. Full parameter and script shapes are in [cloud-tool-surface.md](./cloud-tool-surface.md). One environment gotcha measured there: the workflow shim's `_bootstrap.py` requires `python3` to resolve to ≥3.10 (`int | None` syntax) — a session box whose `python3` is macOS system 3.9 crashes the shim before the script runs. The MCP also exposes a `wait` primitive that blocks until child sessions finish in one call; cloud playbooks currently pace coordination with reminder heartbeats, which is correct but conservative — adopting the wait primitive is a noted enhancement, pending cloud-session behavioral verification.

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
- Free cloud sessions exist but are interactive-only (verified 2026-12-03). The interactive picker — `devin --cloud` then `/model` before the first message, or the agent selector in Desktop/webapp — lists `Fusion (default)`, `Ultra`, `Normal`, `Lite`, `SWE-2.1`, `SWE-2 Flash`, and `Gemini 4 Neon`. The SWE-2.x entries are marked "Research preview" and are the "Free (powered by SWE-2)" path: Pro gets 2 concurrent, Max 4 concurrent sessions at no cost. The v3 API cannot create them — `swe-2-1`, `swe-2-flash`, and `free` all 422, and the schema's `swe-2-medium`/`swe-2-high`/`swe-2-max` are paid tiers (rejected "not available for this user" on the probed account). The enum diverges the other way too: `fast`/`fast-ultra` exist in the API enum but not in the picker, and the picker's named entries (SWE-2.1, SWE-2 Flash, Gemini 4 Neon) exist nowhere in the API schema. The API enum is stale relative to the product picker, and the only zero-cost automation path known today is tty-driving the interactive CLI picker to a SWE-2.x entry before the first message. `scripts/cloud_free_session.py` below automates exactly that.
- Read endpoints: `GET /v3/organizations/{org}/sessions?first=N` (list, under `items`), `GET .../sessions/{id}` (detail: `devin_mode`, `status`, `acus_consumed`, parent/child ids), `GET .../sessions/{id}/messages?first=N` (transcript events, under `items`). Pagination is `first` (page size, max 200, default 100) plus `after=<end_cursor>` — `limit` is not a parameter and is silently ignored (an earlier revision of this doc named it; `scripts/cloud_session.py` was fixed 2026-12-03). Envelope: `{items, end_cursor, has_next_page, total?}`.
- Cloud sessions run server-side. Killing the local CLI relay does not stop them; an idle session suspends rather than dies.

`scripts/cloud_session.py` wraps this plane — `create --prompt|--prompt-file --mode MODE --confirm-paid [--title]`, `status <id>`, `messages <id>`, `list`. It is the local lane's lever for creating or inspecting a cloud session. A session spawned through it is fire-and-poll: no `notify_on_response`, no `run_workflow`, so drain it by polling `status`/`messages`. Never print the token; the script never does.

The two cloud levers are complementary: `cloud_session.py` speaks the v3 API and can only create paid-mode sessions; `scripts/cloud_free_session.py` creates the free-mode sessions the API cannot, by spawning `devin --cloud` under a pty and driving the model selection that is normally interactive-only (verified end-to-end 2026-12, devin 3000.16.11). Usage: `cloud_free_session.py run --model "SWE-2 Flash"|"SWE-2.1" --prompt TEXT|--prompt-file F [--timeout N] [--dry-run]`; only SWE-2.x names are accepted — the picker's Gemini 4 Neon entry is not a free-mode capability and is rejected like the paid modes.

Both levers gate on explicit user approval, because silent quota burn is the failure mode this layer exists to stop. `create` refuses without `--confirm-paid` and a user-chosen `--mode`; the free lever refuses without an explicit `--model`. Free mode costs concurrent slots (Pro 2, Max 4) but zero quota — even so, the agent invoking either script must already have the user's approval and their model choice. The scripts enforce the flags and check nothing else; the approval itself is the workflow layer's contract. Measured mechanics the free lever encodes:

- The TUI refuses to draw until the terminal answers its queries — the driver must reply to `ESC[6n`, `ESC[?u`, and `ESC[c`, or the REPL sits silent forever.
- `/model` takes the capability's full display name verbatim (`/model SWE-2 Flash Medium (Preview)`), which is strictly more reliable than arrow-driving the picker; the picker order `Fusion → Ultra → Normal → Lite → SWE-2.1 → SWE-2 Flash → Gemini 4 Neon` remains as a fallback for older CLIs. Bad names fail loud with `✗ Unknown capability`.
- A wrong-model session burns real quota, so the prompt is sent only after `✓ Capability set to <name>` is observed and no `Could not change the devin_version` error follows it — that RPC failure was observed once and unwinds the selection. The footer also repaints to `Cloud · <capability>` once work starts.
- Completion is heuristic: the TUI emits `OSC 7501` state changes (`state=working`, then `state=idle`), so the run ends on idle-after-working, or on output quiet for `--quiet-secs` (the thinking spinner redraws constantly, so quiet output means the turn ended). `cloud_session.py list`/`status` on the created session is the authoritative check; free-mode sessions read back `devin_mode: null`, which is itself the signature that no paid mode was billed.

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
| Open or update a PR | `gh` or git tools | `gh` — full parity |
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
