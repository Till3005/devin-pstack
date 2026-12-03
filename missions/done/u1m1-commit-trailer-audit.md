---
id: u1m1-commit-trailer-audit
nonce: u1m1-be0a
repo: Till3005/devin-pstack
requires: []
conflicts: []
max_rounds: 2
type: task
---
WORKER u1m1-be0a: Audit devin-pstack skills/playbooks for commit-trailer guidance; make worker briefs yield exactly ONE Generated-with/Co-Authored-By pair per commit.

Repo: https://github.com/Till3005/devin-pstack (public). Clone fresh. Do not push to main; work on branch `mission/u1m1-commit-trailer-audit` and open a PR. Do not touch the `fleet` branch. Do not merge any PR.

Task: Production evidence (merged PR #3) shows commits from fleet worker briefs carry DUPLICATED trailer pairs — two `Generated with [Devin]` lines and/or two `Co-Authored-By` lines on one commit. Audit every file under `skills/` and `playbooks/` (plus `AGENTS.md`, `scripts/` docstrings, and any brief templates) for guidance about commit trailers, `Generated with`, `Co-Authored-By`, or commit-message formatting. Find every place whose text could cause a worker to emit a second pair (e.g. instructions to add trailers on top of the ones the platform already appends). Then make the minimal text-only fix so a worker following these docs produces exactly ONE `Generated with [Devin]` + `Co-Authored-By` pair per commit. Do not change script behavior, validator rules semantics, or lane names — text/prose fixes only, and keep them regression-safe (run `python3 scripts/validate_plugin.py` and `python3 -m unittest discover -s tests`; both must pass). If the duplication is NOT caused by repo text, report ISSUES with the evidence instead of editing prose that is not at fault.

Verify: `python3 scripts/validate_plugin.py` and `python3 -m unittest discover -s tests` both exit 0; `git diff --check` clean; your diff touches only prose/text files. In the PR body list each doc site you changed or audited and why.

PR: open ready for review (never draft). Title `type(scope): subject`. Body under 40 lines with `##` headings in this order, empty ones dropped: Why, What changed, Scope, Tradeoffs, Blast Radius, Verification. Respond to any Devin Review comments on the PR.

Permissions: if a tool stalls on an interactive grant, record it and move on — never wait for it.

Finish with a final message shaped exactly (the event stream truncates
message text at 4000 chars — keep the whole report under the cap):
RESULT: PASS|ISSUES|BLOCKED
NONCE: u1m1-be0a
PR: <url>
BRANCH: <name>
<summary lines with evidence>
