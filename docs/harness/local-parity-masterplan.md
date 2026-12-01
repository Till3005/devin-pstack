# Devin Desktop local parity masterplan

Status: superseded by docs/harness/local-full-revision.md (kept for design history)  
Date: 2026-11-30  
Baseline: `caa1016` on `main`

## Goal

Make devin-pstack feel the same in a Devin Desktop local session as it does in a Devin Cloud session. The user invokes the same skills, gets the same orchestration outcomes, and sees a precise route or blocker when a capability cannot run locally.

Parity means outcome parity, not identical machinery. Cloud sessions use managed Devin sessions. Desktop local uses local subagents for same-machine work and the official Devin MCP server for cloud control. The skill chooses the lane. The user does not need to know which tool name made it happen.

## Non-goals

- A laptop that continues working after it closes. Durable work must move to Devin Cloud.
- Cross-platform verification without cloud sessions or an outpost pool.
- A local reimplementation of Devin Review, managed session wakeups, or automations.
- A broad permission bypass for local background subagents.
- Secret storage in the repository or plugin manifest.

## Measured baseline

The current port is cloud-shaped.

- The repository has 61 core skills, 3 benny skills, and 2 agent profiles.
- 55 files mention cloud or local orchestration terms.
- Measured references include 16 `devin_session_create`, 10 `devin_session_interact`, 9 `devin_session_events`, 6 `devin_session_search`, 12 `devin_automation_manage`, 9 `devin_reminder_manage`, and 9 `git_take_over_pr` mentions.
- Only 3 files mention `run_subagent`.
- There is no `.github/` validation workflow.
- The plugin's custom subagents do load in this Desktop session as `devin-pstack:poteto-agent` and `devin-pstack:comment-sicko`.
- This Desktop session has no MCP server configured. It has `run_subagent`, but none of the cloud session, review, reminder, automation, workflow, or `git_*` orchestration tools.
- The shell inside this Desktop session does not have `devin` on `PATH`. The app-bundled binary exists, but it is not logged in with the same identity as the Desktop session.
- Desktop persists local sessions in `~/.local/share/devin/cli/sessions.db`. The current schema includes `sessions`, `message_nodes`, `message_search`, `tool_call_state`, and `subagent_heads`.

The full decision trail for this plan lives at `.audit/devin-desktop-local-masterplan.tsv` in the workspace that produced the plan.

## Definition of done

The work is done when every statement below is verified on the real artifact.

1. A fresh local install loads the plugin, all skills, and all local subagent profiles in Devin Desktop.
2. `python3 scripts/validate_plugin.py` passes. It validates both plugin manifests, skill frontmatter, internal links, agent frontmatter, MCP declarations, and cloud-reference routing.
3. `python3 scripts/probe_devin_local.py --json` reports the local capability matrix in a stable schema.
4. With no Devin MCP server configured, `/swarm` runs a two-worker local verification task through `run_subagent`, gives each writer its own worktree or output directory, and returns one result table. No worker tries to call an absent cloud tool.
5. With the official Devin MCP server configured, a Desktop local session creates one small cloud child session, reads its result, and inspects its events through the MCP control plane.
6. `/recall` reconstructs context from local Desktop history without cloud access. It cites local session ids and marks the local database adapter as schema-probed.
7. `/recall` can merge local and cloud history when the MCP server is connected.
8. `/setup-pstack` writes separate cloud-mode and local-model mappings. It never writes a cloud mode or local model that detection did not find or the user did not confirm.
9. Background fan-out fails closed when permissions are missing. The failure tells the user which permission or foreground resume step unlocks it.
10. `/poteto-mode` routes fan-out, memory, PR, and durable-work behavior through one execution router. Skill files no longer duplicate conflicting cloud instructions.
11. `fleet`, unattended `autopilot`, durable reminders, and benny automations require a cloud lane. Without one they stop before acting and name the missing lane.
12. `babysit` and `shipping` have a documented local interactive path through `gh` and a cloud path for live takeover, unattended operation, and Devin Review triage.
13. A real Devin Desktop smoke test proves `/poteto-mode`, `/setup-pstack`, `/swarm`, and `/recall` after installation.
14. A cloud-session regression test proves the original cloud-native path still works.
15. README and the harness docs match the measured support matrix. They do not claim parity where the route is degraded or blocked.

