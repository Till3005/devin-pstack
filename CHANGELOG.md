# Changelog

All notable changes to this port. Since 1.0.0, versioning follows the port rather than upstream pstack; older entries retain their upstream-tracking `+devin.N` names.

## [1.1.0]

### Added
- Devin Desktop local parity architecture with four explicit lanes: `cloud-native`, `cloud-via-mcp`, `local-subagent`, and `blocked`.
- Native `.devin-plugin/plugin.json` manifest and optional `devin-cloud` MCP declaration using a placeholder-based org-scoped service user key.
- Local execution router (`scripts/route_execution.py`), runtime probes, plugin validator, and CI validation workflow.
- Read-only local session memory adapter for Desktop recall, session pickup, automate-me evidence, and audit trails.
- Desktop setup and troubleshooting docs in `docs/harness/local.md`.

### Changed
- `poteto-mode`, `swarm`, `arena`, `interrogate`, `how`, and `no-comments` now route fan-out through local subagents or cloud lanes instead of assuming cloud child sessions everywhere.
- `setup-pstack` now separates cloud agent modes from local subagent profiles and records local permission posture.
- PR, fleet, autopilot, autonomous-run, eval, benny, and bot-ui playbooks now declare their local interactive or cloud-only lane boundaries explicitly.

## [1.0.0]

Release-ready. Version resets from the upstream-tracking scheme (`0.15.44+devin.N`); the port base remains pstack 0.15.44, noted here for future upstream syncs.

### Fixed
- `worktree-audit.sh` dropped the dead `~/.cursor` transcript fallback (pure Devin port; `.devin` path is the only location).
- `statechart` script package renamed `@cursor-skill/*` → `@devin-pstack/statechart`.

## [0.15.44+devin.4]

### Fixed
- **Critical**: removed `disable-model-invocation: true` from all 57 skill manifests. On Cursor this made skills user-invocable only; on Devin it makes them unreachable entirely (not invocable by the model OR by name). Verified live: after install only 4 of 61 skills were callable. Name-mention invocation (`/swarm`, "use interrogate") is Devin's equivalent of Cursor's slash commands, so all skills must remain invocable.


## [0.15.43+devin.3]

### Changed
- Storefront README: hero, badges, full skill catalog, Devin-vs-Cursor comparison table, honest status section.
- Logo redrawn in Devin's official 2D mascot style (flat vector, uniform outline).

### Fixed
- Skill count corrected to 61 core + 3 benny-pack skills.
- `.devin/rules/*.md` naming unified (`.mdc` was a Cursor extension convention).

## [0.15.43+devin.2]

### Changed
- Full real-session audit: every Cursor-specific mechanism replaced with a native Devin equivalent.
  - `~/.cursor/projects/*/agent-transcripts` mining → `devin_session_search` / `devin_session_events` / `devin_session_interact`.
  - `watch-pr` polling scripts → `git_take_over_pr` live notifications + `git_pr_checks` wait modes; dead script set deleted.
  - `/loop` → `devin_reminder_manage` (RRULE) and `devin_automation_manage` for recurring runs.
  - Bugbot triage → `devin_review_manage` structured triage loop.
  - `AskQuestion` → `message_user` structured questions; `request_secret` for secrets.
  - `origin pr` → `gh`; `.cursor/` paths → `.devin/`.
- `fleet` playbook added: cross-platform verification fan-out to Windows/macOS/Linux child sessions.
- `docs/harness/devin.md` documents where Devin exceeds upstream.

## [0.15.43+devin.1]

### Added
- Initial deep port of [pstack](https://github.com/cursor/plugins/tree/main/pstack) v0.15.43 to Devin.
- `plugin.json` (agent-plugins.org schema), MIT license retained, upstream attribution.
- 61 skills, 2 agent briefs, benny automation pack, 10-part guide.
