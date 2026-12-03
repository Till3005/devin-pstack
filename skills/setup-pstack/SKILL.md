---
name: setup-pstack
description: Configure how pstack chooses cloud agent modes, local subagent profiles, and permission posture across Devin Cloud and Devin Desktop. Use for /setup-pstack, "configure pstack models", "pstack budget", or changing pstack execution choices.
---

# Setup pstack

Write `~/.devin/rules/pstack-models.md`, an always-on rule that sets pstack execution choices per role. Cloud values are Devin agent modes — `devin_mode` values on cloud session creation, a namespace separate from `devin models` slugs. Local values are subagent profiles, not raw model slugs. These are different domains.

Read `../poteto-mode/references/execution-router.md` before changing execution behavior. Every lane decision uses `cloud-native`, `local-full`, or `blocked` language.

## Steps

### 1. Probe the runtime

Classify the current session before asking questions.

1. `cloud-native`: direct cloud orchestration tools are available.
2. `local-full`: any local Desktop/CLI session. All execution is local; there is no cloud control plane.
3. `blocked`: only physical impossibilities (lid-closed execution, Windows platform coverage).

Also probe, without printing secrets:

- Whether local subagents are enabled.
- Whether `scripts/local_schedule.py probe` shows CLI auth, since unattended durability depends on it.
- Whether `~/.local/share/devin/credentials.toml` exists, since `scripts/cloud_session.py` reaches the v3 sessions API through it.
- Whether `devin` is on `PATH` or at the Desktop app bundled path.
- Whether `devin auth status` is authenticated in the shell. Treat this as shell CLI state, not proof of Desktop auth state.
- Whether `devin models list --format json` returns local models. If it fails, use the default subagent model policy rather than inventing model names.

When the plugin checkout is available, `python3 scripts/probe_devin_local.py --json` is the preferred probe. Otherwise inspect the live tool surface directly.

### 2. Load and migrate current state

The current rule is `~/.devin/rules/pstack-models.md`. If it exists, read it before writing anything.

Accepted current shape:

```yaml
cloud_modes:
  feature, refactoring: ultra
local_profiles:
  swarm workers: poteto-agent
```

Migration rules:

- A file with top-level role lines such as `feature, refactoring: ultra` is format version 3 or older. Move those values under `cloud_modes` and preserve them.
- Retired roles such as `hardest tasks`, `architect runners`, `reflect tooling`, and `why investigators` are dropped.
- Raw Cursor-era effort slugs in cloud values map by effort: `xhigh` → `ultra`, `high` → `normal`, `medium` → `fast`, `low` or unmapped → `lite`. Note: `low`/`medium`/`high`/`xhigh` are also real reasoning-level suffixes in the `devin models` namespace — that is a different axis, so the migration still applies to `cloud_modes` values only.
- Raw model slugs are not valid local profile names. Do not copy them into `local_profiles`.
- `inherit-parent` and `auto` remain valid cloud aliases. In local configuration they mean `subagent_general`, because that profile follows the parent model.

Tell the user which lines you migrated or dropped.

### 3. Choose cloud role modes

Use the existing budget flow for cloud lanes. The same answer also steers the local lane in step 4.

What the user picks here is more than a default: the `cloud_modes` written below are the user's standing pre-approval envelope. pstack's cost-approval rule treats an entry in this file as approval to create cloud sessions in that mode without re-asking, and unattended runs may only spend inside it, with caps. So ask with the cost class named for each option — the free-mode SWE-2.x tier (zero quota, concurrency-capped at Pro 2 / Max 4, human-started in the webapp/Desktop picker only — no script can open one) versus the paid `devin_mode`s that draw real plan quota — so the user approves spend with the price visible.

Offer these exact budget labels, preferring the structured question tool:

- `large — ultra default`
- `medium — normal default`
- `small — fast default`

Apply the budget on the cost ladder `ultra` > `normal` > `fast` > `fast-ultra` > `lite`, with `lite` as the floor. `large` keeps each role's default, `medium` lowers it one rung, and `small` lowers it two. Most defaults are `ultra`, and each label names where those land: `medium` turns `ultra` into `normal`; `small` turns `ultra` into `fast` and `normal` into `fast-ultra`. `inherit-parent` and `auto` never move. In a panel list each entry steps independently except `fusion`, which stays put: `fusion` is a multi-model routing mode chosen for panel diversity, not a cost rung, so the budget neither steps onto it nor off of it. (pstack displays the full ladder as `ultra` > `fusion` > `normal` > `fast` > `fast-ultra` > `lite`; that ordering, including `fast-ultra`'s placement, is a pstack cost-tiering convention, not a Devin-documented ranking.)

