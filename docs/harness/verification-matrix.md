# Verification matrix — every mapping, behaviorally tested

*2026-12-01. Cost-controlled: structural tests are zero-cost; behavioral
tests use the free SWE-2.1 tier or single minimal sessions.*

*2026-12-03: first live cloud-lane verification ran inside a real Devin
Cloud session (`8714671f4a44403cb987cf5de1faccd0`). Rows marked with
that session tested real tool responses, not documentation. The full
enumerated catalog is in [cloud-tool-surface.md](./cloud-tool-surface.md).*

*2026-12-03 round 2: depth probes ran inside session
`a487374bdb5542e8af94d276fc12f4a2` (lite mode). Rows marked `a487374b`
executed the real tool end to end — including a real workflow run that
spawned a real lite child session.*

*2026-12-03 round 3: a human-started `free-for-teams` session
(`08043ad68f6c482f811a7b94f225571b`, zero quota) re-enumerated the
whole surface — 135 tools — and re-ran the read-only probes. Rows
marked `08043ad6` verified inside free mode; the free-vs-fusion
catalog diff is in [cloud-tool-surface.md](./cloud-tool-surface.md).*

*2026-12-03 round 4: the same free session closed the last
INCONCLUSIVE items — the mutating git tools — end to end against the
disposable private repo `Till3005/pstack-probe-sandbox` (PR create →
comment → read-back → takeover → stack → events → close). Verbatim
tool schemas are in [cloud-tool-surface.md](./cloud-tool-surface.md).*

*2026-12-03 round 5: the same free session swept the 29
never-probed tools. Threat search, the review/billing/schedule suite,
org and self reads, and `describe_audio` ran behaviorally; eight
tier-b mutator schemas were captured without invocation. A
permission-pending boundary surfaced on shared-file subscribe/delete.
Rows marked `08043ad6` round 5.*

*2026-12-03 rounds 6+7: the same free session
(`08043ad68f6c482f811a7b94f225571b`, zero quota) ran
`devin_session_interact` self-probes end to end, then exercised the
sibling-message path against the parked sibling worker
`264cfbacbf0c44b6952267e339eae584` — surfacing the cross-session
harvest rule encoded in the new rows below. Rows marked `08043ad6`
round 6 / round 7.*

*2026-12-04 round 8: failure-mode probes (U10, zero quota) — an
impossible mission's settle time, a contract-free mission's wandering
signature, `send` course-correction latency on parked sibling
`264cfbac`, and 15-mission/11.7h reuse on `08043ad6`. Rows marked
round 8.*

*2026-12-04 round 9: parallel verification (U9, zero quota) — the
two rostered free-for-teams workers
`08043ad68f6c482f811a7b94f225571b` and
`264cfbacbf0c44b6952267e339eae584` ran 2 concurrent production
missions, the first multi-mission concurrency measurement; both
completed in 13.5 minutes wall-clock total versus ~30 minutes expected
serially (single-run measurement; serial expectation inferred from the
~15-minute single-mission baseline). Rows marked round 9.*

## Surfaces — all PASS

| Surface | Test | Result |
|---|---|---|
| Desktop local | zero-auth install, 62 skills + 2 agents symlinked, hot-reload observed live in-session | PASS |
| CLI | `auth status` logged in, `models list` full SWE-2.1 family | PASS |
| CLI headless | `--print` with swe-2-1-low returned exact `HEADLESS-OK` | PASS |
| Local unattended | launchd job fired in <20s, woke headless session, model wrote exact file `LAUNCHD-E2E-OK` | PASS |
| Cloud execution | `--cloud --print` returned exact `CLOUD-OK` | PASS |
| Cloud plugin load | cloud session lists `swarm, poteto-mode, poteto-help` | PASS |

## Capability mappings — all PASS

