# Adaptation differences: devin-pstack for people who know pstack

*Japanese: [日本語版](adaptation-differences.ja.md)*

This page is for you if you have used [upstream pstack](https://github.com/cursor/plugins/tree/main/pstack)
on Cursor — or read its skills — and want to know exactly what changes when
you run it on Devin. It is a map, not a sales pitch: gains, losses, and
renames, with the evidence behind each.

## The short answer

The skills, playbooks, and principles are the same judgment system. Nothing
upstream was dropped except what the substrate makes physically impossible,
and those cases are named `blocked` rather than silently broken. What changes
is the machinery underneath: on Devin, the same skills execute with
capabilities Cursor never gave them — real parallel subagents, OS-level
scheduling, lifecycle hooks — and a few things that were prompts upstream
are enforced mechanisms here.

## The one concept that explains everything: lanes

Upstream pstack assumes one machine: the agent, its subagents, the files,
and the PR tooling all live in the same place. Devin has two execution
domains, and this port is honest about which one each mechanism uses:

- **cloud-native**: inside a Devin Cloud session, cloud tools
  (`devin_session_create`, snapshots, the cloud browser) are used unchanged —
  upstream semantics, because cloud sessions genuinely are one machine.
- **local-full**: on Desktop/CLI, everything runs on your Mac — subagent
  fan-out with worktree isolation, `gh`-driven PR loops, launchd-scheduled
  headless sessions, local session recall. No cloud dependency.
- **blocked**: reserved for physical impossibilities (lid-closed execution,
  Windows coverage) and cloud-resident resources (cloud session history,
  cloud agent modes) that only a cloud session can reach. A blocked lane says
  so instead of failing mysteriously — that honesty is part of the port.

The full matrix with evidence per cell:
[`docs/harness/local-cloud-capability-matrix.md`](harness/local-cloud-capability-matrix.md).

## Naming: what to type

| | Upstream (Cursor) | devin-pstack |
|---|---|---|
| Invoke the flagship | `/poteto-mode` | `/poteto-mode` (local install) or `/devin-pstack:poteto-mode` (managed plugin) |
| Skill names | bare | bare locally, `/devin-pstack:`-namespaced under managed install |
| Subagent roles | task-matched by the runtime | task-matched through `~/.config/devin/pstack.json`, maintained by `/setup-pstack` |
| Long-running loops | `/loop` timer prompts | launchd LaunchAgents running `caffeinate devin -r <session> -p` headlessly |

Both install layouts are first-class and can coexist. The skills themselves
detect which layout loaded them. One asymmetry matters: the lifecycle hooks
below ship with the managed plugin install only — the local symlink route
carries skills and agents, not hooks.

## What Devin adds — mechanisms that do not exist upstream at all

These are not ports. They are capabilities this substrate made possible,
built here first:

- **Sticky routing hooks.** `/poteto-mode` upstream falls off silently after
  a few turns or a compaction. Here, a lifecycle hook re-injects the mode on
  later substantive turns and after compaction, with `/poteto-mode off` as
  the opt-out. Verified firing inside real sessions.
- **Opt-in commit guard.** A repo that adds `.devin/pstack-guard.json` gets
  its verify command run before any `git commit` the agent attempts through
  shell tools — a failing test suite physically blocks the commit. Upstream
  has the discipline as prose; here it is a mechanism for repos that want it.
- **Secret redaction.** A PostToolUse hook rewrites tool output before the
  model reads it, so AWS keys, tokens, PEM blocks, and credential assignments
  never enter context or transcripts. On by default; upstream has nothing
  like it because Cursor exposes no such hook.
- **Event-level recall.** The local session database carries typed tool
  inputs and outputs, exit codes, diffs, and subagent lineage — so `recall`,
  `reflect`, `eval`, and `automate-me` mine what actually happened, not
  message-text approximations.
- **Runtime drift probe.** Devin is a fast-moving target. A probe
  (`scripts/check_devin_runtime.py`) continuously re-verifies the hook
  contract against the installed runtime and flags drift before it bites.
- **Upstream sync machine.** A pin file, a drift checker, and a weekly
  workflow track upstream so this port does not silently rot — upstream
  pstack itself is living text with no tags.

## What is preserved

Skill semantics, playbook structure, the 24 principles, the adversarial
review posture, the writing rules. The port doctrine is judgment-preserving:
where upstream encodes a decision, the same decision fires here. Sync is
deliberate — as of v1.7.0 the port pins upstream `0.15.51` (`aa9d1df`) with
zero functional drift, audited commit by commit.

## What the substrate costs — honest losses

- **Cloud merge primitive**: cloud sessions cannot merge PRs — `gh` is
  unauthenticated there and no `git_*` merge tool exists. Merges route to
  you or to an authenticated local lane. The playbooks encode this rather
  than letting an agent discover it destructively.
- **Vendor-level model diversity**: subagent models are what your Devin
  runtime serves; the port configures roles, not vendors.
- **Hooks are fail-open**: every hook can silently not fire on error. They
  are guardrails for honest work, not security boundaries — the same caveat
  upstream would carry if the substrate existed there.
- **PostCompaction reinjection** rides a documented gap: the runtime docs do
  not list `additionalContext` for that event. If dropped, sticky routing
  resumes at most one turn later.

## Versions and tracking upstream

Upstream ships as living text on `main` with no version tags. This port
versions (semver) because plugin consumers need anchors: patch for fixes,
minor for capabilities. To pull a specific upstream change in, file an issue
or PR with the upstream diff — the weekly sync machine catches everything
else eventually.

## Migration cheat-sheet

| If you used upstream for… | Do this here |
|---|---|
| `/poteto-mode` everything | Same — and now it sticks across compaction |
| overnight loops | `/setup-pstack`, then the overnight playbook — launchd, not `/loop` |
| parallel subagents | `/swarm` unchanged; worktree isolation is automatic locally |
| verification discipline | same — plus the commit guard in opted-in repos |
| recalling past work | `recall` — now backed by event-level evidence, not transcript globbing |

Where a row surprises you, the ten-part [guide](guide/README.md) and
[`/poteto-help`](../skills/poteto-help/SKILL.md) are the next stops.
