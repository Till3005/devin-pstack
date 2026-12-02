# pstack skills under other harnesses

This port's skills are written against Devin mechanisms. To run them under
Claude Code or another agent harness, read this file once per session and map
each Devin name with the tables below. `<pstack>` means the folder that holds
`skills/` and `docs/`. If a mechanism has no row, it has no equivalent — skip
the step that needs it and say so in one line, then go on. Never pass a field
or value the tool schema rejects.

## Invocation

| devin-pstack | Claude Code |
| --- | --- |
| `/name` or "the **name** skill" invokes a skill | `Read` `<pstack>/skills/<name>/SKILL.md` and follow it. When you tell the user to type it, write `/pstack:<name>` if the plugin is installed, else point at the file. |
| Copy playbook steps into the todo list | Use `TodoWrite` if the session offers it. Otherwise keep the list in your reply and update it at each phase. |
| `ask_user_question` | `AskUserQuestion`. In `-p` mode it is absent, so ask in plain text. |

## Subagents

| devin-pstack | Claude Code |
| --- | --- |
| `run_subagent` with profile `poteto-agent` or `comment-sicko` | The `Agent` tool. Adapt `agents/poteto-agent.md` and `agents/comment-sicko.md` into Claude subagent definitions, or inline their instructions into the brief. |
| `subagent_explore` (read-only) | `subagent_type: "Explore"`. It keeps `Bash`, so the brief also says "do not edit files", and you check `git status` afterward. |
| `subagent_general` | `subagent_type: "general-purpose"`. |
| Foreground vs background writers | Claude subagents run in the background by default and notify you when they finish. Keep the writer-isolation rule: one worktree per writer. |
| Resume a worker | Spawn a new agent and paste the earlier result into its brief. |
| `devin_mode` on cloud children | No equivalent. Pass `model`/`effort` per the `Agent` schema, or omit both. |

## Lanes and models

| devin-pstack | Claude Code |
| --- | --- |
| `cloud-native` lane | Does not exist. Treat every task as `local-full`. |
| Cloud tools (`devin_session_create`, `devin_session_search`, `devin_automation_manage`, `devin_reminder_manage`, `devin_review_manage`, `run_workflow`, `git_take_over_pr`, `git_pr_checks`) | No equivalents. Skip the step in one line, or use `gh` for PR operations. |
| Cloud agent modes (`ultra`, `fusion`, `normal`, `fast`, `fast-ultra`, `lite`, `swe-2-medium`/`high`/`max`) | No equivalents. Omit `model` so the agent runs on the session model, or pass the schema's values. |
| `~/.devin/rules/pstack-models.md` | Harness-agnostic: only pstack skills read this file, so the same path works. Write it with role lines whose values the harness can honor (`inherit-parent` is always safe). |
| `blocked` cases (`lid-closed-durability`, `windows-platform`) | Unchanged — they are physical facts, not Devin facts. |

## Local infrastructure

| devin-pstack | Claude Code |
| --- | --- |
| `scripts/local_schedule.py` (launchd durability) | Works unchanged on macOS. The runner invokes the `devin` CLI, so swap in your harness's headless invocation or accept the gap. |
| `scripts/local_sessions.py` (recall memory) | Reads Devin's session database — no equivalent. For recall-like work, Claude transcripts live at `~/.claude/projects/<slug>/<session>.jsonl`; the slug is the workspace path with each `/` and `.` changed to `-`. Read only this workspace's folder. |
| `scripts/install_local.sh` | Install by copying or symlinking skill folders into `.claude/skills/` (project) or `~/.claude/skills/` (user). |
| `.devin/skills/`, `~/.config/devin/skills/` | `.claude/skills/`, `~/.claude/skills/` |
| Worktree isolation, `gh` PR loops, Docker lanes | Unchanged — they are harness-independent. |

## What does not translate

Cloud-resident resources (cloud session history, cloud agent modes, Devin
automations, the benny pack's Slack-integrated triage) have no local
equivalent in any harness, including this one — that is the `blocked`
contract, not a Claude Code limitation.
