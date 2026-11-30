# Devin Desktop local setup and troubleshooting

This page covers the local side of devin-pstack: Devin Desktop, the CLI, local subagents, and the optional Devin Cloud MCP lane.

## Probe the machine

Run these probes before changing configuration:

```bash
PSTACK_SURFACE=desktop-local \
PSTACK_TOOL_SURFACE=run_subagent \
python3 scripts/probe_devin_local.py --json

python3 scripts/probe_devin_mcp.py --json
```

If you know the exact in-session tool surface, pass it as a comma-separated `PSTACK_TOOL_SURFACE`. Generic MCP client tools do not prove the `devin-cloud` server is connected.

The local probe reports:

- CLI location, version, shell auth state, and model-list access.
- Desktop app presence.
- Plugin cache hints.
- MCP config keys without reading secret values.
- Local session database schema status.
- Derived lane availability.

## Install for authoring

```bash
devin plugins install --local /path/to/devin-pstack
```

The install is linked to the folder. Edits apply to the next session. If the command says you are not logged in, run `devin auth login` in the shell. If Desktop is signed in but the shell CLI is not, treat them as separate auth states.

## Connect the optional cloud lane

The plugin declares `devin-cloud` in `.mcp.json`:

- URL: `https://mcp.devin.ai/mcp`
- credential placeholder: `${DEVIN_PSTACK_SERVICE_USER_KEY}`

Connect it from Customize → MCPs using an org-scoped service user key. Do not write the key into the repository, plugin files, chat, logs, or decision trails.

Use the cloud lane for:

- Cloud child sessions with VM isolation.
- Cross-platform fleet verification.
- Durable reminders, schedules, automations, and autopilot.
- Devin Review triage.
- Cloud session search and events.
- Cloud-owned live PR watching.

Without it, those capabilities must report `blocked` rather than fake a local equivalent.

## Local subagents

Local same-machine work uses `run_subagent`.

Relevant profiles:

- `subagent_explore`: read-only research.
- `subagent_general`: follows the parent model and can cost like another parent session.
- `devin-pstack:poteto-agent`: write-capable pstack delegate supplied by this plugin.
- `devin-pstack:comment-sicko`: comment reviewer supplied by this plugin.

Foreground is the safe default for writers. Background workers cannot prompt for new permission. If a background worker is denied, resume it once in the foreground. Do not enable Bypass as part of pstack setup.

Every writer needs isolation:

- A git worktree for repository edits.
- A private output directory for non-repository artifacts.
- A read-only brief for research.

## Setup rule

`/setup-pstack` writes `~/.devin/rules/pstack-models.md` with separate sections:

```yaml
cloud_modes:
  swarm workers: normal
local_profiles:
  swarm workers: devin-pstack:poteto-agent
```

Cloud values are agent modes. Local values are subagent profiles. Never pass `devin_mode` to `run_subagent`.

## Local recall

`scripts/local_sessions.py` reads Desktop's session database read-only. Example:

```bash
python3 scripts/local_sessions.py search \
  --query "execution router" \
  --days 7 \
  --workspace "$PWD"
```

By default the adapter matches sessions whose working directory is the requested workspace or inside it. A session opened in a parent folder is excluded unless you pass `--include-parent-workspaces`; use that only when the parent folder is the workspace the user actually opened. Use `--all-workspaces` only when the user explicitly asks for cross-project recall. If the schema probe fails, do not mine the database. Fall back to `devin list --format json` or user-supplied exports and mark event-level evidence unavailable.

## Common failures

| Symptom | Meaning | Next step |
| --- | --- | --- |
| `devin` not found in shell | Desktop can still be installed; the binary is not on `PATH` | Probe the app-bundled binary or use Desktop directly |
| CLI says not logged in | Shell CLI auth is missing | `devin auth login`; do not infer Desktop is logged out |
| `devin-cloud` tools absent | MCP server not connected | Connect it in Customize → MCPs |
| Background worker denied a tool | Background workers cannot prompt | Resume once in foreground or preflight permissions |
| Fleet blocked locally | Cross-platform verification needs cloud VMs | Connect `devin-cloud` or run in Cloud |
| Autopilot blocked locally | Unattended durability needs Cloud | Connect `devin-cloud` or run in Cloud |
| Recall schema unknown | Desktop internal schema changed | Do not mine SQLite; use fallback sources |

## Validate the repository

```bash
python3 -m unittest discover -s tests -v
python3 scripts/validate_plugin.py
```

CI runs the same checks on every push and pull request.