## Capability model

The central data shape is the runtime capability matrix. One probe builds it, one router consumes it, and every skill reads the router result instead of guessing.

```yaml
surface: cloud | desktop-local | cli-local | unknown
control_plane:
  devin_mcp: connected | configured-unauthenticated | absent | forbidden
  oauth_probe: untested | supported | unavailable
local_execution:
  subagents: enabled | disabled | unknown
  write_permissions: background-ready | foreground-required | unknown
  isolation: worktree-available | output-only | unavailable
memory:
  local_sessions_db: present | missing | schema-unknown | unreadable
  cloud_session_search: available | unavailable
durability:
  unattended_execution: cloud-durable | open-session-only | unavailable
models:
  cloud_modes: [normal, fast, fusion, lite, ultra, fast-ultra]
  local_models: []
execution_lanes:
  preferred: cloud-native | cloud-via-mcp | local-subagent | blocked
```

### Execution lanes

| Lane | Where it runs | Use it for | Hard limits |
| --- | --- | --- | --- |
| `cloud-native` | Inside a cloud session | Existing behavior | Not available to a local session directly |
| `cloud-via-mcp` | Desktop local coordinator controlling cloud sessions | VM isolation, durable work, cross-platform lanes, cloud history, automations, Devin Review | Needs a connected official Devin MCP server |
| `local-subagent` | Desktop local session | Same-machine exploration, edits, verification, UI control, fast low-cost fan-out | Shares the machine, permission constrained, no cross-platform matrix, no laptop-closed durability |
| `blocked` | No suitable lane | Anything whose safety or durability contract cannot be met | Stop before side effects and name the missing lane |

### Support matrix

| Capability | Cloud native | Desktop with Devin MCP | Desktop without Devin MCP |
| --- | --- | --- | --- |
| Spawn independent workers | Managed child sessions | Cloud child sessions or local subagents | Local subagents |
| True VM isolation | Yes | Yes, for cloud children | No. Use worktrees and output directories |
| Parallel fan-out | Yes | Yes | Yes, when permissions allow it |
| Worker resume | Yes | Yes, for cloud children | Limited foreground resume |
| Inspect worker events | Yes | Yes, for cloud sessions | Local session database, schema-probed |
| Cross-platform fleet | Yes | Yes | No |
| Cloud agent modes | Yes | Yes, for cloud children | No. Use local model profiles |
| Durable reminders | Yes | Cloud schedules or cloud child sessions | No |
| Automations | Yes | Yes | No |
| Devin Review triage | Yes | Yes | No. Use manual `gh` review triage |
| PR live takeover | Yes | Cloud lane only | No. Poll with `gh` during the open turn |
| Session search | Yes | Cloud session search | Local session database plus `devin list` |
| Local Desktop UI control | No, except through Local Hands | Yes | Yes |

## Architecture

### 1. One execution router

Add `skills/poteto-mode/references/execution-router.md` as the only place that defines lane selection. Add a machine-readable twin at `skills/poteto-mode/references/execution-router.yaml` when prose is not enough.

Every orchestration skill routes through it:

- `poteto-mode`
- `swarm`
- `arena`
- `interrogate`
- `how`
- `no-comments`
- `shipping`
- `babysit`
- `autopilot-full`
- `autopilot-stack`
- `autonomous-run`
- `fleet`

The router owns these decisions:

1. Choose `cloud-native` when already inside a cloud session.
2. Choose `cloud-via-mcp` when the task needs cloud durability, VM isolation, cloud history, automations, Devin Review, or a platform matrix and the official Devin MCP server is connected.
3. Choose `local-subagent` when the task is same-machine work and local subagents can meet the contract.
4. Choose `blocked` before side effects when no lane meets the contract.
5. Record the lane and reason in the decision trail for long-running work.