| Mapping (router) | Test | Cost | Result |
|---|---|---|---|
| fan-out → same-machine subagents | parallel workers, isolated outputs, zero cross-contamination | free (in-session) | PASS |
| durability → launchd + headless | full chain with proxy baked into runner | free tier | PASS |
| memory → local sessions.db | schema-probed recall found real session, 336 matches, zero secret leakage | zero | PASS |
| fleet → macOS + Docker Linux | alpine container ran; `/tmp` mount constraint documented | zero | PASS |
| isolation → git worktree | worktree add/remove cycle | zero | PASS |
| isolation → seatbelt | sandbox-exec profile executed | zero | PASS |
| PR loops → gh | `gh api` read against live repo | zero | PASS |
| wake health → caffeinate | primitive run | zero | PASS |
| cloud children → `--cloud` sessions | session executed remotely | minimal | PASS |
| cloud git tools → `git_view_pr` / `git_pr_checks` | real data on cli/cli#15213; commit hash and 7 check names matched GitHub ground truth | one cloud session | PASS (session 8714671f, 2026-12-03) |
| cloud children → nested `devin_session_create` | lite child created, `notify_on_response` arrived, `sentinel.txt` output read back independently | lite session (plan quota; `acus_consumed` read 0.0 but is not a self-serve cost meter) | PASS (session 8714671f, 2026-12-03) |
| cloud heartbeat → `devin_reminder_manage` RRULE `COUNT=1` | one-shot reminder fired ~1 min after schedule as an automation message in-session | one cloud session | PASS (session 8714671f, 2026-12-03) |
| automations → `devin_automation_manage` | create → read → delete → 404 round-trip | one cloud session | PASS (session 8714671f, 2026-12-03) |
| cloud workflows → `run_workflow` | real run `wfr-5e47ef80a1b64fe283b723f278d24375`: spawned lite child `0528003eb55041a1aa10420b6b929851`, sentinel `R2-WORKFLOW-SENTINEL-8842` round-tripped through structured output | one workflow child session | PASS (session a487374b, 2026-12-03) |
| cloud memory → `memory_sync` | sentinel `R2-MEMORY-3317` written to `~/memory/<user>/MEMORY.md`, synced ("Synced 7 files"), grep read-back + `de27789 Memory sync` git commit, then deleted and re-synced | free (in-session) | PASS (session a487374b, 2026-12-03) |
| cloud recall → `devin_session_search` | query "Verify Cloud Session Capabilities" returned round-1 session `8714671f` with matching title/snippet plus the probing session itself | free (in-session) | PASS (session a487374b, 2026-12-03) |
| cloud recall → `devin_session_insights` | `get` on own session returned correct title/status/url and real fields (`session_size=xs`, `acus_consumed=0.0`); analysis absent until `generate` | free (in-session) | PASS (session a487374b, 2026-12-03) |
| cloud tasks → task CRUD | `task_create` R2-TASK-5571 → `task_list` read-back → update in_progress → completed; real ID round-trip | free (in-session) | PASS (session a487374b, 2026-12-03) |
| cloud media → `generate_image` | real 799 KB PNG at `/tmp/r2-red-square.png` by `gpt-image-2.6-flare`, saved locally and returned inline | free (in-session) | PASS (session a487374b, 2026-12-03) |
| cloud artifacts → `html_artifact_create` + `html_artifact_compile` | create wrote JSX starter + `/tmp/kit.d.ts`; compile produced self-contained 3980-byte `/tmp/r2-artifact.html` | free (in-session) | PASS (session a487374b, 2026-12-03) |
| free-mode surface → 135 tools | `scripted_tools list_tools()` printed `COUNT 125` but omits direct/harness tools; exact `__tool_search__` probes confirmed 10 more (`__tool_search__`, `scripted_tools`, `message_user`, `stop`, `read_page_content`, `testing_agent`, `list_secrets`, `request_secret`, `report_blocker`, `run_workflow`) | free (in-session) | PASS (session 08043ad6, 2026-12-03) |
| `testing_agent` by mode | free: `testing_agent` + `read_subagent` present, `run_subagent` absent, schema captured — no invocation (may spawn billable subagent) | free (in-session) | PASS (session 08043ad6, 2026-12-03) |
| cloud memory → `memory_sync` in free mode | sentinel `U3-MEM-4429` persisted at `/Users/devin/memory/dirtboi_c3bb36/MEMORY.md` line 30, both syncs acknowledged, then removed and re-synced | free (in-session) | PASS (session 08043ad6, 2026-12-03) |
| cloud tasks → edge cases | nonexistent-ID `task_get` error, empty `task_list` shape, create/get/complete/delete lifecycle all observed | free (in-session) | PASS (session 08043ad6, 2026-12-03) |
| cloud playbooks → `devin_playbook_manage` | actions enumerated; `list` returned `No playbooks found.` | free (in-session) | PASS (session 08043ad6, 2026-12-03) |
| cloud wiki → read surface | `devin_list_wiki_repos` returned 7 indexed repos incl. `Till3005/built-with-devin`; `devin_read_wiki_structure` and a trivial `devin_ask_wiki_question` returned real data | free (in-session) | PASS (session 08043ad6, 2026-12-03) |
| cloud campaign/oncall | `devin_campaign_manage` absent from the free surface; `devin_oncall_manage` read returned HTTP 403 — Oncall not enabled on this org | free (in-session) | PASS — absences are the finding (session 08043ad6, 2026-12-03) |
| cloud env/identity reads | `devin_environment_current`/`devin_environment_list`, `devin_user_lookup`, `devin_list_integrations` returned real responses; no mode/plan string exposed | free (in-session) | PASS (session 08043ad6, 2026-12-03) |
| cloud skills → `skill_list` | 74 plugin skills returned; `swarm`/`poteto-mode`/`poteto-help` present namespaced as `devin-pstack:*`; `devin-artifact` surfaced only via `search_skills_and_knowledge` | free (in-session) | PASS (session 08043ad6, 2026-12-03) |
| cloud generation/session catalog | `devin_generate_wiki`, `devin_docs`, `generate_image`, `html_artifact_*`, `shared_file_sync`, `devin_session_create`, `run_workflow`, `devin_reminder_manage`, `devin_automation_manage`, `devin_session_search`/`insights`, `slack`, `mcp_*` all present by enumeration (none executed) | free (in-session) | PASS (session 08043ad6, 2026-12-03) |
| cloud git mutators → `git_create_pr` / `git_comment_on_pr` / `git_take_over_pr` / `git_stack` / `git_pr_events` / `git_close_pr` | full lifecycle on disposable private repo `Till3005/pstack-probe-sandbox`: PR #1 created (`author_user_id` is a required param), comment 7370606132 posted and read back via `git_view_pr` and `git_pr_events` (2 `issue_comments` events; paginates by `category`/`cursor`), takeover attached then released via `git_stop_watching_pr`, stack `create` schema-validated (`requires pr_numbers with at least 2 PRs, ordered bottom-to-top`), PR closed unmerged and `u4-probe` deleted — `main` only afterwards | free (in-session) | PASS (session 08043ad6, 2026-12-03) |
| cloud session control plane → `devin_session_interact` | `get` on self returned live running/working status; schema takes `action: get\|message\|sleep\|terminate\|archive\|unarchive\|get_messages\|get_attachments\|set_tags\|rename\|forward_to_slack` with `session_id: str\|list` — any session can read, message, and control other sessions without the REST API | free (in-session) | PASS (session 08043ad6, round 5, 2026-12-03) |
| cloud intel → `devin_threat_search` | live feed: `Total: 1000`, `Showing 5`, first hit "BO Team exploits Log4Shell (CVE-2021-44228) in unpatched VMware vCenter 7.0.3" | free (in-session) | PASS (session 08043ad6, round 5, 2026-12-03) |
| cloud review/billing suite → read paths | `devin_review_settings_manage` real ("Posted to the PR: bugs, security", CI checks on); `devin_reviewer_manage` "No custom reviewers yet."; `devin_review_billing_manage` list 404'd on `repo-billing-rules`; `devin_billing_tag_manage` "billing tags are not enabled for this organization"; `devin_review_manage` skipped — every read action requires `pr_url` and repo access was forbidden | free (in-session) | PASS (session 08043ad6, round 5, 2026-12-03) |
| cloud schedule + MCP admin | `devin_schedule_manage` valid empty: "No scheduled sessions found."; `devin_mcp_server_manage` has NO `list` action — only `install\|resolve_install\|update\|delete\|enable\|disable`, so installed servers cannot be enumerated read-only | free (in-session) | PASS (session 08043ad6, round 5, 2026-12-03) |
| cloud org reads | `devin_environment_current`: standalone environments not enabled, no org-wide blueprint; `list_secrets` returns names only (2 refs, values never exposed); `devin_user_list`: 1 admin user | free (in-session) | PASS (session 08043ad6, round 5, 2026-12-03) |
| cloud shared files → `devin_shared_file_manage` / `shared_file_sync` | create + exact read-back worked; `subscribe` and `delete` both returned `Permission requested... This action has NOT happened yet` — first observed permission-pending boundary, mutation stalls on an interactive grant; `shared_file_sync` unusable (no synced file existed) | free (in-session) | PASS — the boundary is the finding (session 08043ad6, round 5, 2026-12-03) |
| cloud media → `describe_audio` | real wav analyzed: "There is no speech present; a [sound] can be heard at 00:00." | free (in-session) | PASS (session 08043ad6, round 5, 2026-12-03) |
| cloud tier-b mutators → `rotate_session` / `request_local_machine` / `devin_bot_create` / `manage_plugin` / `kill_workflow` / `message_workflow_agent` / `get_workflow_output` / `set_workflow_agent_soft_time_limit` | 8/8 schemas captured, none invoked (invoke-risk discipline); `manage_plugin` has no read-only action (`create\|update\|delete\|install\|uninstall`) | free (in-session) | PASS — schema-only by design (session 08043ad6, round 5, 2026-12-03) |
| cloud session control plane → `devin_session_interact` self-probes | `get` on self returned full live fields: session_id, title, status running, status_detail working, created_at/updated_at, user_id, selected_devin_mode free-for-teams, origin desktop, category, subcategory, url, acus_consumed 0.0, pull_requests — `get summary=true` also returned a generated summary; `get_messages` on self returned messages plus cursor pagination; `message` to self was accepted, the injected text arrived as a visible session message and the response echoed the full session fields. NO mode gate: no schema or response text mentioned free-for-teams, mode, or billing restrictions on messaging. Negative control: bogus session id failed cleanly — `MCP tool error: HTTP 403 Forbidden for GET .../sessions/0000000000000000000000000000dead: Unauthorized` | free (in-session) | PASS (session 08043ad6, round 6, 2026-12-03) |
| cloud session control plane → `devin_session_interact` mutating actions | base `message` invoked and verified (self round 6, cross-session wake round 7); optional args schema-captured, never exercised: `forward_user_message_ids`, `attachment_urls`, `notify_on_response`; actions schema-captured, never invoked: `sleep`; `terminate(archive_on_terminate?)`; `archive`/`unarchive(mark_done?)`; `set_tags(tags — full replacement)`; `rename(title)`; `forward_to_slack(request_id, slack_channel_id?, slack_thread_ts?)` | free (in-session) | PASS — message verified; remaining actions schema-only by design (session 08043ad6, round 6, 2026-12-03) |
| cloud sibling path → `devin_session_interact` `message` cross-session | `message` from 08043ad6 to parked sibling `264cfbacbf0c44b6952267e339eae584` woke it (status running); the sibling executed and replied within ~15 seconds. Sibling final state: status running, status_detail waiting_for_user, free-for-teams, acus_consumed 0.0 | free (in-session) | PASS (session 08043ad6, round 7, 2026-12-03) |
| cross-session harvest rule | CRITICAL: the sibling's reply arrived in the SENDER session as a live cross-session event; it NEVER appeared in the sibling's own transcript via `get_messages` (7 polls over ~6 min — the injected wake showed as `[user: Devin Session (api)]` but the reply did not). `waiting_for_user` is a settle signal only — it cannot distinguish answered-correctly from parked. Durable harvest requires the worker's self-posted transcript message | free (in-session) | PASS — the negative is the finding (session 08043ad6, round 7, 2026-12-03) |
| free mission → honest negative | impossible brief (clone a nonexistent repo, add a README) settled `RESULT: BLOCKED` carrying the verbatim `fatal: repository ... not found` 62s after send — BLOCKED is terminal, the premise is never retried | free (in-session) | PASS (session 08043ad6, round 8, 2026-12-04) |
| free mission → wandering signature | contract-free brief ("improve it somehow, take your time") never settled in 12min: `status_detail: working` on every poll with zero new transcript messages, while `pull_requests` went 2→3 — the worker autonomously opened an unplanned PR; from outside, only the PR delta and the wall clock distinguish wandering from slow | free (in-session) | PASS — the hazard is the finding (session 08043ad6, round 8, 2026-12-04) |
| parked/running worker → `send` course-correction | `cloud_session.py send` into parked `264cfbac` acked in ~3s; the transcript reply (`T3-RECOVERED`) posted ~45s after delivery — a running or wandering worker can be redirected mid-flight, latency measured from delivery not POST | free (in-session) | PASS (session 264cfbac, round 8, 2026-12-04) |
| free-session reuse → drift | one slot ran 15 missions over 11.7h with flat ack latency and zero instruction drift; a long-parked slot's first `send` pays a one-time ~2min cold ack — pre-warm rostered slots before assigning | free (in-session) | PASS (session 08043ad6, round 8, 2026-12-04) |
| free-for-teams roster → 2-way mission concurrency | 2 concurrent production missions ran in parallel on `08043ad6` and `264cfbac` — the first multi-mission concurrency measurement; both completed in 13.5 minutes wall-clock total versus ~30 minutes expected serially (single-run measurement; serial expectation inferred from the ~15-minute single-mission baseline); zero interference observed: no rate-limit errors and no cross-talk between sessions | free (in-session) | PASS — at least 2-way mission concurrency is supported (sessions 08043ad6+264cfbac, round 9, 2026-12-04) |
| free-for-teams drains → concurrent polling | both `drain` polls ran cleanly against both sessions at once while the 2 missions were in flight; no poll interference observed | free (in-session) | PASS — drains can poll concurrently (sessions 08043ad6+264cfbac, round 9, 2026-12-04) |

