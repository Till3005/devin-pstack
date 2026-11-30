# Local and cloud capability matrix

This file records what the probes measured and what remains unproven. Regenerate the raw artifacts before trusting it on another machine.

```bash
PSTACK_SURFACE=desktop-local \
PSTACK_TOOL_SURFACE=run_subagent,mcp_list_tools,mcp_call_tool \
python3 scripts/probe_devin_local.py --output .audit/local-parity-baseline.json

python3 scripts/probe_devin_mcp.py --output .audit/mcp-baseline.json
```

`PSTACK_TOOL_SURFACE` names orchestration tools actually visible inside the session. Generic MCP client tools such as `mcp_call_tool` do not prove a Devin MCP server is connected.

## Baseline measured on 2026-11-30

| Probe | Result |
| --- | --- |
| Devin CLI binary | Present only inside `/Applications/Devin.app`, not on `PATH` |
| CLI auth in the Desktop shell | `not-logged-in` |
| Local model list through CLI | Blocked by CLI auth |
| Desktop app | Present |
| Local session database | Present and schema-probed |
| Local session tables | Includes `sessions`, `message_nodes`, `message_search`, `tool_call_state`, and `subagent_heads` |
| Current Desktop session tool surface | `run_subagent` present, cloud orchestration tools absent |
| Devin MCP configured in current session | Absent |
| MCP endpoint unauthenticated initialize | HTTP 401 with an OAuth challenge |
| MCP protected resource metadata | HTTP 200. It names `https://api.devin.ai` as the authorization server |
| Discovered OAuth authorization server | HTTP 200 with `authorization_code`, `refresh_token`, and PKCE `S256` support |
| Desktop OAuth connect flow | Untested |
| `devin --cloud -r <id> -p` resume bridge | Untested because the CLI is not authenticated |

Raw artifacts are local working files under `.audit/`. They are ignored by git because machine state is not a portable plugin contract.

## Runtime matrix

| Capability | Cloud native | Desktop with Devin MCP | Desktop without Devin MCP |
| --- | --- | --- | --- |
| Spawn independent workers | Managed child sessions | Cloud child sessions or local subagents | Local subagents |
| True VM isolation | Yes | Yes, for cloud children | No. Use worktrees and private output directories |
| Parallel fan-out | Yes | Yes | Yes, when permissions allow it |
| Worker resume | Yes | Yes, for cloud children | Limited foreground resume |
| Inspect worker events | Yes | Yes, for cloud sessions | Local session database, schema-probed |
| Cross-platform fleet | Yes | Yes | No |
| Cloud agent modes | Yes | Yes, for cloud children | No. Use local model profiles |
| Durable reminders | Yes | Cloud schedules or cloud child sessions | No |
| Automations | Yes | Yes | No |
| Devin Review triage | Yes | Yes | No. Use manual `gh` review triage |
| PR live takeover | Yes | Cloud lane only | No. Poll with `gh` during the open turn |
| Session search | Yes | Cloud session search | Local session database plus `devin list` when authenticated |
| Local Desktop UI control | No, except through Local Hands | Yes | Yes |

## Lane selection contract

1. Use `cloud-native` inside a cloud session.
2. Use `cloud-via-mcp` when the task needs cloud durability, VM isolation, cloud history, automations, Devin Review, or a platform matrix and the official Devin MCP server is connected.
3. Use `local-subagent` when the task is same-machine work and local subagents meet the contract.
4. Use `blocked` before side effects when no lane meets the contract.

A skill must choose the lane before naming tools in a worker brief. A local session must never emit a bare cloud-only tool call as if it were locally available.

## Probe interpretation rules

- CLI auth and Desktop auth can differ. A logged-out shell CLI does not prove Desktop is logged out.
- The local session database is an internal schema. Read it only after probing required tables and columns, and open it read-only.
- An OAuth challenge from `https://mcp.devin.ai/mcp` proves authentication is required. It does not prove Devin Desktop supports the OAuth flow.
- A plugin can declare the MCP server, but the user still controls connection and credentials.