### 2. Official Devin MCP as the cloud control plane

Use the official server at `https://mcp.devin.ai/mcp` for cloud control from Desktop local sessions. It provides session creation, session interaction, events, search, schedules, automations, and Devin Review management.

Add an optional plugin MCP declaration in `.mcp.json`:

```json
{
  "mcpServers": {
    "devin-cloud": {
      "url": "https://mcp.devin.ai/mcp",
      "description": "Optional Devin Cloud control plane for devin-pstack"
    }
  }
}
```

The first implementation spike decides the authentication path:

1. Prefer OAuth if the server's OAuth flow works in Devin Desktop.
2. Otherwise use the plugin Connect sheet with an org-scoped service user key.
3. Use `X-Org-Id` only for personal access tokens and enterprise service user keys.
4. Never write a real key to the repository, plugin manifest, logs, or chat.

Keep a fallback note for `devin --cloud -p` and `devin --cloud -r <id> -p`, but do not build the main design around terminal scraping.

### 3. Local subagent execution fabric

Make the plugin's local subagent contract explicit.

- Correct `agents/poteto-agent.md` and `agents/comment-sicko.md` to the documented custom subagent format.
- Remove unsupported frontmatter fields.
- Add focused local profiles only when they remove a real constraint:
  - `pstack-researcher`, read-only.
  - `pstack-worker`, write-capable.
  - `pstack-verifier`, read and execute.
- Let `setup-pstack` generate user-level role profiles under `~/.config/devin/agents/` when the user chooses per-role local models. Use distinct names so they do not collide with plugin profiles.
- Keep orchestration in the parent session. Do not enable nested fan-out unless a measured workflow needs it.

Local writers never share one checkout. A writer that edits gets one of these:

- A git worktree when the task needs repository writes.
- A private output directory when the artifact is not repository code.
- A read-only brief when neither is needed.

The parent merges or selects the result. Instructions alone are not isolation.

### 4. Local model mapping

Cloud agent modes and Desktop local model ids are different domains. Do not pretend one is the other.

`setup-pstack` writes two sections in `~/.devin/rules/pstack-models.md`:

```yaml
cloud_modes:
  feature, refactoring: ultra
  bug-fix: ultra
  judgment and prose: ultra
  swarm workers: normal
local_models:
  feature, refactoring: opus
  bug-fix: opus
  judgment and prose: opus
  swarm workers: swe
```

The example values are placeholders, not defaults. Detection order:

1. Read the existing rule.
2. Query available local models with `devin models list --format json` when the CLI can authenticate.
3. Prefer stable family aliases such as `opus`, `sonnet`, `gpt`, `codex`, and `swe` when they resolve.
4. Ask the user when detection cannot prove availability.
5. Preserve user overrides across reruns.

### 5. Permissions and background execution

Background local subagents cannot prompt for new permission. Unapproved tools are denied. The router must know whether a worker can run in the background before it starts.

`setup-pstack` does not enable Bypass. It offers three explicit choices:

1. Foreground workers. Highest prompting, safest default.
2. Session preflight. The parent runs or requests the small set of commands the workers need before backgrounding them.
3. User-approved permission rules. The user reviews and writes exact `Exec(...)`, `Read(...)`, `Write(...)`, and MCP rules.

A background worker that fails because of permissions is resumed in the foreground once. A second failure is a lane failure, not a pass.

### 6. Local memory adapter

Add `scripts/local_sessions.py` as a read-only adapter over Desktop session history.

Responsibilities:

- Locate `~/.local/share/devin/cli/sessions.db` or the platform equivalent.
- Open SQLite read-only.
- Probe required tables and columns before use.
- Search titles and message text through `message_search` when available.
- Read `message_nodes` for message content.
- Read `tool_call_state` for evidence of tool use.
- Read `subagent_heads` for local subagent lineage.
- Return a stable JSON shape with `schema_status` and `source`.
- Never write to the database.

