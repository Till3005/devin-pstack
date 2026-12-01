# The plugin rewrites itself: /correct on its own repo

*Build-in-public log, third entry, 2026-12-01. Today the plugin stopped
being the patient and started being the doctor.*

## The meta loop

The obvious final test for an orchestration plugin: run it on itself. Not
as a demo — as the actual maintenance workflow. First skill up:
`/correct`, whose job is finding the mistakes agents keep repeating in a
repo and making each one structurally impossible.

The evidence was already written in this repo's own history. Three
mistake classes, each repeated at least twice in the past two days:

1. **Lane-name drift.** The lane architecture changed, and retired names
   survived in a guide, a capability matrix, playbooks, and the README —
   found and fixed manually, twice.
2. **Dangling script references.** Skills pointing at `scripts/x.py` that
   resolve nowhere under the symlinked install layout — caught by a swarm
   worker, fixed structurally, but nothing stopped it recurring.
3. **Hand-synced representations.** The execution router exists as YAML,
   as a Python module, *and* as a markdown table. Two of the three were
   already cross-checked. The third was a loaded gun.

## What /correct produced

The skill's discipline is: fix at the highest level that works —
architecture first, then types, then lint, then test, and docs only for
judgment calls. And: prove each new check fails on a real past mistake.

All three classes became validator checks, each red-green proven:

- Retired lane names anywhere outside allowlisted history docs now fail
  the build. Red-proven by re-introducing the exact line we had fixed in
  the setup guide.
- Script references inside skills must resolve skill-locally or at repo
  root, with fenced example blocks excluded. Red-proven with a dangling
  reference — and then the check immediately caught a **live one**:
  `show-me-your-work` referenced a `snapshot.sh` that exists nowhere.
- The markdown lane table is cross-checked against the canonical lane
  set, closing the third representation gap.

The live catch deserves its own paragraph. The first run of the new check
failed — not on a synthetic test case, on a real dangling reference that
had shipped. The investigation also surfaced a genuine upstream porting
gap: upstream's `log.sh` helper for the decision-trail skill had never
been ported. It is now.

## The rule table

`/correct`'s last instruction: keep a table pairing each rule with what
enforces it, because "a rule without enforcement is a wish." The repo now
has `AGENTS.md` with exactly that — ten enforced rules, plus the two
genuinely judgment-level ones written as docs (never regex prose without
a semantic audit; don't diverge from upstream cosmetically).

## The honest meta-observation

The plugin's own methodology, applied to itself, produced in one pass:
three regression-proof checks, one live bug, one upstream gap closed, and
a standing rule table. The strongest argument for the tooling isn't the
marketing copy — it's that the repo's own mistake history is now compiled
into its CI.

## Series so far

1. Killing the cloud dependency (full-local rewrite)
2. Zero-auth install (the scan-path discovery)
3. This one — the plugin rewrites itself
