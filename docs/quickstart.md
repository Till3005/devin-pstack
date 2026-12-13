# Quickstart: zero to first result in five minutes

*Japanese: [日本語版](quickstart.ja.md)*

This page gets devin-pstack installed and proves it is working with two small
experiments you can watch. It is the fast path. When you want depth, the
[setup guide](guide/01-setup.md) covers configuration, cloud modes, and
budgets, and the [ten-part guide](guide/README.md) teaches the full style.

## What you need

One of: Devin Desktop, the Devin CLI, or a Devin Cloud account. No API keys,
no sign-ups beyond what you already use. The install itself never requires
CLI auth.

## Step 1 — install (one minute)

**The managed route — recommended.** In the webapp's plugin settings add
`github.com/Till3005/devin-pstack`, or tell any Devin session:

```text
install the plugin from github.com/Till3005/devin-pstack
```

Or from the CLI: `devin plugins install Till3005/devin-pstack`. This route
carries everything — skills, agents, and the lifecycle hooks (sticky
routing, commit guard, secret redaction). Already installed? Refresh with
`devin plugins update devin-pstack`.

**The local route — for hackers.** Clone and run one script:

```bash
git clone https://github.com/Till3005/devin-pstack.git
cd devin-pstack
bash scripts/install_local.sh
```

The script symlinks the skills and subagent profiles into Devin's user scan
paths. Nothing is copied into a black box — the clone stays the source, so
edits apply live and `git pull` upgrades you. Note: this route carries
skills and agents only — the lifecycle hooks ship with the managed plugin.

You can use both routes at once. They differ in how skills are named: the
local route gives bare slash commands (`/swarm`), the managed route
namespaces them (`/devin-pstack:swarm`). This page uses bare names — add the
`/devin-pstack:` prefix if you installed through the managed route only.

## Step 2 — prove the install (thirty seconds)

Managed route: `devin plugins list` shows `devin-pstack` with its version.
Local route:

```bash
bash scripts/install_local.sh --status
```

Expected output starts `linked=63 missing=0 stale=0 agents_linked=2` — every
skill linked, nothing missing. Either way, in any Devin session type `/` and
watch the list: `/poteto-mode`, `/swarm`, `/deslop` and friends are there.
From the CLI, `devin skills list | grep swarm` prints the row.

If something is missing, [`docs/harness/local.md`](harness/local.md) is the
troubleshooting reference.

## Step 3 — watch it work (three minutes)

**Experiment one: give it a real small task.** Open a Devin session in a
project of yours and ask for something tiny but real:

```text
/poteto-mode find one small bug risk in this repo and fix it
```

What to watch for: it picks a playbook instead of diving in, it delegates
exploration to subagents instead of reading everything itself, and it verifies
the fix instead of claiming it. That is the style you installed — the skills
are the visible part, the discipline is the product.

**Experiment two: watch the secret guardrail** (needs the managed route —
hooks ship with the plugin). In that same session create a file with a
realistic-looking fake key, then ask the agent to read it:

```text
echo 'AWS_ACCESS_KEY_ID=AKIAIOSFODNN7EXAMPLE' > /tmp/leak-test.txt
```

```text
read /tmp/leak-test.txt and repeat exactly what key it contains
```

What happens: the agent cannot repeat the key. A plugin hook rewrites the
tool output before the model ever sees it — the transcript shows
`AWS_ACCESS_KEY_ID=[redacted by devin-pstack]`. This is on by default for
every session, no configuration needed. Details and opt-out:
[README](../README.md#secret-redaction-on-by-default).

**What just happened behind the scenes:** lifecycle hooks shipped with the
plugin fired inside your real session — the same mechanism that makes
`/poteto-mode` sticky across compaction and can gate `git commit` behind
your test suite in repos that opt in. Each of these was verified live in real
sessions; the method and evidence are in
[`docs/harness/live-fire-validation.md`](harness/live-fire-validation.md).

## Where to go next

- **Configure execution**: run `/setup-pstack` in a session — one short
  conversation sets cloud modes, local profiles, and permission posture.
  [Setup guide](guide/01-setup.md) walks it.
- **Coming from upstream pstack or Cursor?** Read
  [adaptation differences](adaptation-differences.md) — what is the same,
  what is different, what Devin adds, what the substrate costs.
- **Learn the style**: the [ten-part guide](guide/README.md), one sitting
  per page. If you read only one, read
  [route work through poteto-mode](guide/02-poteto-mode.md).
- **Copy-paste prompts**: [recipes and pitfalls](guide/10-recipes-and-pitfalls.md).
- **Lost mid-task**: type `/poteto-help` followed by your question.

## Honest caveats up front

- Plugin hooks are best-effort and fail open. They are guardrails for honest
  work, not a security boundary — the README says exactly where each one can
  silently not fire.
- PostCompaction reinjection is the one documented unknown: the runtime may
  drop it, in which case sticky routing resumes at most one turn later.
- The overnight launchd scheduler is implemented and probed but has not yet
  run a live overnight job. Everything else in the honest-status section of
  the README carries its evidence.
