<p align="center">
  <img src="assets/logo.png" width="160" alt="devin-pstack — the poteto otter">
</p>

<h1 align="center">devin-pstack</h1>

<p align="center">
  <b>Lauren Tan's <a href="https://github.com/cursor/plugins/tree/main/pstack">pstack</a> engineering skills, re-derived for <a href="https://devin.ai">Devin</a>.</b><br>
  <sub>Install once — every Devin session works in her style: deliberate sub-agents, unslopped prose, verified claims.</sub>
</p>

<p align="center">
  <a href="https://github.com/Till3005/devin-pstack/releases"><img src="https://img.shields.io/github/v/release/Till3005/devin-pstack?display_name=tag&color=24292e" alt="release"></a>
  <a href="https://github.com/Till3005/devin-pstack/actions/workflows/validate.yml"><img src="https://img.shields.io/github/actions/workflow/status/Till3005/devin-pstack/validate.yml?branch=main&label=validate" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue" alt="MIT license"></a>
</p>

<p align="center">
  <a href="CHANGELOG.md">Changelog</a> ·
  <a href="docs/harness/verification-matrix.md">Verification matrix</a>
</p>

<p align="center">
  <i>Unofficial community port — not affiliated with Cognition or Cursor.</i><br>
  <i><a href="README.ja.md">日本語版 README</a></i>
</p>

---

## What is this?

