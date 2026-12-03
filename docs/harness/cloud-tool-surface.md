# Cloud tool surface — live snapshot

*2026-12-03. Enumerated inside a real Devin Cloud session
(`8714671f4a44403cb987cf5de1faccd0`) through `scripted_tools`
`list_tools()`, which is the in-session enumeration mechanism. This is
the project's first ground-truth cloud capability map; earlier claims
rested on documentation and name matching. Treat this as a dated
snapshot — the catalog can drift with accounts and rollouts.*

*Round 2 (same day, session `a487374bdb5542e8af94d276fc12f4a2`, lite
mode) depth-probed the verified tools and recorded exact parameter
shapes — see the annotated sections below and
[verification-matrix.md](./verification-matrix.md) for verdicts.*

*Round 3 (same day, session `08043ad68f6c482f811a7b94f225571b`,
human-started `free-for-teams` mode, zero quota) re-enumerated the
whole surface — 135 tools — and re-ran the read-only probes. See the
free-mode diff below.*

*Round 4 (same day, same session) behaviorally verified the mutating
git tools end to end against the disposable private repo
`Till3005/pstack-probe-sandbox` and captured their verbatim parameter
schemas — see the schema reference under Git below.*

*Round 5 (same day, same session) swept the 29 never-probed tools:
threat search, the review/billing/schedule/MCP suite, org and self
reads, shared files, and `describe_audio` ran behaviorally; eight
tier-b mutator schemas were captured without invocation. Verbatim
schemas and verdicts are in the round-5 section at the end. A new
boundary surfaced: shared-file subscribe/delete return a
permission-pending response instead of executing.*

*Round 6–7 (same day, same session) made `devin_session_interact`
behavioral — self-get, cursor-paginated `get_messages`, `message` send,
cross-session wake with a ~15s reply, and the harvest caveat that
replies to interact messages route to the sender live and never reach
the target's transcript. Mutating-action schemas captured, never
invoked. See the round 6–7 section at the end.*

Seven tools are directly callable in the round-1 fusion session:
`__tool_search__`, `message_user`, `read_page_content`, `run_workflow`,
`scripted_tools`, `stop`, `testing_agent`. The 121 below load through
`scripted_tools`.

## Free-mode surface diff (round 3, 135 tools)

The free session's `scripted_tools list_tools()` printed `COUNT 125`,
and exact `__tool_search__` probes confirmed 10 more directly callable
tools the catalog omits: `__tool_search__`, `scripted_tools`,
`message_user`, `stop`, `read_page_content`, `testing_agent`,
`list_secrets`, `request_secret`, `report_blocker`, `run_workflow`.
`list_tools()` reports the catalog count only — direct/harness tools
never appear in it, so a true total needs both probes.

Against the fusion surface above (121 cataloged + 7 direct = 128):

- **+9 in free**: `read`, `write`, `edit`, `MultiEdit`, `grep`,
  `find_file_by_name` (a real file-editing surface — free workers can
  read and edit files directly) plus the direct tools `list_secrets`,
  `request_secret`, `report_blocker`.
- **−2 not in free**: `view_image`, `devin_campaign_manage`.
- `testing_agent` is mode-dependent: present in fusion and free,
  absent in lite. `run_subagent` is absent from every cloud surface
  enumerated (fusion, lite, free) — no cloud mode seen spawns
  in-session subagents.

## Git (35)

`git_add_assignees`, `git_add_labels`, `git_branch_protection`,
`git_ci_job_logs`, `git_close_pr`, `git_comment_on_issue`,
`git_comment_on_pr`, `git_commit_checks`, `git_convert_pr_to_draft`,
`git_create_issue`, `git_create_label`, `git_create_pr`,
`git_delete_comment`, `git_edit_comment`, `git_explain_repo_access`,
`git_list_issues`, `git_list_labels`, `git_list_prs`, `git_list_repos`,
`git_mark_pr_ready_for_review`, `git_pr_checks`, `git_pr_events`,
`git_remove_assignees`, `git_remove_labels`, `git_repo_info`,
`git_request_reviewers`, `git_stack`, `git_stop_watching_pr`,
`git_submit_pr_review`, `git_take_over_pr`, `git_update_issue`,
`git_update_pr`, `git_update_pr_base`, `git_view_issue`, `git_view_pr`

