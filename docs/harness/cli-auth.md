# CLI auth: SOLVED — it was the proxy all along

**2026-12-01 resolution**: every auth failure in this document traced to one root cause — the machine's TUN-mode proxy (Clash Verge, fake-ip `198.18.x.x`) routing Devin domains DIRECT. The fix is one environment variable:

```bash
export HTTPS_PROXY=http://127.0.0.1:7897  # Clash Verge default mixed port
```

With it: `devin auth status` → Logged in; `devin models list` → full SWE-2.1 family; `devin --print "..." --model swe-2-1-low` → real headless execution verified end-to-end (`HEADLESS-OK`). The full unattended chain is verified: a launchd job installed by `scripts/local_schedule.py` fired within 20 seconds, woke a headless session with the proxy baked into the runner, and the model produced the exact file side effect (`LAUNCHD-E2E-OK`). The "paid plan required" server response was accurate for the lightning/paid tiers but the standard SWE-2.1 family is marked Free and runs.

Two further gates for headless operation, both solved:
1. **Workspace trust**: headless refuses untrusted directories. Establish trust once by starting `devin` interactively in the directory and confirming the trust prompt, or set `skip_workspace_trust: true` in the user config (`~/.config/devin/config.json`) — verified working on 3000.17.16. The `respect_workspace_trust` config key named by the CLI's own error takes no effect in user or project config, and a project-level key cannot help anyway: an untrusted workspace's config is not read.
2. **Proxy env in launchd**: launchd jobs do not inherit shell environment, so `scripts/local_schedule.py` payloads on proxy-dependent machines must export `HTTPS_PROXY`/`HTTP_PROXY` inside the runner script or the wake will fail on network. See the playbook notes.

The earlier investigation below is kept for reference — its per-flow detail is accurate, but the root-cause conclusion (account-system mismatch, paid-plan wall) is superseded.

---

# CLI authentication: diagnosis and decision guide

This page records the full diagnosis of Devin CLI authentication on a
Windsurf-enterprise-flavored account (December 2026), so users do not have
to re-derive it. CLI auth matters only for the unattended enhancement tier
(launchd-triggered headless sessions). Everything in the plug-and-play
tier works without it.

## The three login paths, tested and compared

| Path | Result on a Windsurf-flavored account | Verdict |
| --- | --- | --- |
| Menu 1: "Log in with browser" (app.devin.ai PKCE) | Browser shows success, `credentials.toml` is written, but every CLI operation reports `Not logged in`. The token is rejected before any plan check. | **Dead end.** The consumer Devin flow does not issue tokens this account's backend accepts. |
| Menu 2: "Paste a token manually" | Same failure shape as menu 1 — the flow targets the same consumer backend. | **Dead end** for this account flavor. |
| Menu 3: "Log in with Windsurf for Enterprise" then "Log in with Windsurf" | Authentication **succeeds**. Credentials are written as a proper `devin-session-token$<jwt>`. Verification then fails with: `The Devin CLI requires a paid plan (current plan: Free)`. | **Correct path.** The only flow that produces a valid session token for Windsurf-flavored accounts. |

## Root cause chain

1. Windsurf-flavored accounts authenticate against the Windsurf backend
   (`server.codeium.com` lineage). The consumer browser flow at
   `app.devin.ai` issues tokens that backend validation does not accept,
   which is why "login successful" in the browser was always followed by
   `Not logged in` in the CLI.
2. The enterprise menu option routes through Windsurf PKCE auth and yields
   a valid session token. Authentication is solved by this path alone.
3. The remaining gate is billing, not authentication: headless CLI usage
   requires a **paid Devin plan**. Devin Desktop interactive use and CLI
   headless use are gated differently. A Windsurf subscription is not a
   Devin paid plan.

## What this means for the plugin

- **Plug-and-play tier** (fan-out, verification, recall, interactive PR
  loops, review triage, UI control): unaffected. Zero CLI auth needed.
  This is most of pstack's daily value.
- **Enhancement tier** (launchd unattended, overnight autopilot, babysit
  watchers surviving session close): activates automatically once
  `devin auth status` passes. One-time activation: log in through menu 3
  on an account with a paid Devin plan.
- Nothing in the plugin should ever treat CLI auth as a hard prerequisite.
  `scripts/local_schedule.py probe` reports the state and every
  unattended-capable skill degrades to session-scoped operation.

## Distribution note

`https://cli.devin.ai/install.sh` and
`https://cli.devinenterprise.com/install.sh` currently install the same
binary (verified byte-identical, v3000.15.14). The channel affects
installer behavior, not the binary. Do not reinstall expecting a fix; use
menu 3 on the existing install.