[pstack](https://github.com/cursor/plugins/tree/main/pstack) is Lauren Tan ([@poteto](https://github.com/poteto))'s public set of agent skills for Cursor — 60 skills encoding how she works: fan-out sub-agents, adversarial review, slop removal, "prove it works" verification, and a set of named engineering principles.

**devin-pstack is not a find-and-replace port.** In a Cloud session it uses cloud-native tools unchanged. On Devin Desktop it is a **full-local** system: subagent fan-out with worktree isolation, launchd-scheduled headless sessions for unattended and overnight runs, Docker/seatbelt isolation, gh-driven PR loops, and local session recall — with no cloud dependency. `blocked` is reserved for physical impossibilities (lid-closed execution, Windows platform coverage) and cloud-resident resources (cloud session history, cloud agent modes), which only a cloud session itself can reach.

## Start here

- **New to devin-pstack?** The [five-minute quickstart](docs/quickstart.md) — install, prove it works, watch the guardrails fire in your own session.
- **Coming from upstream pstack or Cursor?** [Adaptation differences](docs/adaptation-differences.md) — what stays the same, what Devin adds, what the substrate costs.
- **Want the full style?** The [ten-part guide](docs/guide/README.md). **Lost mid-task?** Type `/poteto-help` in any session.

## Why run pstack on Devin?

Devin gives these skills capabilities they never had on Cursor:

| Capability | devin-pstack on Devin | Upstream Cursor shape |
|---|---|---|
| Same-machine inner loop | `run_subagent` workers explore, edit, verify, and control local UI in Desktop | Shared workspace subagents |
| Isolation | Worktrees by default; seatbelt sandbox or Docker containers when stronger isolation is needed | Manual worktree management |
| Cross-platform verification | `fleet` covers macOS native plus Linux lanes in Docker; Windows is a stated coverage gap | Single-machine only |
| PR watching | Interactive `gh` loops in-session, or launchd-installed watchers that resume the session headlessly for unattended drive-to-merge | `watch-pr` polling scripts |
| Review triage | `gh api` review comments plus local triage loop | Bugbot scraping heuristics |
| Long-running work | launchd LaunchAgents running `caffeinate devin -r <session> -p` headlessly — built for overnight autopilot while the Mac is awake; a live overnight run is still unproven | `/loop` timer prompts |
| Local recall | Read-only Desktop session database adapter, schema-probed and workspace-scoped | Transcript globbing |

See [`docs/harness/devin.md`](docs/harness/devin.md) for the full adaptation table.

## Install

Pick your surface. Every path is zero-config after install: skills appear as bare slash commands (`/swarm`, `/poteto-mode`, ...) and work inside the session with nothing else to connect.

| Surface | Install | Notes |
| --- | --- | --- |
| **Devin Desktop** | `bash scripts/install_local.sh` from a clone, or tell Devin: `install the plugin from github.com/Till3005/devin-pstack` | The script symlinks skills + subagent profiles into Devin's user scan paths — no CLI auth needed, edits apply live. The plugin route installs from GitHub at account level. |
| **Devin CLI** | Same `bash scripts/install_local.sh` | Same scan paths serve CLI sessions. Running sessions themselves requires CLI auth; installing skills never does. |
| **Devin Cloud** | In the webapp, add the plugin from `github.com/Till3005/devin-pstack` | Cloud sessions load the managed plugin; cloud-native lane behavior is unchanged upstream semantics. |
| **Webapp** | Same as Cloud — the webapp **is** where account plugins are managed | One click, org- or account-scoped. |

Verify any local install: `devin skills list | grep swarm` and `bash scripts/install_local.sh --status`.


## Quick start

| You say | What happens |
|---|---|
| `/poteto-mode ship this` | Runs the shipping playbook: draft-free PR, CI watch, review triage |
| `/swarm refactor the auth layer` | Chooses local or cloud workers by capability, drains them, returns one report |
| `/interrogate this design` | Multi-angle adversarial review before you commit to it |
| `/deslop` | Strips agent slop (dead comments, hedged prose, churn) from the diff |
| "babysit PR 123" | The babysit playbook (inside `/poteto-mode`): gh polling in the open turn, launchd watching unattended |
| `/ketchup` | Plain-words recap of what changed since you last looked |

## Sticky routing

`hooks.json` at the repo root registers a small command hook (`scripts/hooks/pstack-routing.mjs`, dependency-free Node) on `UserPromptSubmit`, `PostCompaction`, and `SessionStart`. It makes `/poteto-mode` sticky: once you invoke it — as `/poteto-mode` or `/devin-pstack:poteto-mode`, both install layouts work — the hook re-injects a short "poteto-mode is active" reminder on later substantive turns and after context compaction, so the mode survives instead of silently falling off.

- **Opt out** with `/poteto-mode off` (or "stop poteto-mode") — routing stays off until you invoke it again. Casual turns ("thanks", "ok") never trigger reinjection.
- **Mentioning the token activates it:** activation keys on the literal `/poteto-mode` token in your prompt, so asking *about* the command ("should I use /poteto-mode here?") also turns routing on — and mentioning `off` opts out. Re-invoke to re-activate; this is deliberate simple semantics, not a mind-reader.
- **State** lives in `$PLUGIN_DATA/sessions` when the runtime provides it, else `~/.local/share/devin/devin-pstack/sessions` (`%APPDATA%\devin\devin-pstack\sessions` on Windows): one hashed mode-0600 file per session, 30-day TTL cleanup.
- **Configure or disable** in `~/.config/devin/devin-pstack.json`: `{"version": 1, "routingMode": "manual-sticky"}` (default), `"auto"` (auto-activates on any non-trivial prompt, not just engineering ones), or `"off"` (hook emits nothing).
- **Caveats:** plugin hooks are best-effort and fail open — if the hook errors, the session simply continues without reinjection, so don't rely on it for hard guardrails. The runtime probe (`scripts/check_devin_runtime.py`) verifies the hook contract against the installed Devin docs on every local validation; one open item it tracks: the docs scope `additionalContext` injection to `UserPromptSubmit`/`SessionStart`/`PostToolUse` but don't list `PostCompaction`, so post-compaction reinjection may be dropped by the runtime — if it is, the mode still re-activates on your next substantive prompt (that path is documented behavior), at most one turn later.

## Repo guard (opt-in)

`hooks.json` also registers `scripts/hooks/pstack-guard.mjs` on `PreToolUse` (shell tools) and `Stop`. Plugin hooks fire in every session where the plugin is installed, so this one is a **universal pass-through** — exit 0, no output — unless the repo being worked in opts in with `.devin/pstack-guard.json`:

```json
{
  "version": 1,
  "verify": "python3 scripts/validate_plugin.py && python3 -m unittest discover -s tests",
  "guardCommit": true,
  "stopReminder": true,
  "verifyTimeoutSeconds": 120
}
```

- **`guardCommit`** runs `verify` at the repo root before any `git commit` attempted through `exec` or `write_to_process`. A failing or timed-out verify blocks the commit and hands the agent the output tail; a pass is silent. This repo dogfoods the config above — measured at ~4.5s here, so keep `verify` fast or the commit path feels it.
- **`stopReminder`** emits a best-effort `additionalContext` reminder when the agent stops with uncommitted changes in an opted-in repo. It never blocks stopping: the docs warn a blocking Stop hook can loop the agent, and a fail-open reminder carries the same information without the risk. Docs list `additionalContext` for `UserPromptSubmit`/`SessionStart`/`PostToolUse` but not `Stop`, so treat the reminder as advisory — if the runtime drops it, nothing breaks.
- **Scoping:** discovery walks up from the project directory to the first `.devin/pstack-guard.json` and never crosses a `.git` boundary — a parent repo's config cannot leak into a nested repo, and repos without the file see nothing at all.
- **Matching:** `git commit` is detected as a shell command segment, not a substring — `echo "git commit"` passes while `git -C x commit`, `sudo git commit`, and `sh -c "git commit"` are caught. Aliases (`git ci`), helper scripts, and option-bearing wrappers (`xargs`, `nice`) are not detected — this gates the normal commit path, it is not a sandbox.
- **Same fail-open caveat as the routing hook:** any internal error exits 0 silently. It is a guardrail for honest work, not a security boundary.

## Secret redaction (on by default)

`hooks.json` registers `scripts/hooks/pstack-redact.mjs` on `PostToolUse` for the tools that surface externally-sourced text (`read`, `exec`, `get_output`, `write_to_process`, `notebook_read`, `grep`, `webfetch`, `mcp_read_resource`, `mcp_call_tool`, `mcp__*`). When a tool result contains high-confidence secret shapes, the hook emits `hookSpecificOutput.updatedToolOutput` — the runtime replaces the result before the model reads it, so the secret never enters context, transcripts, or downstream tool calls. The model sees `KEY=[redacted by devin-pstack]` where the value was.

- **What it catches:** PEM private-key blocks, AWS `AKIA`/`ASIA` key IDs, GitHub/GitLab/Slack/Google/Stripe/OpenAI/Anthropic/age/npm/PyPI tokens, JWTs, `Authorization: Bearer|Basic` headers, and `KEY=value`/`key: "value"` assignments whose key names a credential (`SECRET|TOKEN|PASSWORD|CREDENTIAL|*_key` compounds, camelCase included). Generic long base64/hex values only count inside credential-ish file contexts (`.env`, `*.pem`, `~/.aws/*`, `~/.ssh/*`, …).
- **Precision over recall, on purpose:** values that look like code (`process.env.X`, `computeFallback()`), placeholders (`your-secret-here`), paths, URLs, public keys, and short or single-alphabet values pass through. A missed secret is the pre-hook status quo; a false positive corrupts content the model needed. The negative corpus in `tests/test_pstack_redact.py` holds the false-positive rate at zero on realistic source, config, and prose; the scan of a 1MB non-secret result measures ~15ms.
- **Opt out** in the same user config as routing, `~/.config/devin/devin-pstack.json`: `{"version": 1, "redaction": false}` (or `"redaction": "off"`). Redaction only protects — it never blocks output — so default-on is the right default.
- **Same fail-open caveat:** any internal error exits 0 and the model sees the unredacted result, identical to the hook not running. Redaction counts go to hook stderr (`devin-pstack redact: N redaction(s) in <tool> output [pattern=n, …]`).
- **Contract note:** `updatedToolOutput` is announced in the Devin changelog (`v3000.11.228`, "PostToolUse hooks can replace a tool result before the model reads it") but does not yet appear in the lifecycle reference page; the `tool_response`-shaped replacement form is verified by the runtime's own enum (`ClaudeHookSpecificOutput::PostToolUse`) and a third-party spike. If a future runtime drops it, the hook's output is ignored harmlessly.

## What's inside

**63 skills + 2 subagent profiles + 25 playbooks** — skills in `skills/`, profiles in `agents/`, playbooks under `skills/poteto-mode/playbooks/` — grouped by what they do for you:

<details open>
<summary><b>Orchestration & fan-out</b> — run many agents, one answer</summary>

| Skill | What it does |
|---|---|
| `poteto-mode` | The flagship: her agent style — concise, deliberate sub-agents, verified claims. Playbook runner. |
| `swarm` | Fan N workers at one task, drain, single report |
| `arena` | N parallel candidates, pick a base, graft the best of the losers |
| `interrogate` | Adversarial multi-angle review of a plan or diff |
| `automate-me` | Turns your repeated instructions into a durable `-mode` skill |
| `poteto-help` | Guide to picking the right skill, playbook, or principle |
| `setup-pstack` | One-time cloud mode and local subagent profile mapping |

Playbooks live under `skills/poteto-mode/playbooks/`: `shipping`, `babysit`, `autopilot-full`, `opening-a-pr`, `bug-fix`, `fleet`, `autonomous-run`, and more.
</details>

<details>
<summary><b>Verification & review</b> — prove it, don't claim it</summary>

| Skill | What it does |
|---|---|
| `control-ui` | Drive and verify a real UI — browser, Electron, web app — as a user would |
| `control-cli` | Same for CLIs and TUIs: flags, exit codes, output |
| `deslop` | Remove agent slop from a diff before it ships |
| `unslop` | Cut AI tells from any prose |
| `correct` | Find mistakes agents keep repeating; make each structurally impossible |
| `no-prose` | Audit agent-facing prose, encode enforceable rules as checks, prune the rest by blinded ablation |
| `blast-radius` | What could this change break beyond the diff — with proof |
| `benchmark-checklist` | Vet a perf measurement before trusting it |
| `show-me-your-work` | Reviewable decision trail (TSV log) for unattended runs |
| `no-comments` | Spawn Comment Sicko; fix accepted findings; encode real constraints |
| `create-verification-skill` / `maintain-verification-skill` | Generate & keep honest a project-local verification skill |
| `create-formal-verification-skill` / `maintain-formal-verification-skill` | Same, for formal methods where a bug costs the most |
| `statechart` | Check a TLA+ model or Lean 4 proof, drawn as Mermaid |
| `tdd` | Disciplined failing-test-first flow, on request |
| `typescript-best-practices` | TS standards applied while reading/editing .ts/.tsx |
</details>

<details>
<summary><b>Understanding & explanation</b> — know what you're touching</summary>

| Skill | What it does |
|---|---|
| `how` | How does X work — walkthroughs, placement, ownership |
| `why` | Design rationale, regressions, postmortems |
| `architect` | Sketch types/signatures/structure before code |
| `figure-it-out` | Design an auditable playbook for work with no narrower fit |
| `recall` | Reconstruct working context from local Desktop history, cloud history, or both |
| `reflect` | Mine the transcript for durable learnings; route each to a concrete edit |
| `teach` | Explain a body of work so a person actually understands it |
| `bro` | Restate the last message in plain human language |
| `in-your-own-words` | Check alignment: restate the goal before doing the work |
| `ketchup` / `ketchup-video` | Catch you up on what changed since your last message |
| `technical-writing` | Diátaxis + Google-style + STE layered writing standard |
| `sharpen` | Make a task deeper, not bigger; rewrite the prompt |
| `reframe` | Learn the expert words for what you're building; get your description rewritten with them |
</details>

<details>
<summary><b>Engineering principles</b> — 24 named judgment calls</summary>

`attack-the-premise`, `boundary-discipline`, `build-the-lever`, `encode-lessons-in-structure`, `exhaust-the-design-space`, `experience-first`, `explain-the-number`, `fix-root-causes`, `foundational-thinking`, `guard-the-context-window`, `laziness-protocol`, `make-operations-idempotent`, `migrate-callers-then-delete-legacy-apis`, `minimize-reader-load`, `model-the-domain`, `never-block-on-the-human`, `outcome-oriented-execution`, `prove-it-works`, `redesign-from-first-principles`, `separate-before-serializing-shared-state`, `sequence-verifiable-units`, `subtract-before-you-add`, `test-behavior-not-implementation`, `type-system-discipline`.

Each is a skill that fires at the moment its judgment applies — e.g. `laziness-protocol` when you're tempted to add abstraction, `explain-the-number` before trusting any measurement.
</details>

**Agents** — local custom subagent profiles and cloud prompt briefs: `agents/poteto-agent.md`, `agents/comment-sicko.md`.

**Automations** — `automations/benny/`: a Slack bug-triage + reproduce-and-fix pack ported to `devin_automation_manage`, with its own 3 skills (`setup-benny`, `triage-issue-reports`, `reproduce-and-fix-issues`). Copy the pack into a target repo to use it.

**Docs** — start here:

| Doc | Contents |
|---|---|
| [`docs/quickstart.md`](docs/quickstart.md) | Five-minute front door: install, prove it works, watch the guardrails fire |
| [`docs/adaptation-differences.md`](docs/adaptation-differences.md) | For people who know upstream pstack: lanes, renames, gains, honest losses |
| [`docs/guide/01-setup.md`](docs/guide/01-setup.md) … `10-recipes-and-pitfalls.md` | Ten walkthroughs: setup → poteto-mode → understand → design → build → verify → overnight runs → principles → customization → recipes |
| [`docs/harness/devin.md`](docs/harness/devin.md) | Lane model, Cursor→Devin mapping, and cloud/local boundaries |
| [`docs/harness/local.md`](docs/harness/local.md) | Desktop setup, probes, permissions, MCP connection, and troubleshooting |
| [`docs/harness/other-harnesses.md`](docs/harness/other-harnesses.md) | Notes for running these ideas on other agents |
| [`docs/harness/local-cloud-capability-matrix.md`](docs/harness/local-cloud-capability-matrix.md) | What each lane provides, verified live, and the physical limits |
| [`docs/harness/cli-auth.md`](docs/harness/cli-auth.md) | CLI auth diagnosis: the TUN-proxy root cause and the working fix |

## Honest status

- ✅ Plugin manifests, skill frontmatter, agent frontmatter, internal markdown links, execution-router data, and cloud-reference routing are validated by `scripts/validate_plugin.py`.
- ✅ Unit tests cover the execution router and local session memory adapter. CI runs them on every push and pull request.
- ✅ The local session adapter was smoke-tested against a real Desktop `sessions.db` schema and stayed inside the requested workspace.
- ✅ In-session fan-out smoke-tested live: a read-only subagent verified plugin structure end-to-end in a Desktop session with zero setup.
- ✅ Sticky-routing hook verified mechanically (full state machine against the shipped `.mjs`) and live: in real runtime sessions the hook fires on SessionStart/UserPromptSubmit with the documented stdin shape, activation writes sha256-session-named state files under `$PLUGIN_DATA/sessions`, and injection reaches the session — including one natural interactive session activated by a prose mention. PostCompaction injection remains the one documented unknown (unit-covered, doc-unverified).
- ✅ Repo-guard hook verified mechanically (discovery, matching precision, block/pass/pass-through, Stop reminder, fail-open) and live: in a real session a `git commit` shell call was intercepted at PreToolUse, the configured verify ran, its failure blocked the commit (no commit created), and the agent relayed the block reason.
- ✅ Redaction hook verified mechanically (contract roundtrip, per-pattern precision, context gating, opt-out, fail-open, sub-budget scan) and live: in a real session AWS-format secrets in a file-read tool result were replaced before reaching the model — the plaintext never entered the transcript and the agent could not repeat it.
- ⚠️ The launchd scheduler is implemented and probed but has not run a live overnight job yet; CLI auth is the one-time activation prerequisite, and unattended modes degrade gracefully without it.
- ⚠️ Background subagent permission behavior is documented from Devin docs but still needs a live foreground/background matrix on each installation.
- ⚠️ The `benny` automation pack is documented and lane-gated but has not run a live Slack trigger yet.

## Repository layout

```text
.devin-plugin/plugin.json   # Native Devin plugin manifest
plugin.json                 # Agent Plugins compatibility manifest
hooks.json                  # Sticky routing + opt-in repo guard + secret redaction (lifecycle hooks)
scripts/hooks/              # pstack-routing.mjs, pstack-guard.mjs, pstack-redact.mjs — dependency-free Node hooks
scripts/local_schedule.py     # launchd durability layer for unattended local runs
scripts/                    # Probes, validator, router, local session adapter
tests/                      # stdlib unit tests
skills/                     # 63 skills (poteto-mode, swarm, principles, ...)
  poteto-mode/playbooks/    # shipping, babysit, autopilot, fleet, ...
agents/                     # poteto-agent, comment-sicko
automations/benny/          # Slack triage + reproduce-and-fix automation pack
assets/logo.png             # otter eating a sweet potato
docs/guide/                 # 10-part walkthrough
docs/harness/               # adaptation tables + verification matrix
```

## FAQ

**Is this official?** No. Community port, MIT licensed like upstream. Cognition and Cursor are not affiliated.

**Will it track upstream?** pstack is Lauren's living skill set — upstream changes don't flow automatically. File an issue (or PR) with the upstream diff you want pulled in.

**Does it work in Devin on the web/CLI or only Desktop?** Yes. Cloud sessions use cloud-native tools unchanged. Desktop/CLI local sessions are fully self-contained: fan-out, unattended runs, PR watching, automations, isolation, and recall all run locally with no cloud dependency. Blocked cases are physical (lid-closed execution, Windows platform coverage) or cloud-resident (cloud history, cloud agent modes).

## Contributing

Issues and PRs welcome — especially: upstream drift ports, more Devin-native playbooks, and verification reports on platforms you use. See [CONTRIBUTING.md](CONTRIBUTING.md) for the local gates and commit conventions.

## Credits

- **Lauren Tan ([@poteto](https://github.com/poteto))** — pstack, the skills, the style, and the sweet-potato-eating creature concept. [Upstream repo](https://github.com/cursor/plugins/tree/main/pstack).
- Devin port: [@Till3005](https://github.com/Till3005).

## License

[MIT](LICENSE) — same as upstream. Copyright (c) 2026 Lauren Tan.