The full babysit set exists: `git_view_pr`, `git_pr_checks`,
`git_take_over_pr`, `git_stack`, `git_pr_events`, `git_comment_on_pr`.
Read tools return real data (verified against cli/cli#15213). The
mutating set is verified end to end (round 4): PR create → comment →
read-back → takeover → stack → events → close ran against a
disposable private repo.

#### Mutator schemas (round 4, verbatim)

Captured from `list_tools()` in the free session — undocumented
elsewhere:

```text
tools.git_comment_on_pr(*, repo: str, pull_number: int, body: str, path: str | None = None, line: int | None = None, side: str | None = None, commit_id: str | None = None, in_reply_to: str | None = None, resolve_thread_id: str | None = None)
tools.git_take_over_pr(*, repo: str, pull_number: int)
tools.git_stack(*, action: str, repo: str, pr_numbers: list | None = None, stack_number: int | None = None, pull_number: int | None = None)
tools.git_pr_events(*, repo: str, pull_number: int, category: str, cursor: str | None = None)
tools.git_create_pr(*, draft: bool, base_branch: str, body: str, head_branch: str, repo: str, title: str, author_user_id: str, labels: list | None = None)
tools.git_close_pr(*, repo: str, pull_number: int)
tools.git_repo_info(*, repo: str)
```

Behavioral facts from the same probes:

- `git_create_pr` has a hidden required param: `author_user_id` — a
  call without it fails schema validation.
- `git_comment_on_pr` doubles as the inline-review tool — `path`,
  `line`, `side`, `commit_id`, `in_reply_to`, and `resolve_thread_id`
  address review threads, not just the PR conversation.
- `git_stack` action `create` requires `pr_numbers` with at least 2
  PRs ordered bottom-to-top (verbatim validation error); a single-PR
  stack cannot be created.
- `git_pr_events` paginates per `category` with `cursor`; a full
  listing ends with `This is the last page of <category>.`
- `git_close_pr` closes without merging — cleanup left the sandbox
  `main`-only.
- `git_explain_repo_access` requires an account ID (`Explain repo
  access failed: Account ID is required`).

## Devin platform (34)

Sessions: `devin_session_create`, `devin_session_events`,
`devin_session_insights`, `devin_session_interact`,
`devin_session_search`

`devin_session_search` (verified, round 2): BM25 `query` over session
titles and messages — matches exact words only. Filters: `user_ids`,
`origins`, `category`, `tags`, timestamps, `parent_session_id`,
`session_ids`. Paginated `first`/`after`. Returns PR URLs with states.

`devin_session_insights` (verified, round 2): `action` ∈
`list`/`get`/`generate`; `session_id` required for `get`/`generate`.
`get` returns title/status/url and session fields; the analysis blob
exists only after `generate` — it is generate-then-poll, not eager.

Scheduling and automations: `devin_automation_manage`,
`devin_reminder_manage`, `devin_schedule_manage`,
`devin_playbook_manage`

Wiki and knowledge: `devin_ask_wiki_question`, `devin_generate_wiki`,
`devin_list_wiki_repos`, `devin_read_wiki_contents`,
`devin_read_wiki_structure`, `devin_docs`

Review: `devin_review_billing_manage`, `devin_review_manage`,
`devin_review_settings_manage`, `devin_reviewer_manage`

Org and admin: `devin_billing_tag_manage`, `devin_blueprint_test`,
`devin_bot_create`, `devin_campaign_manage`, `devin_code_scan_manage`,
`devin_environment_current`, `devin_environment_list`,
`devin_find_setting`, `devin_list_integrations`,
`devin_mcp_server_manage`, `devin_oncall_manage`,
`devin_shared_file_manage`, `devin_threat_search`, `devin_user_list`,
`devin_user_lookup`

Capabilities pstack had never documented include wikis, campaigns, code
scans, on-call, threat search, playbooks, schedules, shared files, and
session insights/search/interact.

## Workflows and subagents (5)

`get_workflow_output`, `kill_workflow`, `message_workflow_agent`,
`read_subagent`, `set_workflow_agent_soft_time_limit`

`run_workflow` itself is directly callable, not cataloged. Verified
end to end in round 2 (run `wfr-5e47ef80a1b64fe283b723f278d24375`).

- Parameters: `workflow_name` (str, ≤100 chars, `[a-zA-Z0-9_-]`),
  `script_path` (absolute path; file is read once at start), `run_id`
  (optional `"wfr-..."` to resume an existing run).
- Script format: must define `async def main()` whose first call is
  `await register_workflow(meta)` and end with `asyncio.run(main())`.
- `agent(prompt, phase, schema, label?, mode?, repos?, vm_mode?,
  session_id?, soft_time_limit_minutes?)` — `mode` ∈
  `normal`/`fast`/`lite`/`ultra`/`fusion`; `lite` works for trivial
  units. Each `agent()` call spawns a real child session.
- Returns `run_id` immediately; completion arrives in-session as a
  `<workflow_completion_notification>` event.
- `get_workflow_output(run_id, timeout_secs? ≤ 7 days)`: final output
  once finished; while running, a progress snapshot (agent statuses +
  `log()` lines + per-phase ACU rollup).
- `kill_workflow`, `message_workflow_agent`, and
  `set_workflow_agent_soft_time_limit` exist for mid-run control —
  schemas captured, untested (the round-2 run finished too fast to
  need them).
- Environment: the workflow shim bootstrap uses `int | None`, so
  `python3` must resolve to ≥3.10 on the session box — macOS system
  python3.9 crashes `_bootstrap.py` (TypeError, line 97). Fix on such a
  box: point `python3` at a newer interpreter (e.g. symlink to
  homebrew python3.12); resume then succeeded in ~60s.

## Browser and computer (4)

`browser_console`, `browser_preview`, `computer`, `save_browser_profile`

## Shell, files, and environment (12)

`exec`, `get_output`, `kill_shell`, `write_to_process`,
`download_attachment`, `upload_attachment`, `shared_file_sync`,
`notebook_edit`, `notebook_read`, `read_build_logs`,
`read_environment_config`, `update_environment_config`

## Media and artifacts (5)

`view_image`, `describe_audio`, `generate_image`,
`html_artifact_create`, `html_artifact_compile`

`generate_image` (verified, round 2): `{prompt, output_path?,
input_image_paths? ≤16, quality?: low/medium/high, size?: "WxH"}` —
saves the file locally AND returns the image inline. Backend:
`gpt-image-2.6-flare`.

`html_artifact` (verified, round 2): two-step —
`html_artifact_create(body_path, template)` writes a starter body plus
`/tmp/kit.d.ts` component reference; edit the body;
`html_artifact_compile(body_path, output_path, data_path?,
overwrite?, screenshot?, screenshot_width?)` produces a self-contained
HTML file (max 35 MB). Templates: `data_report`, `diagram`,
`process_plan`, `blank`. The `devin-artifact` skill documents the
component kit.

## MCP (4)

`mcp_call_tool`, `mcp_list_servers`, `mcp_list_tools`,
`mcp_read_resource`

## Skills and memory (5)

`skill_invoke`, `skill_list`, `skill_search`,
`search_skills_and_knowledge`, `memory_sync`

`memory_sync` (verified, round 2): memory is plain Markdown in a
per-user git checkout (`~/memory/<user>/`); entries are one-line
bullets with `[source/added/confidence]` tags. There are no keys,
scopes, or TTL — persistence is the git repo itself. `memory_sync`
git-commits and merges (returned "Synced 7 files"); deletion = edit
the file and sync again.

## Tasks (4)

`task_create`, `task_get`, `task_list`, `task_update`

Full CRUD round-trip verified in round 2 (create → list read-back →
update state transitions), real task IDs returned.

## Communication and session control (13)

`slack`, `wait`, `cancel_question`, `code_scan_setup_form`,
`extend_context`, `fetch_pr_template`, `manage_plugin`,
`propose_new_repo`, `rename_title`, `request_local_machine`,
`rotate_session`, `web_get_contents`, `web_search`

`propose_new_repo` (probed, round 2): `{name (no owner prefix),
description?, private? default true}` — but it only sends the user a
click-card; autonomous repo creation is impossible and the tool
description forbids CLI or provider-API workarounds ("This is the only
way to create one"). Do not plan workflows that need a repo created
inside the session.

## Round-5 sweep — novel-target verdicts (free session `08043ad6`)

All 29 never-probed targets were confirmed present on the free
surface. What ran behaviorally, verbatim where quoted:

- `devin_session_interact` — VERIFIED. Schema:
  `(*, action: get|message|sleep|terminate|archive|unarchive|get_messages|get_attachments|set_tags|rename|forward_to_slack, session_id: str|list, summary?: bool, first?: int, after?: str)`.
  `get` on the probing session returned live running/working status.
  With `session_id` accepting a list and message/sleep/terminate/
  set_tags/rename/forward_to_slack actions, any session is a control
  plane over other sessions — cloud-side orchestration between
  sessions does not require the REST API.
- `devin_threat_search` — VERIFIED live feed, not a stub: `Total:
  1000`, `Showing 5`; first hit "BO Team exploits Log4Shell
  (CVE-2021-44228) in unpatched VMware vCenter 7.0.3".
- Review/billing suite — VERIFIED read paths.
  `devin_review_settings_manage` returned real settings: "Posted to
  the PR: bugs, security", CI checks on, PR link on, effort normal,
  spend managed default. `devin_reviewer_manage`: "No custom
  reviewers yet." `devin_review_billing_manage` (`*, action:
  list|set|delete`, `first=50`, `after?`, `git_connection_id?`,
  `repo_name?`, `target_org_id?`, `target_budget_id?`) 404'd on
  `repo-billing-rules`. `devin_billing_tag_manage`: "billing tags
  are not enabled for this organization". `devin_review_manage` was
  not read — every read action requires `pr_url`, and repo access
  was forbidden on the org connection.
- `devin_schedule_manage` — valid empty: "No scheduled sessions
  found."
- `devin_mcp_server_manage` — NO `list` action. The schema offers
  only `install|resolve_install|update|delete|enable|disable`, so
  installed MCP servers cannot be enumerated read-only from inside
  a session.
- Org reads — `devin_environment_current`: standalone environments
  not enabled; no organization-wide blueprint ("No
  organization-wide blueprint found"). `list_secrets` returns names
  only — `GOOGLE_PASSWORD`, `X_passwordreal` on this org; values are
  never exposed. `devin_user_list`: one user, admin.
  `devin_session_events` + `devin_session_interact get` returned
  the session itself; `selected_devin_mode: free-for-teams` is
  annotated by the session as a picker selection, not runtime
  confirmation.
- `devin_shared_file_manage` + `shared_file_sync` (`*, name?: str,
  note?: str, urgent?: bool`) — PARTIAL. File create and read-back
  verified byte-exact, but `subscribe` and `delete` both returned
  "Permission requested... This action has NOT happened yet" — a
  permission-pending surface where the tool requests an interactive
  grant instead of executing. `shared_file_sync` was unusable (no
  synced file existed). Cleanup of the probe file
  `ctx-2fed644340698280b1e096cc86854fd1.md`
  (`sf-c2c1b17ef929452fb24dbae4f18caaef`) is unconfirmed — the
  delete is pending, not done.
- `describe_audio` — VERIFIED behaviorally: a real wav analyzed to
  "There is no speech present; a [sound] can be heard at 00:00.",
  deleted after.
- Tier-b schemas captured, NEVER invoked (invoke-risk discipline
  held): `rotate_session`, `request_local_machine`,
  `devin_bot_create`, `manage_plugin`, `kill_workflow`,
  `message_workflow_agent`, `get_workflow_output`,
  `set_workflow_agent_soft_time_limit`. `manage_plugin` has no
  read-only action (`create|update|delete|install|uninstall`). The
  drained report carried only the three compact schemas transcribed
  above; the remaining tier-b bodies stayed in-session under the
  4000-char event cap, so they are recorded but not quoted here.
- Judgment-tier skips, recorded for future probe design:
  `extend_context` mutates the context budget;
  `save_browser_profile` persists browser state;
  `code_scan_setup_form` renders human UI; `devin_blueprint_test`
  provisions an authoring VM.

## Round 6–7 — `devin_session_interact` behavioral (free session `08043ad6`)

All zero-quota, all inside `free-for-teams` with no mode or billing
restriction text on any call:

- `get` on self returns full fields including the `pull_requests`
  list; `get_messages` paginates by cursor; `message` send verified
  end to end.
- Cross-session wake is real and fast: `message` to a parked sibling
  woke it, the sibling executed, and its reply arrived in ~15 seconds.
- **Harvest caveat** — the lane's critical operating rule: the reply
  routed to the sender session as a live event and is NOT recorded in
  the sibling's own transcript, confirmed absent through two
  independent read paths (REST `messages` and interact
  `get_messages`). `waiting_for_user` cannot distinguish
  answered-correctly from parked. Durable harvest therefore requires
  the worker to post its report as a normal message in its own
  transcript, and verdicts need content verification, never status.
- Negative control: a bogus session id returns a clean
  `HTTP 403 Forbidden` surfaced as an MCP tool error.
- Mutating-action schemas captured, NEVER invoked (invoke-risk
  discipline held): `terminate(archive_on_terminate?)`, `sleep`,
  `archive`/`unarchive(mark_done?)`, `rename(title)`, `set_tags`
  (full replacement), `forward_to_slack(request_id, channel?,
  thread_ts?)`, `message(message|forward_user_message_ids,
  attachment_urls?, notify_on_response?)` — of these only `message`
  was exercised, for plain sends.