The `devin_mode` schema enum also includes `swe-2-medium`, `swe-2-high`, and `swe-2-max`; they are valid `cloud_modes` values but have no documented cost or capability ordering, so the ladder does not place them. Schema acceptance is not account availability: verified live on 2026-12-03, an account rejected `swe-2-medium` with "not available for this user" and listed only the six non-swe-2 modes. The `swe-2-*` tiers exist in the schema but are not enabled for every account — confirm against a real rejection before writing one. Two namespace traps to keep straight: `adaptive` is a `devin models` router id, not a `devin_mode` — never write it under `cloud_modes`; and slugs like `swe-2-1-high` are CLI model ids, not modes, even though `swe-2-medium`, `swe-2-high`, and `swe-2-max` coincidentally exist in both namespaces.

Cost semantics, verified 2026-12-03: every `devin_mode` the v3 API can select consumes real plan quota on self-serve accounts. `lite` is the cheapest rung, not a free one, and `acus_consumed` is the enterprise meter — it reads 0.0 on self-serve plans regardless of spend, so never cite it as cost evidence. A genuinely free cloud session exists only through the "Free (powered by SWE-2)" picker entry that a human selects in the webapp or Desktop (Slack/Teams/mobile work too): it draws a concurrency quota (Pro 2, Max 4) instead of plan quota, and reads back `selected_devin_mode: free-for-teams`. The CLI `/model` picker is not the free path — its SWE-2.x entries create paid preview sessions (`selected_devin_mode: swe-2-*`), and the API cannot select free mode either, so scripted cloud fan-out always spends quota — a `small` budget buys cheaper quota, never zero quota. Zero-quota fan-out is the human-started pattern in the `cloud-free-workers` playbook.

Defaults:

```yaml
cloud_modes:
  feature, refactoring: ultra
  bug-fix: ultra
  perf-issue: ultra
  hillclimb: ultra
  judgment and prose: ultra
  arena runners: ultra, fusion, fast-ultra
  arena cross-judge pool: fusion, normal
  swarm workers: normal
  interrogate reviewers: ultra, fusion, fast-ultra
```

Validate every real cloud mode before writing it. In a `cloud-native` session use the available direct evidence you have: a `devin_session_create` rejection lists allowed modes at both layers — 422 for values outside the schema enum, 400 "not available for this user" for schema-valid modes the account lacks. Server error text is the only authority; the tool description's own enum is outdated (verified 2026-12-03: it names `swe-2-flash-*`/`swe21-*` modes matching neither server list). In a local session, `scripts/cloud_session.py create` reaches the same v3 sessions API when the personal token in `~/.local/share/devin/credentials.toml` exists, so a rejection there is equally real evidence; without credentials, offer the documented set — `ultra`, `fusion`, `normal`, `fast`, `fast-ultra`, `lite`, `swe-2-medium`, `swe-2-high`, `swe-2-max` — and let the user remove unavailable modes. Never use `devin --cloud -p --model <mode>` as evidence: the CLI silently ignores `--model` for cloud sessions, which always read back `devin_mode: fusion`. Never write a mode the user rejects. `inherit-parent` and `auto` are always valid aliases and mean omit `devin_mode` for cloud children.

Capabilities also differ by mode, verified 2026-12-03 ([verification matrix](../../docs/harness/verification-matrix.md)). Only `fusion`, `lite`, and `free-for-teams` were enumerated; the other modes are unprobed, so treat blanks as unknown.

| Capability | `fusion` | `lite` | `free-for-teams` |
| --- | --- | --- | --- |
| `testing_agent` | present | absent | present |
| `run_subagent` | absent | absent | absent |
| File-edit tools (`read`/`write`/`edit`/`MultiEdit`/`grep`/`find_file_by_name`) | absent | — | present |
| `view_image`, `devin_campaign_manage` | present | — | absent |
| Surface size / pstack skills | 128 tools | — | 135 tools, full skill library (`devin-pstack:*`) |

Mode-independent cloud facts: `devin_session_interact` lets any session get, message, sleep, terminate, archive, and read messages of other sessions (`session_id` takes a list) — cloud-side orchestration without the REST API. `gh` is unauthenticated inside cloud sessions, so `git_*` tools are the sole git control plane. Some mutations return `Permission requested...` and stall on an interactive grant instead of executing; unattended workers must report them, not wait.

### 4. Choose local role profiles

Local execution uses profiles because `run_subagent` takes `profile` plus task and background fields — there is no `devin_mode` and no model flag on the call itself. The model-selection chain that actually exists in this CLI:

- A profile's own `model:` frontmatter field pins its model. Profiles under `~/.config/devin/agents/` parse `model`, `allowed-tools`, and `permissions`.
- `agent.subagent_model` in `~/.config/devin/config.json` sets the session-wide default for profiles without `model:`. Do not write it for the user — it retargets every subagent in every session, not just pstack roles.
- `subagent_general` is the built-in profile that follows the parent model.

So per-role local model choice is real, but only through generated profiles: `local_profiles` values are profile names, never model ids.

