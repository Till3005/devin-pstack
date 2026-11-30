# Execution router

Read this before any pstack skill spawns workers, resumes workers, inspects worker events, searches session history, manages automations, or touches PR state. This file is the canonical routing contract. Do not duplicate conflicting routing rules in individual skills.

## Lane meanings

| Lane | Meaning |
| --- | --- |
| `cloud-native` | The current session is a Devin Cloud session with cloud orchestration tools directly available. |
| `cloud-via-mcp` | The current session is local, and the plugin's connected `devin-cloud` MCP server provides Devin Cloud control tools. |
| `local-subagent` | The current session is local, and `run_subagent` can execute same-machine workers. |
| `blocked` | No lane satisfies the task contract. Stop before side effects and name the missing lane or connection. |

## Detection order

1. If cloud orchestration tools are directly available in the current session, use `cloud-native`.
2. Otherwise, if the `devin-cloud` MCP server is connected, use `cloud-via-mcp` for cloud-controlled work. In Desktop this may appear through the host MCP mechanism rather than as bare built-in tool names.
3. Otherwise, if `run_subagent` is available, use `local-subagent` for same-machine work.
4. Otherwise use `blocked`.

Do not infer cloud access from the mere existence of generic MCP client tools. The server must be connected. Do not infer Desktop auth from shell CLI auth. They can differ.

For a machine-checkable decision, run:

```bash
python3 scripts/route_execution.py --capabilities <probe.json> --require <capability>
```

The script is a decision aid. The live session's visible tools remain the final authority.

## Requirement mapping

| Requirement | Lane |
| --- | --- |
| Same-machine exploration, edits, verification, UI control | `local-subagent` when available |
| Low-cost parallel fan-out in the current checkout | `local-subagent` when available |
| VM isolation | `cloud-native` or `cloud-via-mcp` |
| Cross-platform verification | `cloud-native` or `cloud-via-mcp` |
| Work that must survive laptop close or session close | `cloud-native` or `cloud-via-mcp` |
| Cloud session history search or event inspection | `cloud-native` or `cloud-via-mcp` |
| Automations, reminders, schedules | `cloud-native` or `cloud-via-mcp` |
| Devin Review triage | `cloud-native` or `cloud-via-mcp` |
| Live PR takeover or unattended PR ownership | `cloud-native` or `cloud-via-mcp` |
| Interactive PR status during an open local turn | `local-subagent` or direct local `gh` |
| Local Desktop session history | Read-only local session adapter, no cloud lane required |

A task with any cloud-only requirement uses a cloud lane for that portion. Do not silently degrade it. If no cloud lane exists, stop before side effects with the blocked message below.

## Using each lane

### cloud-native

Use Devin's direct session, event, workflow, automation, review, and git orchestration tools. Keep existing cloud behavior and cloud agent modes. `devin_mode` is valid only in this lane or for cloud sessions created through `cloud-via-mcp`.

### cloud-via-mcp

Use the connected `devin-cloud` MCP server's tools through the host's MCP mechanism. The logical tools include `devin_session_create`, `devin_session_interact`, `devin_session_events`, `devin_session_search`, `devin_session_gather`, `devin_schedule_manage`, `devin_automation_manage`, and `devin_review_manage`. Do not write instructions as if those exact bare tool names are locally built in.

Cloud children created this way are real Devin Cloud sessions. Use them for VM isolation, cross-platform work, durable execution, cloud memory, automations, and review. A cloud child still needs a complete brief, a title, repo context, output contract, and cost bound.

### local-subagent

Use `run_subagent` for same-machine work. The parent chooses foreground or background deliberately.

- Foreground is the safe default for write-capable workers because permissions can be approved.
- Background workers cannot request new permission. Use background only after preflight or when the needed tools are already approved.
- If a background worker fails because a tool was denied, resume it once in the foreground. A second permission failure is a lane failure.
- Local workers share the machine. Never give two writers the same checkout or output path.
- A writer that edits repository code gets its own git worktree. A writer that produces non-repository artifacts gets a private output directory. A read-only worker gets a read-only brief.
- `devin_mode` is invalid for local subagents. Use a custom profile's `model` field when a pinned local model is required. Otherwise do not invent a model name.
- Local subagents do not survive laptop close as durable automation. Open-session continuation is not cloud durability.

### blocked

Stop before side effects. Report this exact shape:

```
BLOCKED: <capability> requires <required lane>.
Missing: <connection, permission, or capability>.
No side effects were run.
Next unlock: <smallest user action or setup step>.
```

Do not improvise a partial cloud mutation, local emulation, or unattended loop when the contract requires a missing lane.

## Worker briefs

Every worker brief stands alone:

1. Goal and done predicate.
2. Lane and why it was chosen.
3. Exact scope and forbidden scope.
4. Repo, branch, worktree, or output directory.
5. Verification command or method.
6. Result contract: `PASS`, `ISSUES`, or `BLOCKED`, with evidence.

For a cloud child, include repo context, cost bound, tags when useful, and whether structured output is required. For a local subagent, include the exact working directory and never rely on parent conversation history.

## Model and mode boundary

Cloud agent modes and Desktop local model ids are different domains.

- Cloud lanes use `devin_mode` values such as `ultra`, `fusion`, `normal`, `fast`, `fast-ultra`, or `lite` when available.
- Local subagents use a profile `model` field or the default subagent model. Never pass `devin_mode` to `run_subagent`.
- `inherit-parent` and `auto` are pstack aliases, not Devin modes. They mean omit an explicit mode or model override.
- Do not write a mode or model into user configuration unless detection or the user confirms it is available.

## Result inspection

Cloud lanes inspect cloud session status, messages, structured output, and events through the same lane that created the worker. Local lanes use `read_subagent` for subagent results. The local session database is only a read-only forensic source and must be schema-probed before use.

A missing event stream does not turn a failed worker into a pass. Record the gap.
