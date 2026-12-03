---
name: how
description: "Use for \"how does X work\", code walkthroughs before changing something, and placement / ownership / layering questions (\"where should this live\", \"which package owns this\", \"is this the right layer\"). Explains subsystem architecture, runtime flow, onboarding mental models. Use why for motivation."
---

# How

Explore the codebase to answer "how does X work?" questions.

If the scope is ambiguous, state your interpretation and explore. The user can redirect.

## 1. Choose lane

Read the execution router at `../poteto-mode/references/execution-router.md`. This is read-only same-machine research by default, so the `local-full` lane is preferred when `run_subagent` is available. Use `subagent_explore` or the configured `research` profile.

Use `cloud-native` when the repository is only available in cloud or the user explicitly wants an isolated cloud reader; the reader is a cloud child session via direct `devin_session_create` with `notify_on_response: true`. That child spends real quota, so create it only after explicit user approval of the mode (or inside the pre-approved `pstack-models.md` envelope), per the cost-approval rule in `../poteto-mode/SKILL.md`. Otherwise `local-full` is the default: a local subagent reads the local checkout.

If no lane is available, answer directly in the parent session for small scopes or use the blocked contract for large scopes.

## 2. Explain

Give the worker the user's question and this brief:

> You are writing an architectural explanation for a senior engineer. Explore the codebase and write an explanation that a senior engineer unfamiliar with this area could read and walk away with a solid mental model. They should understand the architecture well enough to start working in it confidently. You have read-only access to the codebase.

## 3. Present

Present the worker's output. Light edits for clarity or context from the conversation are fine. Do not substantially rewrite it. Name the lane used when it affects reproducibility or cost.
