# Repo Vitals Report: devin-pstack

*Generated 2026-12-01 by a 3-worker fan-out swarm auditing this repository
against itself. Method and a postmortem note on worker isolation at the end.*

## Test infrastructure — ADEQUATE

- 19 tests across 2 files, all passing in ~0.05s, no network or host
  dependencies: lane routing (12) and local session memory (7).
- **Gap found and fixed during the audit**: `local_schedule.py` (the
  durability layer) had zero unit tests. 12 added; suite is now 31/31.
- CI runs compileall, the unit suite, and the plugin validator on every
  push and PR. `probe_devin_local.py` and `probe_devin_mcp.py` remain
  untested (machine/network-dependent by design).

## Dependency & security posture — STRONG

- **Zero third-party dependencies.** Every script imports stdlib only
  (argparse, sqlite3, plistlib, subprocess, urllib, ...).
- Secrets scan clean: no hardcoded credentials; the only `token`
  references are environment-variable reads in the MCP probe.
- All 6 scripts executable; `.audit/` and credential paths gitignored.

## Documentation accuracy — ADEQUATE after repair

The audit caught real drift, all fixed in this pass:

- CHANGELOG 1.1.0 described the superseded hybrid (MCP) architecture —
  rewritten to describe the full-local design truthfully.
- Two docs still referenced retired lane names — fixed.
- README skill count drifted — corrected to 65.
- Version consistency verified: both manifests at 1.1.0.

## Method notes (honest)

- Worker 1 (test infra): completed cleanly, PASS.
- Workers 2 and 3 (deps, docs) were slowed because the orchestrator
  synced 498 upstream files into the repository *while they were scanning
  it* — a live violation of the isolation rule the swarm contract exists
  to enforce. Their dimensions were re-audited directly. Lesson: never
  mutate a shared checkout mid-swarm; the rule exists because even the
  orchestrator is tempted to break it.

## Verdict

Ship-shape for a pre-PR branch: STRONG security posture, ADEQUATE tests
(now covering every lane-critical script), docs accurate after one repair
pass. The remaining honest gap is behavioral verification of headless
sessions, activation-gated on a paid CLI plan — not a design gap.
