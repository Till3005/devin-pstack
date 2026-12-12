---
name: automate-me
description: "Use for \"automate me\", \"create/update/refresh my -mode skill\", \"turn/capture my preferences or working style into a skill\", or wanting agents to follow how the user works. Drafts or revises a personal -mode skill via mining + hand-authoring + unslop, optionally pulling fresh evidence from recent session history."
---

# Automate me

A guided flow for turning the user's working conventions into a skill agents will follow. The output is one `-mode` skill tailored to them (e.g. `jay-mode`, `priya-mode`).

This skill orchestrates three passes: an inline mining pass (see step 1), hand-authoring of the SKILL.md (Devin loads `.devin/skills/` project skills and `~/.config/devin/skills/` personal local skills; cloud or plugin scope uses the owning lane's plugin management mechanism), and the **unslop** skill (prose discipline). It sequences them. It doesn't replace them.

## Flow

### 0. Check for an existing skill

Look recursively for `.devin/skills/**/*-mode/SKILL.md` and `~/.config/devin/skills/**/*-mode/SKILL.md` matching the user's handle. Mode skills can live in a personal category directory (`.devin/skills/<handle>/`), not only at the top level. If one exists, confirm intent with `the structured question tool` (unless they already said "update my skill" or similar):

- Update the existing skill (default for repeat runs)
- Start fresh (rare, ask why before doing it)

Update mode changes the rest of the flow:
- Step 1 mines only sessions since the skill was last edited (`git log -1 --format=%cI <path>` → `created_after` in cloud search, `--days` in the local adapter).
- Step 2 asks what's changed or missing, not what to capture from zero.
- Step 4 edits the existing file in place. Preserve sections the user hasn't contradicted. Revise ones with new evidence. Add new sections only for genuinely new rules.

### 1. Mine their history

Choose history lanes before fanning out, per `../poteto-mode/references/execution-router.md`.

- In Devin Desktop, mine local history through `scripts/local_sessions.py` (a committed symlink to the shared script at the plugin repo root), scoped to this workspace and the requested time window. Enumerate recent sessions with `list` (`--limit`, `--days`); use `search` when you have seed terms. Inside a session, `events` yields the typed tool-call timeline (delegation habits and verification posture are visible in it — which tools, which checks, which failures), `commands` the shell commands with exit codes, `files` the paths touched, and `subagents` the fan-out structure.
- In a `cloud-native` session, use direct `devin_session_search` filtered by the session owner's user id and `created_after`, scoped to this repo when the skill is project-bound, and read events through the owning lane's tools.
- Without a cloud lane, cloud history is unavailable. Without a schema-probed local adapter, local event-level history is unavailable. Say which evidence source is missing instead of treating it as empty.

Do not mine sessions that belong to other users or other projects. That crosses privacy boundaries.

Survey recent agent conversations within scope for recurring patterns. Run parallel workers across slices of history, usually the last 2-4 weeks split into three slices. Pick each worker's reasoning level for the job per the Subagents section of the **poteto-mode** skill. In the `local-full` lane use read-only profiles and export only the assigned session slices to private worker input. In cloud lanes each slice worker reads assigned sessions through the owning cloud lane. Each worker returns patterns with evidence pointers, using session ids rather than pasted transcripts. Default signals worth hunting:

- Response preferences (length, tone, format, "dumb it down" corrections)
- Delegation habits (subagents, models, specialized workflows, parallelism)
- Verification posture (what "done" means, unit tests vs live repro, reviewers)
- Code and prose discipline (style, principles cited, lint/format tools)
- Process conventions (worktrees, commits, PRs, review/merge tooling)
- Meta preferences (fixing skills mid-task, proposing new ones)

Cross-check across slices before elevating a signal. Patterns seen in 2+ slices are high-confidence. Lone signals are weak and usually get dropped.

### 2. Ask the user directly

Mining misses intent that hasn't come up yet. Use the structured question tool (`ask_user_question` choices) rather than asking the user to type from scratch.

Shape: one or two questions with 4-6 options each, `allow_multiple: true` for category questions. Start broad ("Which areas matter most?"), then follow up on selected areas with specific options. After the structured rounds, one free-form chat question catches anything the options missed.

Don't dump 20 questions.

### 3. Cluster findings

Group the combined signals into sections. Common ones (use only what applies):

- **Response style**: length, tone, format.
- **Autonomy**: how much to do without asking, MCP tool use.
- **Understand first**: which skills to reach for when scoping or investigating a change.
- **Subagents**: default, parallelism, model-to-task, specialized workflows.
- **Prose / code discipline**: principles, lint tools, style guides.
- **Review and verify**: repro posture, verification skills, live-testing tools.
- **Process**: git worktrees, commits, PRs, review/merge tooling.
- **Skills**: skill-authoring habits, fix-the-skill-first, proposing new skills.

The **poteto-mode** skill shows the shape. Read it for granularity. Don't copy its content. The user's rules are not the same as poteto-mode's.

### 4. Draft the skill

Author the `SKILL.md` file directly. Placement:

- Path: preserve an existing mode skill's category. For a new mode, use `.devin/skills/<handle>/<handle>-mode/SKILL.md` when the repo has an established personal category for that handle. Otherwise default to `.devin/skills/<handle>-mode/SKILL.md` in the project (or `~/.config/devin/skills/<handle>-mode/` if the user prefers a personal local skill).
- Handle: the user's first name or chosen identifier.
- Frontmatter `description`: trigger on their name + `/<handle>-mode` + "work in their style", not on generic keywords like "write code" or "review PR".
- Frontmatter formatting: standard SKILL.md YAML. Keep `description` as one YAML scalar. Quote it or use `description: >-` with indented continuation lines when punctuation or wrapping requires it.
- Do NOT set `disable-model-invocation` — on Devin it makes the skill unreachable (the model can't auto-load it and it can't be invoked by name either). Scope it through `description` triggers instead (their name + `/<handle>-mode`), so it activates on request without firing on every turn.

### 5. Iterate on prose

Apply the **unslop** skill and the authoring rules from the **authoring-a-skill** playbook to every line.

Show the draft to the user and take feedback. Expect multiple iterations. Cut ruthlessly. A mode skill is not a manual.

### 6. Land it

Work in a worktree off main. Commit and open a PR. Don't push to main directly.

## Guardrails

- **Don't overfit to one conversation.** A preference stated once and contradicted another time is noise. Require multiple instances before codifying it.
- **Don't be clever.** Restating other skills' contents, inventing metaphors, or writing "poetic" prose for an agent reader is cost without benefit. Keep it operational.
- **Reference, don't inline.** Other skills the user relies on should appear as path references, not pasted excerpts. Same for any principle docs they maintain elsewhere.
- **Keep sections minimal.** Only add a section if the user has a specific, non-default rule there. "Communicate clearly" is not a section. "Short paragraphs. Tables when comparing options. Bullets only when items are genuinely parallel." is.
- **Name conventions generic.** Use "the user" or "the human" in imperatives, not the author's first name.
- **Don't force symmetry.** If a user has no process rules worth writing down, skip the Process section entirely.

## Evaluation

A `-mode` skill is subjective output. A test/iterate benchmark loop isn't useful here. Vibe-check with the user: does it read like them? Did it miss anything? Then ship.

Run a description-optimization loop only if the skill's trigger accuracy turns out to be a problem in practice.

## When not to use

- User wants a task-specific skill (not working conventions): author it directly per the Authoring a skill playbook, no mining required.
- User wants to capture one narrow workflow (e.g. "how I write commit messages"). That's a regular skill, not a mode skill.