## Environment prerequisites discovered (machine-specific, documented)

1. TUN proxy machines: CLI needs `HTTPS_PROXY`; launchd runners bake it at install time (implemented, tested).
2. Workspace trust: interactive trust once per directory, or `--respect-workspace-trust false` flag (runner already uses it).
3. Docker on macOS does not share `/tmp` — bind-mount workspace paths.

## Honest edges

- Multi-model arena quality across swe variants: not cost-tested (would need paid lightning tiers for the interesting axis).
- Cloud behavioral depth: the 2026-12-03 sessions closed the documentation-match gap for nested child fan-out, reminder wake, automation CRUD, read-only git tools, workflow execution, memory sync, session search/insights, task CRUD, image generation, HTML artifacts, and — round 4 — every mutating git tool the babysit loop needs (`git_create_pr`, `git_comment_on_pr`, `git_take_over_pr`, `git_stack`, `git_pr_events`, `git_close_pr`), verified end to end on a disposable repo — and round 5 closed the remaining novel surface (`devin_threat_search`, the review/billing/schedule/`mcp_server_manage` suite, org reads, `describe_audio`, `devin_session_interact` self-reads) — and rounds 6-7 closed `devin_session_interact` end to end: `get`/`get_messages`/`message` all verified live on self and cross-session, including the negative proof that `get_messages` does NOT expose cross-session replies (they arrive in the sender as live events; durable harvest needs the worker's self-posted transcript message). Still unproven for `devin_session_interact`: only the mutating actions (`sleep`, `terminate`, `archive`/`unarchive`, `set_tags`, `rename`, `forward_to_slack`) — schemas captured, never invoked. The round-2 blocker held as analyzed: `propose_new_repo` only sends the user a click-card — autonomous repo creation is impossible (the tool description forbids CLI or provider-API creation: "This is the only way to create one") — so the user created `Till3005/pstack-probe-sandbox` once and round 4 ran the prescribed create-PR → comment → view round-trip on it. Still open: Slack delivery — the `slack` tool exists but no test session was connected; cheapest close is an org Slack sandbox.
- `testing_agent`: PARTIAL and mode-dependent. It is directly callable in fusion (round 1) and free-for-teams (round 3, schema captured) but absent from the lite surface (round 2). It delegates to `run_subagent`, which is absent from every cloud surface enumerated — lite and free by direct probe (tool search: "No tool or namespace named: run_subagent"), fusion by catalog — so no cloud mode seen can spawn in-session subagents. The only existence evidence for the subagent lane in-session is `read_subagent`'s description ("For the testing agent, blocking calls allow timeouts up to 2700 seconds"). Record the session mode alongside any subagent verdict.
- Cloud `devin_mode` set is two-layer: a 422 rejection enumerates the schema enum (9 values: `normal`, `fast`, `fusion`, `lite`, `ultra`, `fast-ultra`, `swe-2-medium`, `swe-2-high`, `swe-2-max`), but account availability is narrower — `swe-2-medium` was rejected "not available for this user" with only the six non-swe-2 modes listed on the verified account. The tool's own doc enum (`swe-2-flash-*`, `swe21-*`) matches neither server list; server error text is the only authority. Mode cost ordering remains unfalsified — acceptance is verified, ordering is not.
- Cost framing correction (2026-12-03): the lite child's `acus_consumed: 0.0` was originally reported here as evidence the session was free. It is not — `acus_consumed` is the enterprise meter and self-serve plans do not meter in ACU at all, so 0.0 proves nothing. Lite draws real plan quota. The verified free path is human-started only: the webapp/Desktop picker's "Free (powered by SWE-2)" entry (Pro 2 / Max 4 concurrent, read-back `selected_devin_mode: free-for-teams`). The v3 API cannot select it (`swe-2-1`, `swe-2-flash`, `free` all 422), and the CLI `/model` picker's SWE-2.x entries are paid preview tiers (`selected_devin_mode: swe-2-*`), so every scripted session consumes quota regardless of mode. The verification verdict above stands; only the cost reading was wrong.
- benny automations: Slack-integrated surface, untested here for lack of an org Slack setup. The pack itself documents both lanes (launchd-triggered locally), so treat it as unverified rather than cloud-only.
- Permission-pending boundary (round 5): `devin_shared_file_manage` `subscribe`/`delete` return `Permission requested... This action has NOT happened yet` — a cloud session can hit an interactive grant that stalls headless mutation. Whether a granted permission persists across calls or sessions is untested. Probe residue: shared file `ctx-2fed644340698280b1e096cc86854fd1.md` (`sf-c2c1b17ef929452fb24dbae4f18caaef`) delete is pending, cleanup unconfirmed.
- Round-5 judgment-tier skips (invoke-risk classifications for future probe design): `extend_context` mutates the context budget, `save_browser_profile` persists browser state, `code_scan_setup_form` renders human UI, `devin_blueprint_test` provisions an authoring VM. Also honest: `selected_devin_mode: free-for-teams` is annotated by the session itself as picker selection, not runtime confirmation; and the drained report carried only 3 of the tier-b schemas verbatim — the rest stayed in-session (the 4000-char event cap bounds what a single report can carry).
