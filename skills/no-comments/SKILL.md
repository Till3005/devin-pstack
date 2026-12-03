---
name: no-comments
description: "Spawn Comment Sicko, fix accepted findings, and offer encodings for claimed constraints. Use for /no-comments or before committing a diff."
---

# No comments

Spawn Comment Sicko. Act on accepted findings.

Defer to Comment Sicko's fresh perspective.

## Scope

Use the caller's files or diff. Otherwise use the current diff against the base branch, default `main`, including the working tree.

## Lane

Read the execution router at `../poteto-mode/references/execution-router.md`. This is same-machine review of the current diff, so the `local-full` lane is preferred. Use the comment-sicko profile when it is available — bare `comment-sicko` or namespaced `devin-pstack:comment-sicko`, whichever form your session exposes. Do not pass `devin_mode` to a local subagent.

Use `cloud-native` when the diff only exists in a cloud checkout; spawn a cloud child session whose prompt embeds the `comment-sicko` agent brief from this plugin's `agents/` directory via direct `devin_session_create`. That child spends real quota, so create it only after explicit user approval of the mode (or inside the pre-approved `pstack-models.md` envelope), per the cost-approval rule in `../poteto-mode/SKILL.md`. Otherwise the local lane is the default.

Pick each worker's reasoning level for the job per the Subagents section of the **poteto-mode** skill. Do not restate Comment Sicko's rules.

## Steps

1. Spawn Comment Sicko with the scope and isolation path. In the local lane use its custom profile. In cloud lanes embed the agent brief in the cloud child prompt.
2. Inspect its report and diff. Reject application-code edits, scope escapes, exception-protected deletions, misstated `MUST KILL` reasons, and flags that treat kept intentional code as guilty. Reshape flags on our-code surprises stay actionable. Do not restore those comments. A keep survives only with proof it is about something we cannot change. Audit missed scoped lint and TypeScript suppressions. Correctness or safety suppressions stay actionable `MUST KILL`s. Restore deletions only with exact exceptions and scoped proof. Before accepting thin `IMPORTANT` or `do not remove` kills or keeps, trace their symbol or run `/why` on it. If a kill is ambiguous, do not restore. If a keep is refuted or still ambiguous, delete it. Revert and rerun one rejected report with the failure named. Reject a second, report it open, and fail `/no-comments`.
3. Fix trivial accepted flags directly by deleting a dead path, dropping a parameter, or using the real API. If any fix needs a shape, run `/architect` once for the accepted set and surrounding code. Stop at the sketch. Architect shapes. Step 4 implements.
4. Implement the smallest root-cause fix in scope. Remove every named workaround. If the root cause is out of scope, land the smallest in-scope fix and report the rest open. The **principle-fix-root-causes** and **principle-redesign-from-first-principles** skills guide intent only. Neither authorizes widening the fence nor fixing instances outside it. Never bolt on symptom guards.
5. Constraint comments say `do not remove`, `do not change wording`, or `talk to X before changing`. Leave keeps about things we cannot change. Offer the cheapest in-scope type, runtime, test, or CI lint. Wait for interactive approval. Unattended and eval require caller pre-approval. If approved, encode then delete. Otherwise delete, report the constraint open, and sketch out-of-scope work.
6. Report the lane, deletion count, restored comments, reruns, architect sketch, fixes, encoding offers, encodings, unenforced constraints, and other open work.
