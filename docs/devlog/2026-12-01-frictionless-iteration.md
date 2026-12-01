# Friction hunting: making the router actually reachable

*Build-in-public log, fourth entry, 2026-12-01. The difference between
"installed" and "frictionless" is a class of bugs you only see when you
trace what happens at invocation time.*

## The bug class nobody sees in review

Every fan-out skill in the plugin begins with the same instruction: read
the execution router at `skills/poteto-mode/references/execution-router.md`
before spawning anything. Eight skills, same line. It passed every review,
the validator, and two swarm audits.

It was broken. Not in the repo — in the *invocation*. When a user in some
random project directory types `/swarm`, the skill loads from the install
location, and that repo-root-relative path resolves nowhere. The router —
the load-bearing document that decides lane, isolation, and blocked
contracts — would silently never be read. Every carefully designed lane
rule, dead letter.

The fix is one character of perspective: `../poteto-mode/references/...`.
Sibling-relative resolves correctly in every install layout because both
the managed plugin and the symlink install keep skills as siblings.
Verified by resolving the path through both layouts for real.

Then the /correct discipline: validator now fails the build on any
repo-root-relative skill link, red-green proven. The class is closed.

## What "frictionless" actually required this round

- The capability matrix still described the architecture we had already
  deleted. Rewritten, with the measured machine baseline.
- The setup guide led with the auth-gated install path. Now leads with
  zero-auth, explains both namespace modes, covers deduplication.
- An overnight-guide sentence cut off mid-clause — a fossil of the regex
  incident — repaired.
- `/recall` referenced `<plugin-root>` scripts — a concept that does not
  exist in symlink installs. Fixed, then **tested end-to-end for the
  first time**: searched this machine's real session database, found the
  original masterplan session with 336 matches, zero secret leakage.

## Upstream: zero drift

Full sync confirmed against cursor/plugins: latest commit is the one we
already carry. The port is current.

## The meta-lesson

Install-time correctness and invocation-time correctness are different
properties. Everything that passed review did so because review reads the
repo; friction lives in the gap between the repo and the moment of use.
The only way to find it is to trace what the user actually triggers —
which is why this round's fixes came from asking "what happens when
someone types this in a directory I've never seen."
