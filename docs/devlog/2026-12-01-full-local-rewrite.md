# Porting pstack to Devin: killing the cloud dependency

*Build-in-public log, 2026-12-01. How devin-pstack went from a cloud-shaped
port to a full-local architecture — and what broke along the way.*

## The wrong assumption I started with

pstack is Lauren Tan's agent-orchestration plugin for Cursor: 60+ skills
for fan-out swarms, adversarial review, overnight autopilot loops. My port
to Devin started with a conservative architecture: local sessions would do
the simple stuff locally and proxy everything serious — durability,
isolation, fleet verification — through MCP to Devin Cloud.

The user's requirement killed that: **plug-and-play**. Install the plugin
and everything works. No MCP servers to connect, no cloud credentials, no
control plane. That requirement forced a first-principles redesign, and
the surprising result: almost everything I had routed to the cloud has a
real local equivalent.

## What actually exists on a Mac

Before rewriting anything I probed the primitives. The inventory that made
full-local possible:

- **`run_subagent`** — real parallel subagents inside a Desktop session.
  Verified live: two workers writing concurrently to isolated output
  directories, zero cross-contamination.
- **The CLI bundled inside Devin.app** — with `-p` headless mode, `-r`
  session resume, `--permission-mode`, `--export`, and a macOS seatbelt
  `--sandbox` flag. Headless sessions share the same `sessions.db` as
  Desktop, so unattended runs show up in the Desktop UI.
- **launchd + caffeinate** — the durability layer. `caffeinate` holds off
  idle sleep; launchd supplies the heartbeat. Overnight autopilot is a
  plist, not a cloud service.
- **Docker Desktop** — real Linux lanes for cross-platform verification,
  plus container-grade isolation when a worktree is not enough.
- **`gh`** — interactive PR loops at full parity.

The architecture fell out of the probe results: `cloud-native` for cloud
sessions, `local-full` for everything local, `blocked` reserved for the
two honest physical impossibilities — a sleeping laptop runs nothing, and
you cannot verify Windows on a Mac.

## The auth rabbit hole (three login paths, one winner)

The enhancement tier — launchd waking headless sessions — needs CLI auth,
and mine was broken in a confusing way: browser login said "success",
wrote credentials, and every CLI command still reported `Not logged in`.

I tested all three login paths the CLI offers:

1. **Browser PKCE (consumer flow)** — dead end. The token it writes is
   rejected by backend validation before any plan check. This is the trap
   for Windsurf-flavored accounts: the consumer flow at `app.devin.ai`
   issues tokens the Windsurf-backend account does not accept.
2. **Manual token paste** — same dead end, same backend.
3. **"Log in with Windsurf for Enterprise"** — the winner, buried in a
   submenu. It produces a proper `devin-session-token$<jwt>` and
   authentication genuinely succeeds.

The final gate turned out to be billing, not authentication: headless CLI
requires a paid Devin plan. That is a product decision, not a bug — and it
validates the plug-and-play architecture. If unattended execution required
auth that some users cannot have, auth must never be a prerequisite. It is
an activation, detected at runtime, with graceful degradation to
session-scoped operation.

Also discovered: the enterprise and consumer installers are byte-identical
binaries. Do not reinstall expecting a fix; the channel is installer
theater. The full diagnosis is in `docs/harness/cli-auth.md` so nobody has
to re-derive it.

## The regex incident

Honest postmortem, because this is the part most build-in-public posts
leave out. Midway through the rewrite I did a mechanical find-replace pass
over 25 skill files to strip the cloud lane. It "passed" the validator and
I nearly shipped it. The user asked how I dared.

They were right. The validator checks structure, not meaning. The regex
had broken lane tables in half, duplicated headings
(`### cloud-native or cloud-native`), and — worst — left active
contradictions: playbooks claiming that unattended PR watching "requires a
cloud lane" in the same files that implemented local unattended watching.
I spent a full pass repairing semantics by hand, file by file, and the
final scan is clean. Lesson encoded: mechanical transforms across prose
need a semantic audit, not just a structural one.

## What got verified for real

Everything below ran on the actual machine, not in theory:

- Parallel fan-out with per-writer isolation: PASS
- launchd lifecycle (install a real job, verify plist structure, see it in
  `launchctl list`, remove it clean): PASS
- Docker Linux lane executing real workloads: PASS — plus one discovered
  constraint now in the docs: macOS Docker Desktop does not share `/tmp`,
  so fleet lanes must bind-mount workspace paths
- Local recall adapter reading the real `sessions.db` schema-probed: PASS
- 31 unit tests, plugin validator, CI workflow: PASS

Still honestly unverified: the headless session itself running under
launchd (blocked on the paid-plan gate), and the plugin install
end-to-end. Both are activation-gated, not design-gated.

## Dogfooding: the plugin audits itself

As a capability demo, I ran the swarm pattern on devin-pstack itself:
three parallel workers auditing test infrastructure, dependency/security
posture, and documentation drift, each in an isolated output directory.
The audit found a real gap — `local_schedule.py`, the newest script, had
zero unit tests. Twelve tests written and passing within the hour, 31/31
green. That is the loop working as designed: fan out, aggregate findings,
fix, verify.

## Tracking upstream

Cursor's pstack is alive. The port now tracks it: added the new `reframe`
skill (teaches you the expert vocabulary for what you are building), and
identified the big one — upstream `statechart` grew into a 498-file
TypeScript toolchain with Lean 4 proof compilation. Syncing that is its
own project; the drift is documented so it is a decision, not a surprise.

## What is next

- Plugin install end-to-end on a fresh session
- Headless behavior verification once a paid plan activates CLI auth
- The statechart sync decision
- Squash history, push, PR

The branch is `feat/local-desktop-parity`. The audit trail is in the repo.
Everything claimed above is reproducible from the scripts and tests in it.
