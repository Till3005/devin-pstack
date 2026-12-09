---
description: Release standard — when devin-pstack ships a version and what a release consists of
trigger: always_on
---

# Release standard

Releases are signals, not events. A version exists so downstream users can
anchor installs and invalidate caches. Upstream pstack ships as living text
with no tags at all; this port versions only because plugin consumers exist.
No ceremony: no themed release names, no narrative release notes, no
milestone celebration. Quality gates live in CI and review discipline, not
in the release act.

## Ship when any trigger fires

- **T1 — a user-visible defect fix is merged.** External users are affected
  now; the fix does not wait for a batch.
- **T2 — a capability arc completes production proof.** Evidence measured in
  production, not argued from design.
- **T3 — accumulated changes cross significance.** Judgment call; when in
  doubt, do not ship.

## Never ship because

- commits accumulated, time passed, or a milestone feels complete
- a feature is merely designed or partially verified

## Version semantics — semver, honest

- patch: fixes only
- minor: any new capability
- The number says what shipped, not how big the effort felt.

## What a release consists of

1. Bump `version` in `plugin.json` and `.devin-plugin/plugin.json` together
   (the validator requires agreement).
2. Factual `CHANGELOG.md` entry: bullets, no theme names, corrections stated
   plainly.
3. Gates green: `validate_plugin.py`, unittest discovery, `git diff --check`.
4. Tag `vX.Y.Z`; GitHub release body is one factual paragraph plus the
   install line.

That is the whole machine. If a step does not serve a downstream user,
delete it.

## The human gate

Triggers justify a release; they never execute one. The human reviews the
changelog entry and diff summary and says yes before any tag is pushed.
An agent that fires a release on trigger evidence alone has exceeded its
authority, no matter how clear the trigger.