Use it in `recall`, `session-pickup`, `automate-me`, and the audit pass in `show-me-your-work`. Treat the schema as private and unstable. If probing fails, fall back to `devin list --format json` and user-supplied exports, then mark event-level evidence unavailable.

When Devin MCP is connected, merge cloud and local results. Label each result by source and never read outside the requested workspace or time window.

### 7. PR and durable-work routing

Interactive local PR work can use `gh`. It cannot claim live takeover. Durable or unattended PR work must use cloud lanes.

Routing rules:

- `opening-a-pr`: local `gh` is full parity for opening and updating PRs.
- `babysit`: local `gh` is interactive parity only. Cloud lane is required for live notifications, unattended watching, and Devin Review triage.
- `shipping`: independent verification can run locally for same-platform checks. Cross-platform or unattended verification needs cloud lanes.
- `autonomous-run`: an open Desktop session may loop with `/goal` or Stop-hook style continuation. Laptop-closed durability requires cloud.
- `autopilot-full` and `autopilot-stack`: cloud lane by default because owners must survive sleep and report auditable side effects.
- `fleet`: cloud lane only.
- benny and `make-bot-ui`: cloud lane only.

## Implementation phases

Each phase lands behind its own gate. Do not start the next phase when the current gate is red.

### Phase 0. Probe the two unknowns that decide the design

Build the measurement tools before editing the skills.

Deliverables:

- `scripts/probe_devin_local.py`
- `scripts/probe_devin_mcp.py`
- `scripts/validate_plugin.py`
- `docs/harness/local-cloud-capability-matrix.md`
- A baseline report stored in `.audit/local-parity-baseline.json`

Answer these questions first:

1. Does `https://mcp.devin.ai/mcp` support OAuth in Devin Desktop?
2. Can a plugin-declared MCP server connect locally after the user connects it in Customize?
3. Can `devin --cloud -r <id> -p` steer an existing cloud session non-interactively?
4. Which permissions do background subagents inherit in practice?
5. Which parts of the local session database schema are stable enough to read?

Gate: the probe prints correct results on the current machine, and the unknowns above have measured answers.

### Phase 1. Make the package Devin-native

Deliverables:

- `.devin-plugin/plugin.json`
- root `plugin.json` retained for Agent Plugins compatibility
- `.mcp.json` with the optional `devin-cloud` server
- corrected local agent profiles
- manifest synchronization validation

Decide whether root `plugin.json` remains a compatibility duplicate or becomes a thin documented artifact. The validation script must fail when the two manifests disagree.

Gate: a local folder install loads the plugin and exposes the expected skills and subagent profiles in Desktop.

### Phase 2. Build the execution router and rewrite setup

Deliverables:

- `execution-router.md` and its machine-readable form
- capability probe integration in `setup-pstack`
- separate cloud-mode and local-model configuration
- permission posture detection
- exact blocked-lane messages

Gate: fixture tests cover cloud-native, Desktop with MCP, Desktop without MCP, subagents disabled, missing session database, and forbidden MCP. `/setup-pstack` writes only validated values.

### Phase 3. Adapt fan-out skills

Deliverables:

- rewrite `poteto-mode` Subagents section around lanes
- adapt `swarm`, `arena`, `interrogate`, `how`, and `no-comments`
- add local worktree and output isolation rules
- add worker result contracts that fit both cloud sessions and local subagents
- add a compact fan-out journal for local runs

Gate: in a real Desktop session without MCP, a two-worker `/swarm` verifies a small repository task and returns `PASS` or `ISSUES` with evidence. No absent cloud tool is called.

### Phase 4. Adapt memory and audit skills

Deliverables:

- `scripts/local_sessions.py`
- fixture database tests
- `recall` local lane
- `session-pickup` local lane
- `automate-me` evidence collection lane
- `show-me-your-work` local audit lane

Gate: `/recall` answers from real local Desktop history with correct citations, and the same skill merges cloud results when MCP is connected.

### Phase 5. Adapt PR, fleet, and durable-work playbooks

Deliverables:

