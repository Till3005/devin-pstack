# Devin harness notes

pstack was written for Cursor. devin-pstack keeps the user-facing skill names but routes execution through the capabilities that exist in the current Devin surface. Read this file once, then use the execution router for detailed lane rules: `skills/poteto-mode/references/execution-router.md`.

## Execution lanes

| Lane | Where it runs | What it means |
| --- | --- | --- |
| `cloud-native` | Inside a Devin Cloud session | Direct cloud session, workflow, automation, review, and git orchestration tools are available. |
| `cloud-via-mcp` | Devin Desktop or CLI locally | The connected `devin-cloud` MCP server controls real Devin Cloud sessions and schedules. |
| `local-subagent` | Devin Desktop or CLI locally | `run_subagent` performs same-machine exploration, edits, verification, and UI control. |
| `blocked` | Any surface | A required capability is missing. The skill stops before side effects and names the unlock. |

Parity means the user keeps the same skill entry points and outcome contract. It does not mean a laptop reimplements Cloud VMs.

## Install

For normal use, tell Devin:

```text
install the plugin from github.com/Till3005/devin-pstack
```

For local authoring, clone the repository and run:

```bash
devin plugins install --local /path/to/devin-pstack
```

A local folder install is linked, so edits apply to the next session. Managing plugins requires the CLI to be signed in. Desktop sign-in and shell CLI sign-in can differ.

The plugin carries both manifests:

- `.devin-plugin/plugin.json` for Devin's native plugin format.
- root `plugin.json` for Agent Plugins compatibility.

The validator fails when shared fields drift.

## Optional Devin Cloud control plane

The plugin declares an optional MCP server named `devin-cloud` in `.mcp.json`. It points at `https://mcp.devin.ai/mcp` and uses the placeholder `${DEVIN_PSTACK_SERVICE_USER_KEY}`.

Connect it from Customize → MCPs with an org-scoped service user key. Do not write the key into the repository or plugin manifest. Org-scoped service user keys resolve the organization automatically. Personal access tokens and enterprise service user keys can require `X-Org-Id`; use a manual MCP configuration for those cases.

Without this server, local same-machine skills still work. Capabilities that need Cloud are blocked rather than emulated.

## Spawning delegates

| Cursor | Devin Cloud | Devin Desktop local |
| --- | --- | --- |
| Task subagent / `poteto-agent` | Cloud child session | `run_subagent` with `devin-pstack:poteto-agent` or a configured local profile |
| Cloud subagent | Native cloud child session | Cloud child through `devin-cloud` MCP when connected |
| Same-machine helper | Not the default | `run_subagent` foreground or background |
| `/in-cloud` prefix | Native | Use `cloud-via-mcp` when connected |

Local background subagents cannot request new permission. Use foreground for writers unless permissions were preflighted. Local writers need separate worktrees or private output directories.

## Modes and models

Cloud agent modes and local model ids are different domains.

| Cursor | Cloud lanes | Desktop local lane |
| --- | --- | --- |
| `model:` slug or effort name | `devin_mode`: `ultra`, `fusion`, `normal`, `fast`, `fast-ultra`, `lite` | Custom subagent profile `model`, or default subagent model |
| Custom Mode | Plugin skill remains available | Same |
| Role mapping | `cloud_modes` in `~/.devin/rules/pstack-models.md` | `local_profiles` in the same rule |

`run_subagent` takes a profile, not `devin_mode`. `/setup-pstack` writes the two sections separately. Do not pass cloud modes to local subagents.

## Memory and recall

| Cursor | Cloud lanes | Desktop local |
| --- | --- | --- |
| Transcript globbing | Cloud session search, messages, and events | Read-only local session database adapter |
| Session resume | Cloud session details and events | `scripts/local_sessions.py get` after schema probing |
| Cross-session habit mining | Cloud session search/events | Local session search plus cloud history when MCP is connected |

The local adapter opens `~/.local/share/devin/cli/sessions.db` read-only, filters to the requested workspace and time window, and treats the schema as unstable internal data. It never writes to the database.

## PR and verification loops

| Need | Lane |
| --- | --- |
| Open or update a PR interactively | Local `gh` is full parity |
| Interactive PR status during an open local turn | `local-interactive` with `gh` polling |
| Live PR takeover and wakeups | Cloud lane only |
| Devin Review triage | Cloud lane only |
| Same-platform independent verification | Local subagents or cloud children |
| Cross-platform verification | Cloud lane only |
| Automatic cloud stack management | Cloud lane only |

## Durable work and automations

`devin_reminder_manage`, `devin_automation_manage`, durable schedules, webhook automations, unattended autopilot, and laptop-closed continuation require `cloud-native` or `cloud-via-mcp`. A local open-session loop is not durable parity. If the user asked for durability and no cloud lane exists, the correct result is `blocked` before side effects.

## Where Devin Cloud still exceeds local Desktop

- True VM isolation per child session.
- Cross-platform fan-out and outpost pools.
- Live PR wakeups without polling.
- Durable schedules, reminders, and automations.
- Cloud session search and detailed cloud event streams.
- Dynamic workflows with journal and resume.
- Devin Review triage loops.

The local lane still covers the daily inner loop: explore, edit, verify, open PRs, control local UI, and reconstruct local session context.
