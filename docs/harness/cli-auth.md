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
