# Devin Desktop local setup and troubleshooting

This page covers the local side of devin-pstack: Devin Desktop, the CLI, local subagents, isolation, scheduling, and recall. Local sessions have no cloud dependency.

## Probe the machine

```bash
python3 scripts/probe_devin_local.py --json
python3 scripts/local_schedule.py probe
```

The first reports the CLI, Desktop app, session database schema, Docker, scheduler, and sandbox availability. The second checks the durability layer specifically: CLI presence, CLI auth state, launchd, caffeinate, Docker, and installed jobs.

## Install for authoring

```bash
devin plugins install --local /path/to/devin-pstack
```

The install is linked to the folder. Edits apply to the next session. Managing plugins through the CLI requires the CLI to be signed in; installing through the Desktop app does not.

## What works at install time (zero setup)

Everything inside the active Desktop session: fan-out with `run_subagent`, edits, verification, UI control, interactive PR work through `gh`, review triage, and local recall. This is most of pstack's daily value and needs nothing beyond the plugin install.

## The one-time activation: unattended runs

Unattended and overnight execution uses launchd jobs that resume sessions headlessly. This requires CLI auth once:

```bash
devin auth login
```

Desktop sign-in and CLI sign-in are separate. Without CLI auth, autopilot, babysit watchers, and autonomous runs still work but stay session-scoped: they run while the Desktop session is open and pause when it closes. The skills degrade this way automatically after probing; nothing blocks.

Legacy enterprise accounts: if browser login appears to succeed but `devin auth status` still reports not logged in, the account may be a legacy Windsurf Enterprise flavor. Try the login menu's enterprise option, or install the CLI through Devin Desktop's Command Palette (`Install Devin CLI`), which an org admin may need to enable first.

## Local subagents and permissions

Relevant profiles:

- `subagent_explore`: read-only research.
- `subagent_general`: follows the parent model and can cost like another parent session.
- `poteto-agent`: write-capable pstack delegate supplied by this plugin.
- `comment-sicko`: comment reviewer supplied by this plugin.

Profile names depend on the install: the symlink install exposes them bare as above; the managed plugin install exposes them namespaced (`devin-pstack:poteto-agent`, `devin-pstack:comment-sicko`). Skills resolve whichever form the session exposes.

Foreground is the safe default for writers. Background workers cannot prompt for new permission. If a background worker is denied, resume it once in the foreground. Never enable Bypass.

Every writer gets isolation:

- A git worktree for repository edits (default, zero dependencies).
- A private output directory for non-repository artifacts.
- Seatbelt sandbox (`--sandbox`) or a Docker container when the task needs stronger isolation.

## The durability layer

`scripts/local_schedule.py` manages launchd jobs:

```bash
python3 scripts/local_schedule.py install \
  --name overnight-review \
  --workspace /path/to/repo \
  --resume <session-id> \
  --interval 3600 \
  --prompt "Check the finish condition and continue the run."

python3 scripts/local_schedule.py list
python3 scripts/local_schedule.py remove --name overnight-review
```

Jobs run while the Mac is awake and use `caffeinate` to hold off idle sleep. A sleeping or powered-off Mac runs nothing; that is a hardware fact. Job logs live in `~/.devin-pstack/jobs/<name>/`.

## Local recall

`scripts/local_sessions.py` reads Desktop's session database read-only:

```bash
python3 scripts/local_sessions.py search \
  --query "execution router" \
  --days 7 \
  --workspace "$PWD"
```

By default it matches sessions whose working directory is the requested workspace or inside it. Parent-folder sessions need `--include-parent-workspaces`; cross-project recall needs `--all-workspaces`. If the schema probe fails, do not mine the database.

## Common failures

| Symptom | Meaning | Next step |
| --- | --- | --- |
| `devin` not found in shell | Desktop can still be installed; the binary is not on `PATH` | Install the standalone CLI or use the app-bundled one |
| CLI says not logged in | Shell CLI auth is missing or invalid | `devin auth login`; enterprise accounts see the note above |
| Background worker denied a tool | Background workers cannot prompt | Resume once in foreground or preflight permissions |
| Scheduled job does nothing | Check job log in `~/.devin-pstack/jobs/<name>/output.log` | Usually CLI auth or workspace trust |
| Fleet reports macOS-only | Docker absent or not running | Start Docker Desktop for Linux lanes |
| Docker mount appears empty | macOS Docker Desktop does not share `/tmp` | Bind-mount workspace paths instead |
| Duplicate skills in the menu (`/swarm` and `/devin-pstack:swarm`) | Both the managed plugin and the symlink install are active | Pick one: remove the managed plugin in the webapp's plugin settings to keep bare names, or run `install_local.sh --uninstall` to keep the managed install |
| Namespaced skills (`/devin-pstack:*`) show stale content | The managed plugin cache pins the revision it first resolved | Run `devin plugins update` to re-resolve at the latest HEAD — no webapp visit needed. If it fails with a team-settings timeout while Desktop itself works fine, the cause is almost certainly a TUN-mode proxy (Clash/Surge/sing-box — fake-ip DNS answers look like `198.18.x.x`) whose ruleset routes some Devin domains DIRECT: the app traffic matches proxy rules but CLI traffic to `api.devin.ai` does not. Fix: run the CLI with the explicit proxy — `HTTPS_PROXY=http://127.0.0.1:<port> devin plugins update` (Clash Verge default mixed port is 7897) — or add `devin.ai`/`codeium.com` domains to the proxy ruleset. Verified working 2026-12-01 |
| Recall schema unknown | Desktop internal schema changed | Do not mine SQLite; report the drift |

## Validate the repository

```bash
python3 -m unittest discover -s tests -v
python3 scripts/validate_plugin.py
```

CI runs the same checks on every push and pull request.