- local and cloud paths for `opening-a-pr`, `babysit`, and `shipping`
- cloud-only gates for `fleet`, `autopilot-*`, durable `autonomous-run`, benny, and `make-bot-ui`
- explicit degraded-mode names in replies, such as `local-interactive` and `cloud-durable`

Gate: a test PR can be babysat locally through `gh` during an open session. With MCP configured, a cloud lane can watch or own the same PR without duplicated instructions.

### Phase 6. Write the user-facing parity story

Deliverables:

- README support matrix
- rewritten `docs/harness/devin.md`
- new `docs/harness/local.md`
- setup troubleshooting for auth, MCP, permissions, Desktop versus CLI identity, and background subagents
- guide updates where they mention child sessions, reminders, automations, and transcript mining

Gate: every claim in README maps to a measured row in the support matrix or is removed.

### Phase 7. Prove parity and release

Deliverables:

- validation workflow under `.github/workflows/`
- static validation in CI
- live local smoke script or checklist
- cloud regression checklist
- changelog entry and version bump

Gate order:

1. Static validation passes.
2. Local no-MCP smoke passes.
3. Local with-MCP smoke passes when credentials are available.
4. Cloud regression passes.
5. Documentation is reread against the measured matrix.

## Suggested PR sequence

1. `chore(local-parity): add probes and validation harness`
2. `feat(local-parity): package devin-native plugin contract`
3. `feat(local-parity): add execution router and setup detection`
4. `feat(local-parity): adapt fan-out skills for local subagents`
5. `feat(local-parity): add local session memory adapter`
6. `feat(local-parity): route PR and durable work across local and cloud`
7. `docs(local-parity): publish support matrix and setup guide`
8. `release: devin-pstack local parity`

## Security and privacy rules

- Never commit API keys, OAuth tokens, or organization ids that identify private infrastructure.
- Prefer OAuth or the plugin Connect sheet over writing static keys into config files.
- Use org-scoped service user keys with the least required permissions when OAuth does not work.
- Never print a secret in chat, logs, decision trails, or validation output.
- Do not enable Bypass as part of setup.
- Open the local session database read-only.
- Search only the workspace and time window the user asked for.
- Sanitize private transcript content before public output.
- Do not rely on plugin hooks for critical guardrails. Devin documents them as best effort and fail open.

## Risks and open questions

| Risk or question | Why it matters | Planned answer |
| --- | --- | --- |
| OAuth support for `mcp.devin.ai` in Desktop is unproven | It decides the best credential flow | Phase 0 probe |
| Plugin Connect sheet behavior in Desktop local is unproven | It decides whether `.mcp.json` can carry the setup | Phase 0 live install test |
| `devin --cloud -r <id> -p` behavior is undocumented | It is the backup bridge when MCP cannot connect | Phase 0 probe |
| Background subagent permission inheritance is nuanced | Fan-out can silently degrade | Phase 0 measured matrix |
| Local `sessions.db` is an internal schema | It may drift across versions | Schema probe plus fallback |
| CLI auth and Desktop auth can differ | `devin models list` and plugin commands may fail inside Desktop shell | Probe both and document split identity |
| Plugin manifests may diverge | Users can install different behavior by layout | CI validation compares them |
| Local subagents share one machine | Parallel writers can race | Worktrees or private outputs for every writer |
| Official MCP tools are namespaced in local clients | Bare cloud tool names in skills mislead the agent | Router owns the translation |

## Rigor level

Use high rigor. The work crosses authentication, permissions, user secrets, orchestration behavior, and documentation claims. Most edits are reversible, but a wrong adaptation can leak private transcript content, spawn costly cloud sessions, or run writes without the approval posture the user expected.

Rigor means gates and artifacts, not larger prose. Each phase has a probe, a small diff, a real-session check, and a decision-log row.

## Immediate next actions

1. Implement Phase 0 probes.
2. Run them on this machine.
3. Record the measured answers in the decision trail.
4. Review the credential-flow result with the user before storing or requesting any secret.
5. Start Phase 1 only after the probe results match this plan or the plan is amended.
