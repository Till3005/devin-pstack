# Zero-auth install: how the plugin learned to install itself

*Build-in-public log, second entry, 2026-12-01. The install problem turned
out to be hiding the best discovery of the whole port.*

## The problem statement

Requirement: one-click install, zero-config, on every surface — Devin
Desktop, CLI, Cloud, webapp. The obvious path (managed plugin from GitHub)
covers Cloud and webapp but needs account-level management, and the CLI
plugin commands hard-require CLI auth — which on this machine is gated
behind a paid plan the account doesn't have. Dead end? No — because the
managed path isn't the only discovery mechanism Devin has.

## The discovery that changed everything

`devin skills list` works without any auth. And it revealed the scan
paths:

```
User skills (global):
  ~/.config/devin/skills/<skill-name>/SKILL.md
  ~/.config/cognition/skills/<skill-name>/SKILL.md
  ~/.agents/skills/<skill-name>/SKILL.md
```

Devin scans user-level skill directories directly. No plugin management,
no auth, no server round-trip. So the zero-auth install is: symlink every
skill into `~/.config/devin/skills/`. Linked, not copied — edit the repo,
next session picks it up. Sixty-two skills and two subagent profiles
(`~/.config/devin/agents/` — found by empirical probe, `devin doctor`
confirms them loaded) installed in seconds.

And the kicker: skills appear as **bare slash commands** — `/swarm`,
`/poteto-mode` — exactly the upstream Cursor pstack experience, instead of
the namespaced `/devin-pstack:swarm` the managed plugin produces. For daily
use that is strictly better UX.

## The bug the swarm caught in my own install design

I then ran the plugin's own `/swarm` skill against itself — two workers
auditing GUI-experience quality. Worker 2 caught something every manual
review missed: skills reference shared scripts as `scripts/x.py`, and
under symlink install those references **dangle**. The relative path
escapes the skill directory into `~/.config/devin/` — where no scripts
exist. Every durability and recall instruction in the plugin would have
failed at runtime for exactly the users the zero-auth install serves.

The fix is elegant: intra-repo symlinks. Each skill that needs shared
scripts gets a `scripts/` directory of relative symlinks
(`../../../scripts/x.py`). They travel with the repo in every install
mode — managed checkout, symlinked skill, or plain clone. Verified by
executing the durability probe *through the installed symlink path*:
it runs.

Same audit round, second catch: playbooks used lane labels
(`local-interactive`, `local-unattended`) the canonical router never
defined. The router now documents them as sub-modes of `local-full` —
one line of YAML and a paragraph, and a whole class of contradiction is
structurally impossible going forward.

## Where the four surfaces stand

| Surface | Install path | Status |
| --- | --- | --- |
| Desktop | `bash scripts/install_local.sh` | ✅ live-verified in a running session |
| CLI | same script | ✅ same scan paths |
| Cloud | managed plugin from GitHub | ✅ PR open, merges to main |
| webapp | same managed plugin | ✅ same |

The managed path and the symlink path coexist deliberately: managed for
distribution, symlinks for development and zero-auth use.

## Meta-note

This is the second time the swarm caught what sequential review missed
(first: the router denying its own lane; now: dangling script paths in my
own install design). The pattern is becoming the strongest argument for
the tool: adversarial parallel coverage finds contradiction classes that
linear attention skips.

## Update: shipped

PR #1 merged to main (`8056977`) with CI green. The managed plugin path is
now live for Cloud and webapp installs; the symlink path serves Desktop
and CLI. Branch cleaned up. Final state: 62 skills + 2 subagent profiles,
`install_local.sh --status` reports `linked=62 missing=0 stale=0`.