Profile names depend on the install. Before writing any `local_profiles` mapping, look at the subagent profiles your session actually exposes: the zero-auth symlink install exposes them bare (`poteto-agent`), the managed plugin install exposes them namespaced (`devin-pstack:poteto-agent`). Write the form you actually observe — never a form your session does not list. The examples below use the bare form; substitute the namespaced form when that is what the session exposes.

Defaults:

```yaml
local_profiles:
  research: subagent_explore
  workers: poteto-agent
  verification: poteto-agent
  swarm workers: poteto-agent
  judgment and prose: poteto-agent
```

Meanings:

- `subagent_explore` is read-only research on the default subagent model.
- `poteto-agent` is the plugin's write-capable pstack delegate (bare or namespaced per the install).
- `subagent_general` follows the parent's model and can cost as much as another parent session. Use it only when the user chooses parent-model parity.

If the user wants pinned local models, the step-3 budget picks the model id, gated on `devin models list` output for this account:

- `small` → `swe-2-1-low`. The SWE-2.1 family is Free at every reasoning level — zero-cost fan-out. (The SWE-2.x free promotions cover local Desktop/CLI runs only, never cloud sessions.)
- `medium` → `swe-2-1` (still Free) or `adaptive` (the router id, roughly $0.50 in / $2 out per 1M).
- `large` → `adaptive` or a detected frontier slug such as `claude-opus-5-5-medium`.

`adaptive` is valid here and only here: it is a `devin models` id, never a `devin_mode`. Generate user-level profiles under `~/.config/devin/agents/` with distinct names such as `pstack-worker-swe21-low.md` or `pstack-worker-adaptive.md`, then point the `local_profiles` roles at them. Each profile needs only `name`, `description`, `model`, and the system prompt; `allowed-tools` is optional. Never write a slug `devin models list` did not return, and do not pin a model the user did not confirm. Do not overwrite a user file without showing the diff.

If local models cannot be detected, write the default profile mapping above and record `local_model_policy: default-subagent-model` — a safe configuration, not a failure. When profiles are pinned, record `local_model_policy: pinned (<model id>)` instead.

### 5. Choose permission posture

Background local subagents cannot prompt for new permission. Unapproved tools are denied. Offer three choices:

1. `foreground-first` — safest default. Write-capable workers start in the foreground.
2. `preflight-then-background` — the parent first runs or requests the small command set workers need, then backgrounds them.
3. `explicit-rules` — the user writes exact permission rules in Devin settings. Do not write broad bypass rules for them.

Never enable Bypass as part of setup. A background worker that fails on permissions may be resumed once in the foreground. A second failure is blocked.

### 6. Write the rule

Write `~/.devin/rules/pstack-models.md` atomically enough for a config file: build the full contents, show or summarize them, then overwrite the file. Use Devin-native rule frontmatter. Shape:

```markdown
---
description: pstack per-role execution choices for cloud modes and local subagent profiles
trigger: always_on
---
# pstack execution configuration

Cloud values are Devin agent modes (`devin_mode` on cloud session creation — not `devin models` slugs; `fusion` here is the mode, while `fusion-*` pairings in `devin models` are a different axis). Local values are subagent profiles; a pinned model lives in the profile's own `model:` field, not in this file. `inherit-parent` or `auto` in `cloud_modes` means omit `devin_mode`. In `local_profiles` it means `subagent_general`.

# defaults: 4
# budget: large (ultra)
# local_model_policy: default-subagent-model
# permission_posture: foreground-first

cloud_modes:
  feature, refactoring: ultra
  bug-fix: ultra
  perf-issue: ultra
  hillclimb: ultra
  judgment and prose: ultra
  arena runners: ultra, fusion, fast-ultra
  arena cross-judge pool: fusion, normal
  swarm workers: normal
  interrogate reviewers: ultra, fusion, fast-ultra

local_profiles:
  research: subagent_explore
  workers: poteto-agent
  verification: poteto-agent
  swarm workers: poteto-agent
  judgment and prose: poteto-agent
```

Preserve user overrides on reruns unless the user asks for a reset.

The written file is the standing approval every pstack skill checks before spending quota: a `cloud_modes` or `local_profiles` entry is the user's pre-approved envelope for that role, so agents may create sessions in it without re-asking, and anything outside it requires a fresh explicit approval. Unattended runs reference this envelope and its caps — never silent defaults.

### 7. Confirm the lanes

Report three lines:

- Cloud lane: configured modes, or `unavailable in this session`.
- Local lane: profile mapping and permission posture.
- Durability posture: whether CLI auth is present for launchd unattended runs, or modes degrade to session-scoped. Physical limits: lid-closed execution and Windows coverage.

Local sessions have no cloud dependency. Report what the local lane provides and the two physical limits (lid-closed, Windows).

### 8. Offer verification skills

Keep the existing optional offers:

1. If the project has no way to drive the real app for proof, offer `/create-verification-skill` once.
2. If the project has no formal verification skill, offer `/create-formal-verification-skill` once.

Do not push either offer after a no.
