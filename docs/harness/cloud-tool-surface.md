# Cloud tool surface — live snapshot

*2026-12-03. Enumerated inside a real Devin Cloud session
(`8714671f4a44403cb987cf5de1faccd0`) through `scripted_tools`
`list_tools()`, which is the in-session enumeration mechanism. This is
the project's first ground-truth cloud capability map; earlier claims
rested on documentation and name matching. Treat this as a dated
snapshot — the catalog can drift with accounts and rollouts.*

Seven tools are directly callable in the session: `__tool_search__`,
`message_user`, `read_page_content`, `run_workflow`, `scripted_tools`,
`stop`, `testing_agent`. The 121 below load through `scripted_tools`.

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
Read tools return real data (verified against cli/cli#15213). Mutating
tools are existence-verified only.

## Devin platform (34)

Sessions: `devin_session_create`, `devin_session_events`,
`devin_session_insights`, `devin_session_interact`,
`devin_session_search`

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

`run_workflow` itself is directly callable, not cataloged. Its
parameters are `script_path`, `workflow_name`, `run_id` (verified;
execution untested).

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

## MCP (4)

`mcp_call_tool`, `mcp_list_servers`, `mcp_list_tools`,
`mcp_read_resource`

## Skills and memory (5)

`skill_invoke`, `skill_list`, `skill_search`,
`search_skills_and_knowledge`, `memory_sync`

## Tasks (4)

`task_create`, `task_get`, `task_list`, `task_update`

## Communication and session control (13)

`slack`, `wait`, `cancel_question`, `code_scan_setup_form`,
`extend_context`, `fetch_pr_template`, `manage_plugin`,
`propose_new_repo`, `rename_title`, `request_local_machine`,
`rotate_session`, `web_get_contents`, `web_search`
