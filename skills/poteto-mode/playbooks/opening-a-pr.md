### Opening a PR

Invoked at the end of every other playbook.

Work from a git worktree off trunk, and keep unrelated work out of it. Rebase into small, landable commits. Run `/deslop` from this plugin over the diff before commit.

Title: `type(scope): subject`, naming a real symbol when one carries the change. Body: a one-minute briefing under 40 lines with these `##` headings in order, dropping empty ones: `## Why`, `## What changed`, `## Scope`, `## Tradeoffs` (only rejected alternatives a reviewer would otherwise ask about), `## Blast Radius`, `## Verification`.

Use the lane that owns the checkout:

- In `cloud-native`, open ready PRs with the direct PR tools, never as drafts; `gh` is unauthenticated inside cloud sessions, so it fills no gap there. `git_create_pr` has a hidden required param, `author_user_id`, and a call without it fails schema validation — expect the first attempt to error until it is supplied. On GitHub, register a true patch series with `git_stack` `create` once each PR's base is the head of the PR below it.
- In `cloud-native`, a cloud child can own cloud-specific stack registration. Do not pretend the local parent has direct `git_stack`; route that work through the cloud child — created only with explicit user approval of the mode or inside the pre-approved `pstack-models.md` envelope, per the cost-approval rule, since it spends real quota.
- In `local-full` or the local parent session, use `gh pr create` without `--draft`. Stack follow-ups by base branch: open each follow-up with `gh pr create --base <parent-branch>` so its base is the branch of the PR below it, not trunk. Local `gh` is full parity for opening and updating PRs. It is not live takeover or automatic stack management. On GitHub, watch a fresh PR's checks and threads with `scripts/watch-pr/watch-pr` (`--status-only` for one pass, no flag to wait for `READY` or a named blocker); that structured watch, not ad-hoc `gh` polling, is the local-lane status loop.

Opening a PR does not start a babysit.
