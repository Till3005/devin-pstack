# Local session evidence map

What `~/.local/share/devin/cli/sessions.db` and `~/.local/share/devin/cli/agent_logs/`
actually contain, measured on this machine 2026-12-12 (36 sessions, ~5.6 GB DB).
Row counts grow with use; the shapes below are the point, not the numbers.

## Tables

| Table | Rows | Contents | What it buys |
| --- | --- | --- | --- |
| `sessions` | 36 | `id`, `working_directory`, `workspace_dirs` (JSON), `model`, `agent_mode`, `created_at`/`last_activity_at` (ms epoch), `title`, `hidden`, `main_chain_id`, `metadata` | Workspace scoping, recency ordering, main-chain head for forest walking |
| `message_nodes` | 300,326 | Forest: `node_id` + `parent_node_id` per session; `chat_message` JSON with `role` (assistant 163k, tool 101k, system 30k, user 6k), `content`, `tool_call_id`, `metadata.extensions` | Transcript plus the tool-result join key and per-call timing/output metadata |
| `tool_call_state` | 82,545 across 24/36 sessions | Serialized `acp::ToolCall` (initial call) and `acp::ToolCallUpdate` (final state) per `(session_id, tool_call_id)` | Event-level tool evidence: inputs, outputs, diffs, exit codes, cwd |
| `live_row_times` | 154,416 | `row_key` = `tool:<tool_call_id>` / `thought:<msg_id>` / `text:<msg_id>` + `started_at` ISO | Ordering and start timestamps for ~98% of tool calls |
| `subagent_heads` | 567 | `agent_id` → `chain_node_id` (a `message_nodes.node_id`), `updated_at` | Subagent structure per session |
| `session_window_tools` | 19 | `window_tools_json` = `{"sent": [tool definitions]}` | Which tools the session could call (provenance, low value) |
| `prompt_history` | 7 | Raw prompt strings + `is_shell` flag | Thin; CLI prompt echoes only |
| `message_search` | FTS5 | Index over user/assistant text content | Could back full-text search; the adapter currently scans itself |

## `tool_call_state` JSON variants

Discriminator: `kind` on the `acp::ToolCall`, plus
`_meta."cognition.ai/inferenceToolName"` (and the `tool_call_id` prefix) for
calls that carry no `kind`.

| `kind` / tool | Rows | `tool_call_json` | `tool_call_update_json` |
| --- | --- | --- | --- |
| `execute` | 48,502 | `rawInput.command`; command text also under `content[].resource` | `content[].content.text` output; `_meta."cognition.ai/cwd"`, `_meta.terminal_exit.exit_code` |
| `read` | 13,357 | `locations[].path`, `rawInput.file_path` | `status`, content |
| `edit` | 10,489 | `rawInput.file_path` | `content[].type="diff"` with `path`, `oldText`, `newText`, `_meta.linesAdded`/`linesRemoved` |
| `search` | 1,658 | `rawInput` | result content |
| `fetch` | 457 | `rawInput` | result content |
| `switch_mode` | 2 | `rawInput` | result content |
| (null) | 8,082 | non-ACP tools: `todo_write`, `run_subagent`, `get_output`, `kill_shell`, `read_subagent`, `skill`, `ask_user_question`, `mcp_*`, `request_scope`, `add_workspace_directory`, `sidekick`, `update_goal` | `status` |

Every populated row has both JSONs non-null; `source_node_ids` is NULL on all
rows (a dead join key — do not rely on it).

## The tool-result join

`message_nodes` rows with `role="tool"` (100,932 of them) carry
`chat_message.tool_call_id`, joining to `tool_call_state` on
`(session_id, tool_call_id)`. Their `metadata.extensions` carry:

- `chisel/tool_call_timing`: `started_at`, `finished_at`, `duration_ms`
- `chisel/terminal_output`: `text`, `cwd`, `exit.exit_code`
- `chisel/tool_result_meta`: `success`, `kind`
- `telemetry.operation` (inference tool name)

More tool nodes exist than `tool_call_state` rows (~18k extra): tool results
whose initial `ToolCall` was never committed (interrupted resolutions,
subagent-side calls). The join is `LEFT JOIN` semantics — an event is real
even when its state row is missing.

## Coverage caveats

- 24 of 36 sessions have `tool_call_state`. The 12 without are `/`-cwd or
  zero-tool sessions — coverage of *work* sessions is effectively complete.
- `live_row_times` covers ~97.6% of `tool_call_state` rows; fall back to the
  tool node's `tool_call_timing` extension or `created_at`.

## `agent_logs/*.json` — opt-in, not dependable

ATIF-v1.7 exports (`schema_version`, `session_id`, `agent` incl.
`tool_definitions`, `steps[]`, `final_metrics`). Written only when the CLI is
invoked with `--export [PATH]` ("Exports after each turn. Uses a default path
if no path is provided"); default target is `agent_logs/devin-<session>.json`.
Exactly one file exists on this machine (`devin-gamy-shape.json`, a scripted
smoke session). Consume opportunistically; never require it.

## OTel

The binary carries `OtelExportConfig` (`logs_endpoint`, `metrics_endpoint`,
`disable_tool_logging`, …) — an upstream-managed export stream, not local
files. When a user enables it, the same event concepts the adapter exposes
(tool call, result, timing) arrive there. Noted as a plug point only.

## Not exploited (and why)

- `message_search` FTS — the adapter's own term scan already dedupes via the
  main-chain walk; FTS would add a second ranking to audit. Candidate later.
- `session_window_tools` — provenance only; nothing the skills need.
- `prompt_history`, `rendered_commits`, `refinery_schema_history`,
  `app_state` — internal bookkeeping, no skill-facing signal.
- `source_node_ids` — NULL everywhere.
