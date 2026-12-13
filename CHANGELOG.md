# Changelog
All notable changes to this port. Since 1.0.0, versioning follows the port rather than upstream pstack; older entries retain their upstream-tracking `+devin.N` names.

## [1.7.0]

Lifecycle hooks arc, live-verified in real runtime sessions, plus the event-level evidence layer, native-primitive playbook modernization, and the upstream-sync/runtime-drift machine.

### Added
- Sticky poteto-mode routing via lifecycle hooks (UserPromptSubmit/PostCompaction/SessionStart): activates on `/poteto-mode` mention, re-injects on later substantive turns and after compaction, `/poteto-mode off` opt-out, per-session sha256-named state in `$PLUGIN_DATA/sessions` with 30-day TTL (#18)
- Opt-in repo guard hook (PreToolUse/Stop): `.devin/pstack-guard.json` walk-up discovery with `.git` boundary, verify-gated `git commit` interception with the output tail as block reason, dirty-tree stop reminder, fail-open throughout (#22)
- Secret redaction hook (PostToolUse): `updatedToolOutput` rewrites tool results before the model sees them — PEM blocks, AWS/GitHub/GitLab/Slack/Google/Stripe/OpenAI/Anthropic/age/npm/PyPI tokens, JWTs, authorization headers, credential-named assignments; credential-context gating keeps the negative corpus at zero false positives (#25)
- Event-level evidence layer in the local session adapter: `tool_call_state` (typed inputs/outputs/diffs/exit codes/timing), `message_nodes` parent chains, subagent lineage, optional ATIF exports — powering recall, eval, automate-me, show-me-your-work, session-pickup, reflect (#24)
- `scripts/check_devin_runtime.py`: runtime drift probe grading the Devin hook contract VERIFIED/UNKNOWN/DRIFT (#20)
- Upstream synced to pstack 0.15.51 (aa9d1df) with zero functional drift: `/reframe` guide section, Lean-4 verification docs, statechart row update (#19)
- Upstream pin file, drift checker, and weekly upstream-sync workflow (#17); harness-residual vocabulary scanner in the validator covering shipped files including `scripts/` (#16)
- Playbook adoption of native primitives: `/goal` as the zero-install session-scoped wake mechanism, `/fork` + `/steps`/`/revert` for matched eval/arena arms, `/handoff` lane bridging, paired `--sandbox` + autonomous permission mode in `local_schedule.py` with documented headless edit/write limits (#23)
- CI gates for `git diff --check` and the TypeScript suites (#14)
- `docs/comparison-devin-ports.md`: evidence-cited comparison across the devin-port landscape (8187c43, errata 3b80bc4); `docs/harness/live-fire-validation.md`: the artifact-first hook-verification method and its traps

### Fixed
- Plugin-enable and config-key drift defects flagged by the capability audit, including the benny mechanism, `setup-pstack` undocumented assertions, and a dead CLI auth/config key (#21)
- Five audit-found defects: Devin Review triage, plugin key, stale counts, dead devlog, autopilot claim (#15)
- Release human gate encoded: triggers justify, never execute (2b226eb)
- Live verification of all three hooks completed: routing fires with the documented stdin shape and activates in natural interactive sessions (state files hash-correlated to session ids); the guard intercepts a failing-verify commit end-to-end so no commit lands; redaction removes secrets before plaintext enters the transcript. PostCompaction injection remains unit-covered but doc-unverified — the one standing unknown, disclosed in README

## [1.6.0]

Upstream sync plus a deep Devin-adaptation pass — skill text now matches verified Devin behavior.

### Added
- `no-prose` skill: audit agent-facing prose, replace enforceable rules with code/lints/tests, prune the rest by blinded ablation (upstream port)
- eval playbook: preregistration, deterministic-first grading, position/verbosity bias controls, contamination checks, intention-to-treat reporting (upstream methodology merge)

### Fixed
- Cloud merge hole: shipping and autopilot playbooks no longer imply cloud agents can merge — `gh` is unauthenticated in cloud and no `git_*` merge primitive exists; merges route to the human or an authenticated-gh lane (previously an agent could reach for `git_close_pr` and destroy a PR)
- `worker.md` first-line rule is lane-conditional: cloud child briefs never carry bare local paths; load-bearing rules enumerated; free-fleet carve-out explicit
- Cloud brief contracts in swarm/arena/interrogate now carry the three verified warnings: 4000-char transcript cap, gh-unauthenticated, permission-pending boundary
- `opening-a-pr` warns `git_create_pr` requires the hidden `author_user_id` param
- `control-ui` names the real cloud browser tools; `testing_agent` flagged mode-dependent
- `session-pickup` and `recall` sanction reading cloud sessions from the local lane via `cloud_session.py`
- autopilot orphan "root agent's store" reference replaced with verified stores (`memory_sync`, shared files)
- swarm spawn-capability definition corrected per lane; assorted UNPROVEN labels where probing is incomplete

## [1.5.0]

Fleet orchestration capability arc, production-proven, plus a plugin-contract fix.

### Added
- `cloud_session.py`: `send`, `drain`, `discover`, `messages --tail` — the free-fleet control plane
- Free-fleet orchestration doctrine in `cloud-free-workers`: brief template with mandatory wall-clock budget, own-transcript RESULT contract, done-negative terminal state, mid-course correction via `send`, reuse-safety rules

### Fixed
- Root `AGENTS.md` no longer leaks contributor instructions into plugin-user sessions; moved to `.devin/rules/development.md` (issue #2, thanks @suree33)
- `drain` could fail to settle on long transcripts and returned stale prefixes in capped runs; transcript reads are now bounded per poll
- `drain` retries transient network errors instead of aborting

### Changed
- Release policy: trigger-based minimal versioning, documented in `.devin/rules/releases.md`

## [1.4.7]

The zero-quota fleet pattern completes the loop from design to doctrine:
a free-fleet orchestration section went from a three-candidate arena
with cross-judge (convergent consensus: playbook-as-controller, orphan
fleet branch, derived state, dual drive lanes, human-merge gate),
through a manual end-to-end production mission — U1 — to an iterated
contract. Not one new script shipped; every verb already existed, so all
the leverage landed in the text layer.

### Changed
- `cloud-free-workers`: the Free-fleet orchestration section — a driver loop over `cloud_session.py` list/status/drain/send, ops state on a use-time orphan `fleet` branch (DRIVER lease, `fleet.md` dashboard, `missions/` queue-to-done), nonce-exact harvest, derived lifecycle, mark-then-send assignment, and a cheapest-first review pipeline ending at the human merge. The `devin_session_interact` conductor lane stays marked UNPROVEN; capacity numbers stated honestly.
- Fleet facts encoded from the U1 run, where they bite: session reuse is the normal adopt path — parked sessions re-bind via status GET + free-mode gate + roster write, and titles never change on reuse, so the roster mapping is the correlation key (also flagged at swarm's nonce-in-title step); the mission file is the ops record, not the payload — the injectable brief is the body with frontmatter stripped, or the frontmatter displaces `WORKER <nonce>:` from line 1; terminal states are named — `done`, `done-negative` (RESULT: ISSUES with no PR; a falsified premise is a completed mission, never requeued), `failed`; `messages --limit` pages from the head of the event stream (oldest N), noted at the harvest step and in `docs/harness/devin.md`.
- Cloud platform trailer discovery: the platform auto-appends its own provenance — PR #3's commits show `Generated with [Devin]` once plus `Co-Authored-By: Devin AI`, and brief-demanded manual trailers added a second `Co-Authored-By` line — so cloud worker briefs must omit trailer instructions. Which other environments auto-append is UNPROVEN.

## [1.4.6]

The zero-quota loop feeds itself: PR #3, the first production change
written entirely by a human-started free-for-teams worker, lands in the
product its author was built to run — including the worker's own
responses to Devin Review and the fixes adversarial review demanded.
Drain learns to survive the network it polls through, and the verified
cloud capability facts move into permanent skill structure.

### Added
- `cloud_session.py discover <nonce> [--scan N]`: finds the human-started sessions a brief was launched into — scans recent sessions and reads each one's first user-source message for the nonce, so orchestration no longer memorizes session ids. Exact substring match on the decoded message text, so a nonce in a later user message does not match and dict messages compare as JSON; empty or whitespace-only nonces are rejected before any request. Nine regression tests.

### Changed
- `setup-pstack`: a capability-by-mode table (fusion / lite / free-for-teams) encodes the verified facts — `testing_agent` mode-dependence, `run_subagent` absent on every probed surface, the free surface's +9/−2 tool diff and its full skill library — cited to the verification matrix, unprobed modes left blank. Mode-independent facts beside it: `devin_session_interact` as the cloud-side session control plane, `gh` unauthenticated so `git_*` is the sole git plane, and the permission-pending mutation boundary.
- `cloud-free-workers`: an Orchestration subsection — the verified local-driver pattern stays the default; a `devin_session_interact` cloud coordinator is documented as schema-verified but designed-not-yet-proven for unattended fleets; the permission-pending boundary moves into the brief template so unattended workers report a pending grant instead of blocking on it.

### Fixed
- `cloud_session.py drain`: a raw transport drop during the long poll killed the harvest loop — observed twice in production as `ssl.SSLError: UNEXPECTED_EOF_WHILE_READING` escaping mid-read — while the cloud session itself ran unaffected. SSL errors, timeouts, connection resets, and socket-level `URLError`s now count as transient, sleep the normal interval, and retry, capped at 10 consecutive failures with a clear `ApiError`; a successful poll resets the streak. HTTP-level `ApiError` and non-socket `URLError`s still fail fast, and the result reports `transient_failures` when nonzero. Six regression tests.

## [1.4.5]

The cloud capability map goes from partial to near-exhaustive, and the
whole survey cost zero quota: every probe ran inside one human-started
free-for-teams session. The control plane grows a second lever —
`send` injects follow-ups into a running session, so one human start
now carries unlimited programmatic briefing. Drain stops burning its
timeout on finished workers.

### Added
- `cloud_session.py send <id> <text>|--file <path> [--confirm-paid]`: injects a user-source message into an existing session over `POST .../sessions/{id}/messages` — the feed lever for human-started free sessions. Injecting creates nothing but wakes the target into working, so the paid gate rides the session's `selected_devin_mode` (one GET before the POST): `free-for-teams` passes unflagged, any other or absent mode exits 2 unless `--confirm-paid` attests approval — the create gate's philosophy. Verified live: HTTP 200, response is the session object.
- Rounds 3–5 of the zero-quota cloud verification write-back (`docs/harness/`): the free-mode surface enumerated at 135 tools (+9/−2 vs fusion — a real file-editing family plus secret/report tools in, `view_image` and `devin_campaign_manage` out — not a strict superset); the capability-by-mode matrix proven (`testing_agent` in fusion+free and absent lite, `run_subagent` absent from every cloud surface enumerated); free sessions see the full `devin-pstack:` skill library, so zero-quota workers can execute pstack methodology; all six mutating `git_*` tools closed end to end on a disposable sandbox with verbatim schemas (hidden required `author_user_id`, inline review threads, `git_stack` create needs ≥2 PRs); `devin_session_interact` revealed as a session-internal control plane (message/sleep/terminate/archive/get_messages across sessions — orchestration without REST); `threat_search` live, review/billing/schedule/org reads verified, `describe_audio` behavioral, and a permission-pending boundary discovered on shared-file mutations. Durable harness facts recorded: the event stream caps message text at exactly 4000 chars, and `gh` is unauthenticated inside cloud sessions.

### Changed
- `cloud-free-workers` playbook and the swarm skill: a missing `RESULT:` block or a truncated report now nudges through `cloud_session.py send` instead of asking the user, and the brief template budgets reports under the 4000-char cap.

### Fixed
- `cloud_session.py drain`: a finished free session parks in `waiting_for_user` indefinitely — it waits for follow-up input rather than exiting — so drain burned the full timeout after the final message had landed. `waiting_for_user` in `status` or `status_detail` now settles immediately once any devin-source message exists; with none yet the session may just be starting, so drain keeps polling, and `working` is unchanged. Live-verified: the same session went from a 150s timeout burn to a 9.9s one-poll harvest. Regression tests cover all three cases.
- The PR-loops table implied `gh` parity in the cloud lane — corrected: `gh` ships unauthenticated inside cloud sessions, so the `git_*` tools are the sole cloud git control plane.

## [1.4.4]

Cost control becomes structure instead of convention. A fusion-default
session burned plan quota unnoticed, so the scripts now carry hard
gates ahead of any network call and every skill that can spend quota
carries the same inviolable approval contract. The free-session story
is told honestly: no script can start one — the server rejects every
API, CLI, and pty start — so the zero-quota pattern is human-started
workers whose results automation drains over the read-only v3 API.

### Added
- `cloud_session.py drain <id> [--timeout N] [--interval N]`: polls status until the session settles or times out, then prints the final assistant message(s) — the read-back lever and worker result contract. Verified live against a suspended session.
- `cloud-free-workers` playbook (the 25th): the compliant zero-quota fan-out — the human opens free sessions in the webapp/Desktop picker (Pro 2 / Max 4 concurrency caps), automation prepares nonce-titled briefs and drains results; registered in poteto-mode's list, poteto-help routing, and README/guide counts.
- The inviolable cost-approval contract across poteto-mode, swarm, arena, the playbooks, setup-pstack, and the execution router: `ask_user_question` presents cost classes (free SWE-2.x, concurrency-capped, human-started only, versus the paid `devin_mode`s) before any quota spend; `pstack-models.md` entries count as the pre-approved envelope that unattended operation must name with caps. Silent defaults are never an approval.

### Changed
- `cloud_session.py create`: hard gates — an explicit user-chosen `--mode` is required (the silent lite default is gone) and the call refuses without `--confirm-paid`, gated before auth so no request is ever sent. Error paths verified firing before any network call.
- `cloud_free_session.py` renamed `cloud_pty_session.py`: explicit `--model` required, SWE-2.x names only. Its real niche stands — the pty-driven `/model` picker is the only programmatic path to SWE-2.x cloud models, which the v3 API rejects outright.

### Fixed
- The v1.4.3 free-mode-automation premise is corrected plainly: `cloud_free_session.py` never created free sessions — it creates paid `swe-2-*` preview sessions (`selected_devin_mode: swe-2-*`, not the human-started `free-for-teams`), and the server rejects every scripted free-mode start. The rename removes the false claim from the name; corrections propagated through swarm, the execution router, setup-pstack, the verification matrix, and `docs/harness/devin.md`, with the 1.4.3 entry carrying a dated correction blockquote per the 1.4.1 convention and tagged history left intact. No free claims remain anywhere.

## [1.4.3]

> **Correction (2026-12-03, same day):** the premise below is dead.
> `devin_mode: null` is not proof of a free session — paid SWE-2.x
> preview sessions read back that way too, distinguished by
> `selected_devin_mode: swe-2-*` versus `free-for-teams`. Free sessions
> can only be started by a human from the webapp/Desktop/Slack/Teams/
> mobile picker; the server rejects every API, CLI, and pty start, so
> `cloud_free_session.py` creates paid sessions, never free ones. The
> script was later renamed `cloud_pty_session.py` — the `free` in the
> old name was the false claim made flesh. The real zero-quota pattern
> is human-started free workers: the user opens
> the sessions, automation prepares briefs and drains results via the
> new `cloud_session.py drain` subcommand — see the
> `cloud-free-workers` playbook (the 25th), and corrections in the
> execution router, swarm, and `docs/harness/devin.md`.

The zero-quota cloud lane is real: `cloud_free_session.py` opens
free-mode cloud sessions by driving the interactive picker's `/model`
selection under a pty — the only path that creates them, since the v3
API rejects free mode and `devin --cloud -p --model` silently ignores
the flag. Verified live on devin 3000.16.11: a run on "SWE-2 Flash
Medium (Preview)" round-tripped a sentinel, and the session reads back
`devin_mode: null` via `cloud_session.py` — the signature that no paid
mode was billed.

### Added
- `scripts/cloud_free_session.py`: `run --prompt|--prompt-file [--model "SWE-2 Flash"|"SWE-2.1"] [--timeout N] [--quiet-secs N] [--dry-run]`. Spawns `devin --cloud` under a pty, answers the terminal queries the TUI blocks on (`ESC[6n`, `ESC[?u`, `ESC[c`), sets the capability via the verbatim `/model <display name>` form with an arrow-picker fallback for older CLIs, and sends the prompt only after `✓ Capability set to <name>` is observed with no `Could not change the devin_version` unwind — a wrong-model session burns real quota. Paid modes are rejected up front. Turn completion rides the TUI's `OSC 7501` state transitions (idle after working) with a `--quiet-secs` fallback; `--dry-run` confirms the capability without spending a turn.
- `tests/test_cloud_free_session.py`: 36 tests covering the pty driver, terminal-query answers, capability confirm and unwind handling, and the completion heuristics. 101 tests total across the suite.

### Changed
- `docs/harness/devin.md`: the two cloud levers documented as complementary — `cloud_session.py` speaks the v3 API and creates only paid-mode sessions; `cloud_free_session.py` creates the free-mode sessions the API cannot. The measured TUI mechanics are recorded: the terminal queries the driver must answer, verbatim `/model` display names over arrow-driving, and `OSC 7501` as the completion signal.

## [1.4.2]

Claims get audited against the systems they describe: the published
"lite is free" reading is retracted and the real billing model is
documented, `cloud_session.py` paginates the way the v3 API actually
behaves, and `local_sessions.py` reads session history as the forest
it is. Round 2 of the cloud depth write-back lands verified tool
details across the matrix and the capability catalog.

### Added
- `local_sessions.py` `list` subcommand: enumerates the most recent N sessions (`--limit`, `--days`, same workspace flags as `search`) with id/title/workspace/timestamps/message_count, so surveys need no seed query.
- Round-2 cloud depth write-back in `docs/harness/cloud-tool-surface.md`: `run_workflow` verified executing with full parameter shapes (script format, `agent()` signature with per-phase modes, `workflow_completion_notification`, per-phase ACU rollup); `memory_sync` git-checkout data model; `testing_agent` mode-dependence; session search/insights; task CRUD; `generate_image` params; `html_artifact` two-step templates.

### Changed
- `cloud_session.py`: strict envelope validation — a dict response lacking `items` raises `ApiError` naming the envelope keys instead of rendering as a misleading empty list.

### Fixed
- The v1.4.1 "lite is free" claim is retracted: `acus_consumed` is the enterprise meter, and self-serve plans do not meter in ACU at all — they draw plan quota then on-demand credits. Free cloud sessions exist but are interactive-only (the picker's SWE-2.x entries with concurrent quota); the v3 API cannot create free-mode sessions. Corrected in the changelog, matrix, setup guide, execution router, and `setup-pstack`.
- `cloud_session.py`: real v3 pagination — `first`/`after` replace the `limit` parameter the server silently ignored; `messages` and `list` follow cursors until the requested limit with a stuck-cursor guard, and `has_next_page` reflects the server.
- `local_sessions.py`: `get`/`search` read only the session's main chain — `message_nodes` is a forest whose subagent chains re-record the shared prefix, inflating kickoffs ~5x; walk `parent_node_id` from `main_chain_id`, falling back to all nodes when the head is unknown. Workspace-scoped search with zero results prints a parent-workspace hint to stderr while stdout stays pure JSON.

## [1.4.1]

> **Correction (2026-12-03, same day):** the "0.0 ACU" readings below were
> reported as evidence that lite cloud sessions are free. They are not.
> `acus_consumed` is the enterprise meter; self-serve plans do not meter in
> ACU at all, so a 0.0 reading proves nothing. Lite is a paid mode that
> draws real plan quota. The only zero-cost cloud sessions are the
> interactive picker's SWE-2.x entries ("Free (powered by SWE-2)"), which
> the v3 API cannot select.

The cloud lane meets reality for the first time: a live verification
pass writes PASS rows into the harness matrix, catalogs the 121 tools
a cloud session actually exposes, and yields a v3-API control plane
that opens lite-mode cloud sessions at 0.0 ACU.

### Added
- `cloud_session.py`: v3 API control plane — create, status, messages, and list for cloud sessions, including lite-mode sessions at 0.0 ACU; fixes the silently-ignored CLI `--model` trap.
- `docs/harness/cloud-tool-surface.md`: the 121-tool capability catalog from a live cloud probe; the two-layer mode reality documented.
- `dogfooding-a-skill` playbook, the 24th: execution as the executability proof.
- `statechart`: live progress reporter — file-level events to stderr, TAP stdout untouched.
- `watch-pr`: TLA+ regression specs committed — QueueMachine, StackWalk, Classify, and a reachability probe; 49,408 states verified clean.

### Changed
- `control-ui` names real tools, probes capability before acting, and gains a playwright fallback lane.
- `statechart` gains reachability-probe guidance; the verification matrix carries the first live cloud-lane PASS rows.

### Fixed
- `recall` retries the parent workspace on empty results; the install script reports already-linked counts.

## [1.4.0]

Budgets resolve to real model values on both lanes: cloud execution
steps a verified cost ladder, and local fan-out pins free-tier SWE-2.1
reasoning levels through subagent profiles. The `devin_mode` surface is
fully enumerated against the v3 session-creation API.

### Added
- `setup-pstack`: evidence-backed budget-to-model mapping. `large`, `medium`, and `small` budgets now write effectual config on both lanes — cloud steps the cost ladder `ultra` > `normal` > `fast` > `fast-ultra` > `lite`; local generates profiles whose `model:` field pins SWE-2.1 reasoning levels or detected slugs, verified against the CLI's subagent profile parser.
- Free-tier fan-out on the local lane: the SWE-2.1 family is Free at every reasoning level, so a `small` budget pins `swe-2-1-low` for zero-cost subagents. `local_model_policy` records `pinned (<model id>)` when a profile pins a model.

### Changed
- `setup-pstack`: `fusion` is a panel-diversity routing mode, not a cost rung — budgets neither step onto it nor off of it. `adaptive` is a `devin models` router id, valid under local profile pinning and never under `cloud_modes`. Session-global `agent.subagent_model` is documented as off-limits — it cannot express per-role tiers.

### Fixed
- The `devin_mode` surface is aligned with the v3 session-creation API: the probe and docs enumerate all nine enum values including `swe-2-medium`, `swe-2-high`, and `swe-2-max`; `arena` drops the contradicted no-slugs claim; the ladder ordering is annotated as pstack's convention, with `fast-ultra`'s placement honestly unverified.

## [1.3.1]

`watch-pr` survives the failures a launchd watcher actually meets,
`deslop` reviews committed history without editing it, and the Lean
extractor's batched path honors its environment contract.

### Added
- `watch-pr`: GitHub Enterprise hosts parse and route through `gh --hostname`.
- `deslop`: committed-range review (`git diff v1.2.3..HEAD` against a tag or ref) and review-only reporting on committed history or others' code instead of editing HEAD.
- `interrogate`: single-reviewer fallback in the local lane; it no longer forces arena reads.

### Changed
- `deslop` judges guards by what the type system requires, not just runtime reachability — a runtime-dead guard can still be load-bearing for type narrowing. Prose, markdown, and generated files are declared out of scope up front.
- `extractFactsBatch` validates `STATECHART_LEAN_REPLAY` per theorem and runs `STATECHART_LEAN_EXTRACT_CMD` once per theorem, matching the single-extraction contract; `extractFacts` is a thin delegate. 94/94 hermetic lean tests.

### Fixed
- `watch-pr`: cyclic PR stacks are detected with a visited set and surface as a verdict instead of looping into `RangeError`.
- `watch-pr`: a hung `gh` query is killed after 30s and the deadline races in-flight queries, so `--timeout` holds on a stalled network.
- `watch-pr`: spawn failures (missing `gh`, broken `PATH`) wrap into verdicts instead of raw stack traces.
- `watch-pr`: a PR with zero checks configured reads as no-CI and can reach READY; only unknown read failures fail closed. 64/64 tests including ten regressions.

## [1.3.0]

The local lane now watches pull requests itself, and the statechart
pipeline's dual formal verification is proven end-to-end on both TLA+
and Lean 4, live toolchains included.

### Added
- `watch-pr`: the local lane's PR-watching state machine — dependency-free Node ≥22.18, one PR, a connected stack, or an immutable queued stack; GraphQL check-rollup and review-thread classification; retries, timeouts, NDJSON events. 54/54 hermetic tests plus live verification against merged, open, and checkless PRs on GitHub. The shipping, autopilot, opening-a-pr, and babysit playbooks invoke it in local lanes.
- Lane-independent stacking rule in `opening-a-pr` and a concrete `gh api` reply pattern in `babysit`; `arena` overlaps judging with the parent's read; `recall` treats untagged threads as unfinished.
- Complete bodies for five principle skills (`exhaust-the-design-space`, `guard-the-context-window`, `migrate-callers-then-delete-legacy-apis`, `encode-lessons-in-structure`, `laziness-protocol`), whose upstream texts are fragments.
- Contributing guide, security policy, pull-request template, and issue templates.
- README identity block, live badges, hero promo, and a 24-second showcase video; release assets ship only after passing the quality bar they claim.

### Changed
- `poteto-help` routing reflects the Lean 4 statechart surface and the full `reframe` wording.
- `docs/harness/other-harnesses.md` rewritten against the port's real Devin mechanisms.
- `route_execution` no longer blocks fan-out when subagent status cannot be probed outside a session; explicit negative results still block.
- Statechart package renamed to `@devin-pstack/statechart`; the `tla2tools` pin aligned with the pipeline's own v1.7.4.
- Validator coverage extended: `docs/harness` scanning, never-loading skill paths, `node_modules`-aware link checking.

### Fixed
- Incorrect skill-installation paths in `reflect` and the authoring playbook (`~/.config/devin/skills` is the scan path), plus stale references to removed upstream surfaces.
- `worktree-audit` now scans the real `~/.local/share/devin/cli/summaries` history.
- The statechart symlink-chain launcher test on macOS, and corpus-test temporary-directory leaks.

### Removed
- `probe_devin_mcp`, superseded with the MCP lane; the nonfunctional `.cursor-plugin` manifest; unreferenced upstream marketing assets.
- The in-repo devlog series (`docs/devlog/`); build-in-public content lives outside the repo.

## [1.2.0]

First behaviorally verified stable release: every surface and capability
mapping tested end-to-end on a real machine, at zero or minimal cost.

### Added
- Proxy support in the durability layer: `scripts/local_schedule.py` bakes `HTTPS_PROXY` into launchd runners at install time (`--proxy` to override) — unattended execution now works on proxy-dependent machines.
- Five behavioral tests for the installer in an isolated HOME: full linkage, idempotency, status counts, safe uninstall, collision protection; `--status` reports agents.
- `docs/harness/verification-matrix.md`: every surface and mapping with test method, cost, and result.
- Validator enforcement for cross-skill links (`validate_cross_skill_links`).
- AGENTS.md rule table: invocation-time correctness and verify-before-mass-edit rules.

### Fixed
- CLI auth root cause: TUN-mode proxy routing Devin domains DIRECT explained every failure previously attributed to account systems or plan walls. `HTTPS_PROXY` unlocks auth, models, headless, and `devin plugins update`.
- Eight skills referenced the execution router through paths unresolvable at invocation time; sibling-relative form now verified in every install layout.
- Profile names resolve against what the session exposes (bare vs `devin-pstack:`-namespaced per install mode); `setup-pstack` detects instead of hardcoding.
- `poteto-help` install and namespace framing inverted relative to the zero-auth reality.
- `recall` dropped the `<plugin-root>` concept; end-to-end verified against the real session database.
- Capability matrix rewritten for the full-local architecture; setup guide leads with zero-auth install; truncated overnight-guide sentence repaired.

### Verified end-to-end
- Desktop local: zero-auth install, hot-reload, fan-out isolation. CLI: auth, headless `HEADLESS-OK`. Unattended: launchd job to exact file side effect in under 20 seconds. Cloud: `--cloud` execution `CLOUD-OK` plus plugin skills visible inside cloud sessions.

## [1.1.0]

### Added
- Full-local architecture: `cloud-native` for cloud sessions, `local-full` for every local session, `blocked` reserved for physical impossibilities (lid-closed execution, Windows coverage). No cloud dependency in any local lane.
- Plug-and-play tiering: everything inside a Desktop session works at install time; launchd-based unattended execution is an enhancement that activates when CLI auth is detected and degrades to session-scoped operation otherwise.
- Local durability layer (`scripts/local_schedule.py`): launchd jobs running `caffeinate devin -r <session> -p` headlessly.
- Isolation ladder: git worktrees by default, seatbelt sandbox or Docker containers for stronger isolation; Docker doubles as Linux fleet lanes.
- Local execution router (`scripts/route_execution.py`), runtime probes, plugin validator, CI validation workflow, and a read-only local session memory adapter.
- `reframe` skill ported from upstream; upstream `statechart` synced to the Lean-4-capable TypeScript toolchain.
- Docs: `docs/harness/local.md`, `docs/harness/cli-auth.md` (three-path login diagnosis), devlog in `docs/devlog/` (extracted from the repo in 1.3.0).

### Changed
- `poteto-mode`, `swarm`, `arena`, `interrogate`, `how`, and `no-comments` fan out through `run_subagent` locally with per-writer isolation.
- `setup-pstack` separates cloud agent modes from local subagent profiles.
- Autopilot, babysit, autonomous-run, benny, fleet, and PR playbooks use local launchd scheduling, gh loops, and Docker lanes; they never block on missing cloud access.

### Removed
- The `cloud-via-mcp` lane and the `.mcp.json` declaration. Local sessions do not proxy cloud control.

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
