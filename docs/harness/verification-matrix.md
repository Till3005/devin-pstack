# Verification matrix — every mapping, behaviorally tested

*2026-12-01. Cost-controlled: structural tests are zero-cost; behavioral
tests use the free SWE-2.1 tier or single minimal sessions.*

*2026-12-03: first live cloud-lane verification ran inside a real Devin
Cloud session (`8714671f4a44403cb987cf5de1faccd0`). Rows marked with
that session tested real tool responses, not documentation. The full
enumerated catalog is in [cloud-tool-surface.md](./cloud-tool-surface.md).*

## Surfaces — all PASS

| Surface | Test | Result |
|---|---|---|
| Desktop local | zero-auth install, 62 skills + 2 agents symlinked, hot-reload observed live in-session | PASS |
| CLI | `auth status` logged in, `models list` full SWE-2.1 family | PASS |
| CLI headless | `--print` with swe-2-1-low returned exact `HEADLESS-OK` | PASS |
| Local unattended | launchd job fired in <20s, woke headless session, model wrote exact file `LAUNCHD-E2E-OK` | PASS |
| Cloud execution | `--cloud --print` returned exact `CLOUD-OK` | PASS |
| Cloud plugin load | cloud session lists `swarm, poteto-mode, poteto-help` | PASS |

## Capability mappings — all PASS

| Mapping (router) | Test | Cost | Result |
|---|---|---|---|
| fan-out → same-machine subagents | parallel workers, isolated outputs, zero cross-contamination | free (in-session) | PASS |
| durability → launchd + headless | full chain with proxy baked into runner | free tier | PASS |
| memory → local sessions.db | schema-probed recall found real session, 336 matches, zero secret leakage | zero | PASS |
| fleet → macOS + Docker Linux | alpine container ran; `/tmp` mount constraint documented | zero | PASS |
| isolation → git worktree | worktree add/remove cycle | zero | PASS |
| isolation → seatbelt | sandbox-exec profile executed | zero | PASS |
| PR loops → gh | `gh api` read against live repo | zero | PASS |
| wake health → caffeinate | primitive run | zero | PASS |
| cloud children → `--cloud` sessions | session executed remotely | minimal | PASS |
| cloud git tools → `git_view_pr` / `git_pr_checks` | real data on cli/cli#15213; commit hash and 7 check names matched GitHub ground truth | one cloud session | PASS (session 8714671f, 2026-12-03) |
| cloud children → nested `devin_session_create` | lite child created, `notify_on_response` arrived, `sentinel.txt` output read back independently | 0.0 ACU recorded | PASS (session 8714671f, 2026-12-03) |
| cloud heartbeat → `devin_reminder_manage` RRULE `COUNT=1` | one-shot reminder fired ~1 min after schedule as an automation message in-session | one cloud session | PASS (session 8714671f, 2026-12-03) |
| automations → `devin_automation_manage` | create → read → delete → 404 round-trip | one cloud session | PASS (session 8714671f, 2026-12-03) |

## Environment prerequisites discovered (machine-specific, documented)

1. TUN proxy machines: CLI needs `HTTPS_PROXY`; launchd runners bake it at install time (implemented, tested).
2. Workspace trust: interactive trust once per directory, or `--respect-workspace-trust false` flag (runner already uses it).
3. Docker on macOS does not share `/tmp` — bind-mount workspace paths.

## Honest edges

- Multi-model arena quality across swe variants: not cost-tested (would need paid lightning tiers for the interesting axis).
- Cloud behavioral depth: the 2026-12-03 session closed the documentation-match gap for nested child fan-out, reminder wake, automation CRUD, and read-only git tools. Still open: mutating git tools (`git_take_over_pr`, `git_comment_on_pr`, `git_stack`), existence-verified only — cheapest close is a disposable repo and PR; `run_workflow` execution, parameters confirmed (`script_path`, `workflow_name`, `run_id`) but never run — cheapest close is one trivial two-stage workflow; Slack delivery, the `slack` tool exists but the test session was not connected — cheapest close is an org Slack sandbox.
- Cloud `devin_mode` set is two-layer: a 422 rejection enumerates the schema enum (9 values: `normal`, `fast`, `fusion`, `lite`, `ultra`, `fast-ultra`, `swe-2-medium`, `swe-2-high`, `swe-2-max`), but account availability is narrower — `swe-2-medium` was rejected "not available for this user" with only the six non-swe-2 modes listed on the verified account. The tool's own doc enum (`swe-2-flash-*`, `swe21-*`) matches neither server list; server error text is the only authority. Mode cost ordering remains unfalsified — acceptance is verified, ordering is not.
- benny automations: Slack-integrated surface, untested here for lack of an org Slack setup. The pack itself documents both lanes (launchd-triggered locally), so treat it as unverified rather than cloud-only.
