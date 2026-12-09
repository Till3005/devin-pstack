---
name: interrogate
description: "Use for \"interrogate\", \"adversarial review\", \"multi-model review\", \"challenge this\", \"stress test this code\", \"find blind spots\", or \"tear this apart\". Adversaries try to break a change or design, and only findings proven by a run survive."
---

# Interrogate

Adversaries try to break a change or a design. A finding survives only when a run proves it. Report the findings. Do not apply fixes.

## Frame

The scope is what the user names. Otherwise it is the branch diff from its merge base with the base branch, through the working tree. State the intent with the **in-your-own-words** skill, from the user's message, the commits, and the PR description. Ask the user when the intent is unclear.

## Choose lane

Read the execution router at `../poteto-mode/references/execution-router.md`.

- Prefer `cloud-native` when adversaries need diverse cloud modes. Locally, `local-full` covers the rest: independent worktrees or Docker containers give each adversary its own environment.
- Use `local-full` when the scope is present in the local checkout and same-machine verification is enough. Each adversary still gets its own worktree or private output directory.
- Use `blocked` only for physical impossibilities. Reduced local model diversity is disclosed in the output, never hidden.

Cloud lanes read `cloud_modes` and the `interrogate reviewers` line, default `ultra`, `fusion`, `fast-ultra`. Cloud reviewers spend real quota, so before spawning ask the user with the structured question tool — cost class named for each option (free-mode SWE-2.x vs the paid modes) — and proceed only on explicit approval or inside the pre-approved `pstack-models.md` envelope, per the cost-approval rule in `../poteto-mode/SKILL.md`. The local lane reads `local_profiles`; reduced model diversity must be named. When the lane offers only one reviewer, that reviewer runs several passes from distinct angles — security, correctness, contract, operability — rather than one broad pass.

## Fan out

Spawn every adversary as a plain worker in the selected lane, as close to simultaneously as it allows and each on the same scope.

1. Use the `interrogate reviewers` role rather than `arena runners`.
2. Copy the scope's uncommitted changes into each worker's checkout or worktree. In cloud lanes include the diff or patch instructions in the cloud child brief. In the local lane materialize the patch into each worker's worktree.
3. Give each adversary the scope, the intent, and this brief:

> Break this change. Prove each finding with a run against the real code, such as a failing test, a repro script, or command output that shows the wrong behavior. For a design or plan, run a prototype or probe the current tree. Keep repros in your own worktree. Report each finding with a title, the exact command, the output it printed, and the output the intent requires. Leave out anything you did not run. That covers style, naming, structure, and risks that need a future change to matter. No findings is a valid result.

A cloud adversary brief also carries the three warnings `../poteto-mode/playbooks/cloud-free-workers.md` verifies: `gh` is unauthenticated so `git_*` tools are the sole forge, report text stays under the 4000-char (`truncated: true`, budget ~3900) event cap or its tail is cut, and a stalled interactive permission grant is recorded and passed, never waited on.

## Verify

Verify each finding by rerunning its command. Keep a finding when the output shows the failure and the failure breaks the intent. Drop the rest. Merge findings that share a root cause.

There is no judging or pick step here. Adversaries find different failures, so the verdict keeps every verified finding, not one adversary's list.

## Output

- **Lane**: the lane used and any diversity limitation.
- **Intent**: the restatement.
- **Findings**: for each verified finding, the command, its output, how it breaks the intent, and the adversaries that found it. Say "no verified findings" when none survive.
- **Dropped**: for each adversary, the count of dropped findings and why.
