# Invocation time strikes twice

*Build-in-public log, fifth entry, 2026-12-01. Yesterday's lesson was that
install-time correctness and invocation-time correctness are different
properties. Today the same lesson caught a second bug family — and one
non-bug we almost "fixed" into existence.*

## The profile that did not exist

Skills throughout the plugin told agents to spawn workers with the
`devin-pstack:poteto-agent` profile. That name is real — under the managed
plugin install, where Devin namespaces everything the plugin ships. Under
the zero-auth symlink install, the same profile is bare `poteto-agent`,
and the namespaced form does not exist at all.

Same class as the router paths: correct in the repo, wrong at the moment
of use, invisible to review because reviewers read repos. Worse here
because `setup-pstack` did not just mention the name — it wrote it into
the user's config file, cementing the breakage.

The fix is a resolution rule, stated once in poteto-mode: use whichever
form your session actually exposes, never a form that is not in your
available profiles. The agent can always see its own profile list; the
rule converts a guessing problem into a looking problem.

## The non-bug we did not fix

An earlier audit flagged 29 of 62 skill descriptions as over 200
characters, implying truncation risk in the menu. Before mass-editing we
checked the evidence: Devin renders 300+ character descriptions in full,
and upstream Cursor pstack ships these exact lengths. The "limit" was a
heuristic, not a constraint. The descriptions are the trigger surface the
model uses to pick skills; shortening them would have degraded invocation
accuracy to satisfy a number that measures nothing. Verification is not
only for code.

## The stale cache in the user's own menu

The primary user's Desktop currently shows every skill twice: bare names
(current, symlinked) and `/devin-pstack:*` namespaced names. The
namespaced copies resolve to revision `caa1016` — the pre-rewrite
hybrid architecture. The managed cache pins whatever it first resolved.

The discovery that matters: `devin plugins update` re-resolves at the
latest HEAD locally, no webapp visit needed. It failed twice today with a
team-settings timeout — which turned out to be this machine's degraded
network (app.devin.ai unreachable, github at 8 seconds), not a policy
wall. Documented in the troubleshooting table; retry on a stable
connection.

## Pattern

Three rounds, one shape: the system under review is never the system in
use. The gap between them is where friction lives, and the only way to
hunt it is to trace what actually happens at the moment someone types
the command.

## Addendum: the cloud surface, verified from the outside

Cloud sessions can't be behaviorally tested without cloud access, but
they are not unverifiable. Every cloud-lane tool name the skills
reference — `devin_session_create`, `devin_session_search`,
`devin_session_interact`, `devin_session_events`, `devin_reminder_manage`,
`devin_automation_manage` — is confirmed against the official Devin MCP
documentation, and the RRULE/UNTIL semantics the playbooks rely on match
the documented API word for word. `devin_review_manage` sits behind
"when available" guards in every usage, so even a name mismatch would
degrade gracefully rather than break.

The same documentation pass surfaced an upgrade the upstream design
doesn't use: the MCP exposes a wait primitive that blocks until child
sessions finish in a single call, where the playbooks currently pace
coordination with reminder heartbeats. Correct but conservative. It's
recorded as a noted enhancement in the harness doc, gated on behavioral
verification in a real cloud session — the same standard of evidence
everything else in this repo is held to.
