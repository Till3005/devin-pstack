# Live-fire validation of plugin hooks

How the lifecycle hooks were verified end-to-end inside real runtime sessions
(2026-12-13), and how to re-run the method when the hook contract drifts.

## Why a dedicated method

`devin plugins info` listing hooks proves registration, not firing. Hooks are
fail-open by design: a crashing or silently mismatched hook leaves no trace in
the session and no error in the CLI log at INFO level. The only trustworthy
evidence is an artifact the hook itself produces inside a real session.

## Results

| hook | event | live evidence |
| --- | --- | --- |
| pstack-routing | SessionStart, UserPromptSubmit | state files written to `$PLUGIN_DATA/sessions/<sha256(session_id)>.json`; filename-to-session correlation proven by hashing (`festive-price` → `7ade6a2e…`); a natural interactive session (`calm-cadet`) activated on a prose mention |
| pstack-guard | PreToolUse, Stop | a `git commit` shell call intercepted in a scratch repo; the configured verify ran (marker-file proof); the commit never landed; the agent relayed the block reason |
| pstack-redact | PostToolUse | AWS-format secrets in a `read` tool result replaced before reaching the model; plaintext absent from the exported transcript; the agent reported the redaction and could not repeat the secret |
| pstack-routing | PostCompaction | not live-verified — unit-covered; the docs do not list `additionalContext` for this event (the standing documented unknown) |

## The method

1. **Artifact-first test design.** Every hook under test must leave evidence
   independent of transcript visibility: the routing hook's state file, a
   marker file appended by the guard's verify command, absence/presence of the
   plaintext in `--export` output for redaction.
2. **Probe-instrument the plugin cache copy** when firing itself is in doubt.
   Insert one line after the stdin read in the cached `.mjs` (under
   `~/.local/share/devin/cli/plugins_cache/cache/<plugin>/<sha>/`) appending
   the raw stdin to a log. Rerun, read the log, then restore the cache file
   from the repo copy (byte-identical, verify by checksum). Never edit the
   repo copy for this.
3. **Drive headless sessions** with
   `devin --respect-workspace-trust false --permission-mode smart --export <path> -p <prompt>`
   in a scratch directory. `--export` captures the transcript for
   content inspection.
4. **Correlate by hash.** State filenames are `sha256(session_id)`; session
   ids are listed in `~/.local/share/devin/cli/sessions.db` (`sessions` table),
   which also records working directory and title — enough to attribute any
   state file to a real session, including natural ones you did not script.

## Traps observed

- The managed runtime supplies `PLUGIN_DATA`, so state files land in the
  plugin cache `data/` directory, not the fallback
  `~/.local/share/devin/devin-pstack/sessions` (that fallback is what direct
  shell execution of the hook uses — a test artifact, not production).
- A guard config without `"version": 1` parses to null and silently disables
  the guard (schema strictness is deliberate; a null config means no consent).
- Headless sessions refuse untrusted workspaces unless
  `--respect-workspace-trust false` is passed. Note the CLI error for this
  recommends a config key (`respect_workspace_trust`) that the runtime does
  not read — an upstream defect, reproduced and documented here.
