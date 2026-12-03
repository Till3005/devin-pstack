# Set up pstack

In this page you install the plugin, configure how pstack executes work, and run your first task. Setup is one command plus a short conversation.

## Install the plugin

**Fastest path (Desktop/CLI, zero auth):** clone the repository and run:

```bash
bash scripts/install_local.sh
```

This symlinks skills and subagent profiles into Devin's user scan paths. No sign-in of any kind is needed, edits to the clone apply to the next session, and skills appear as bare slash commands (`/swarm`, `/poteto-mode`). Verify with `devin skills list | grep swarm` or `bash scripts/install_local.sh --status`.

**Cloud/webapp path:** in the webapp's plugin settings, add `github.com/Till3005/devin-pstack`, or tell any Devin session:

```text
install the plugin from github.com/Till3005/devin-pstack
```

The managed install covers cloud sessions (local symlinks do not exist inside cloud VMs) and shows skills namespaced as `/devin-pstack:<skill>`. The [Devin adapter](../harness/devin.md) covers the lane model.

## Understand the two execution domains

pstack uses different mechanisms in Cloud and Desktop local sessions:

- Cloud lanes use Devin agent modes (`devin_mode` on cloud session creation): `ultra`, `fusion`, `normal`, `fast`, `fast-ultra`, `lite`, and the `swe-2-medium`/`swe-2-high`/`swe-2-max` tiers. These are agent modes, not CLI model slugs — `devin models` is a different namespace. The schema enum and account availability are two layers: the `swe-2-*` tiers are schema-valid but not enabled for every account (verified 2026-12-03). A `devin_session_create` rejection message is the only authoritative mode list; the tool's own docs lag.
- Desktop local subagents use profiles. `run_subagent` does not accept `devin_mode`.
- Durability, automations, fleet verification, and PR watching all run locally: launchd scheduling, Docker lanes, and `gh`-driven loops.
- Same-machine exploration, edits, verification, local UI control, and local recall runs locally in the `local-full` lane.

## Configure execution

Run:

```text
/setup-pstack
```

With `install_local.sh` the skills are bare slash commands (`/setup-pstack`). With the managed plugin install they are namespaced (`/devin-pstack:setup-pstack`). This guide uses bare names; add the prefix if you installed through the managed path.

[`/setup-pstack`](../../skills/setup-pstack/SKILL.md) probes the current runtime, asks for a reasoning budget, configures cloud modes and local subagent profiles, and writes `~/.devin/rules/pstack-models.md`. The rule has separate `cloud_modes` and `local_profiles` sections.

The cloud defaults correspond to the `large` budget: most judgment roles use `ultra`, while swarm workers use `normal`. `medium` lowers cloud roles one step on the mode ladder and `small` lowers them two steps. In the local lane, the safe default is the default subagent model through profiles such as `subagent_explore` and `poteto-agent` (namespaced under a managed install). Setup does not invent local model names when detection cannot prove they exist.

You only override what you care about. A role with no line keeps the skill default. To restore a default, delete that role's line. A rerun preserves user overrides it recognizes.

`inherit-parent` and `auto` are aliases, not models. In `cloud_modes` they mean omit `devin_mode` so a cloud child inherits the parent mode. In `local_profiles` they mean `subagent_general`, which follows the parent model and can cost like another parent session.

Setup also records a permission posture. Background local subagents cannot ask for new permission, so `foreground-first` is the safe default. Do not enable Bypass just to make fan-out quieter.

## Accept the verification offers, or don't

At the end of setup, `/setup-pstack` looks for a way to prove app behavior in your project, either a `verify-*` skill or an existing harness. If it finds neither, it offers once to generate one with [`/create-verification-skill`](../../skills/create-verification-skill/SKILL.md).

Say yes and it writes `.devin/skills/verify-<app>/`, a project-local skill that teaches agents to drive your app the way a user does. It proves the skill works once before handing it over. Say no and setup moves on. You can run `/create-verification-skill` yourself any time. [Verify and ship](./06-verify-and-ship.md#create-a-project-verification-skill) covers it in depth.

If you're new to pstack, say yes. An agent that can check its own work keeps going until the check passes. An agent that can't hands every result back to you to check by hand. Of everything in this guide, the verification skill pays off the most.

Then setup offers once to generate a formal verification skill with [`/create-formal-verification-skill`](../../skills/create-formal-verification-skill/SKILL.md), unless the project already has one. Tests check the cases someone thought to write. A formal verification skill checks one key property of your code, such as "a job never runs twice at once", in every case within a stated scope. Say yes when your code has concurrency, retries, a state machine, or a parser, where a bug is costly and tests rarely reach the case that breaks. Otherwise say no, and run it later if that changes. [Verify and ship](./06-verify-and-ship.md#prove-a-property-with-a-formal-verification-skill) covers it.

After setup, start a new chat. The execution rule applies to new sessions and new workers.

## Keep the cost in check

pstack spends extra tokens on subagents, cloud child sessions, and review panels. That's the price of the rigor. Two honest facts shape the options (verified 2026-12-03): every `devin_mode` the v3 API can select consumes real plan quota on self-serve accounts — `lite` is the cheapest scripted cloud session, not a free one, and `acus_consumed` reads 0.0 on self-serve plans regardless of spend, so it is not a cost meter. The only zero-cost cloud sessions are interactive: pick a SWE-2.x entry ("Free (powered by SWE-2)") in the agent selector before the first message, bounded by plan concurrency (Pro 2, Max 4). Automated cloud fan-out always spends quota. Because of that, pstack skills never start a quota-consuming session silently: they ask you to approve the mode first, and `cloud_modes` entries in `pstack-models.md` are your standing pre-approval envelope — unattended runs may only spend inside it, with caps. To spend fewer:

- Rerun `/setup-pstack` and pick a smaller reasoning budget.
- Prefer local subagents for same-machine research and verification when they meet the contract.
- Avoid `subagent_general` unless parent-model parity is worth the cost.
- Shorten a panel list. Each entry runs one worker.
- Save `/poteto-mode` for work that needs rigor. A small, obvious edit doesn't.

## Run your first task

Pick something real but small, and describe it the way you'd describe it to a colleague:

```text
/poteto-mode add a --json flag to this command. text output stays byte-identical. verify both.
```

Watch the todo list. Its first items are the matched playbook's steps copied in, the Feature playbook for this prompt.

From here you can type normal follow-ups. Start each new task with `/poteto-mode` so the mode matches a fresh playbook cleanly.

Next: [Route work through `/poteto-mode`](./02-poteto-mode.md).
