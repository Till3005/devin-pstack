# Verification matrix — every mapping, behaviorally tested

*2026-12-01. Cost-controlled: structural tests are zero-cost; behavioral
tests use the free SWE-2.1 tier or single minimal sessions.*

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

## Environment prerequisites discovered (machine-specific, documented)

1. TUN proxy machines: CLI needs `HTTPS_PROXY`; launchd runners bake it at install time (implemented, tested).
2. Workspace trust: interactive trust once per directory, or `--respect-workspace-trust false` flag (runner already uses it).
3. Docker on macOS does not share `/tmp` — bind-mount workspace paths.

## Honest edges

- Multi-model arena quality across swe variants: not cost-tested (would need paid lightning tiers for the interesting axis).
- Cloud behavioral depth beyond smoke (child fan-out inside cloud, reminder loops): verified by tool-name documentation match, not by live runs — each would cost real ACU.
- benny automations: Slack-integrated surface, untested here for lack of an org Slack setup. The pack itself documents both lanes (launchd-triggered locally), so treat it as unverified rather than cloud-only.
