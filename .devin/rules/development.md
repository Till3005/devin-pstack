---
description: Contributor gates and the enforced-rules contract for the devin-pstack repo
trigger: always_on
---

# Agent instructions for devin-pstack

## Verify before finishing

```bash
python3 scripts/validate_plugin.py
python3 -m unittest discover -s tests
git diff --check
```

CI runs the same on every push and PR. Do not commit when any fail.

## Rule table — each rule paired with what enforces it

Rules without enforcement are wishes. This table exists so a repeated
mistake gets fixed at the highest level that works, per `/correct`.

| Rule | Enforced by |
| --- | --- |
| Retired lanes (`cloud-via-mcp`, `local-subagent`) never appear in active docs or skills | `validate_lane_names` in `scripts/validate_plugin.py` |
| Every `scripts/<name>` reference inside a skill resolves skill-locally or at repo root | `validate_script_references` in validator |
| Router lanes are exactly `cloud-native` / `local-full` / `blocked` in both `.md` table and `.yaml` | `validate_router_md_consistency` in validator |
| Router yaml and `route_execution.py` capability lists stay in sync | `validate_execution_router` in validator |
| `.mcp.json` must not exist — no cloud control-plane dependency | `validate_manifests` in validator |
| Both plugin manifests agree on shared fields | `validate_manifests` in validator |
| No live secrets in the tree | `validate_secrets` in validator |
| Credential files never committed | `.gitignore` (`.env`, `credentials.toml`, `*.pem`, `*.key`) |
| Skills never carry `disable-model-invocation` | `validate_cursor_vocabulary` in validator |
| Harness-residual vocabulary (`.cursor`, `subagent_type`, Cursor model slugs, …) stays out of `skills/`, `agents/`, `automations/`, `scripts/` | `validate_cursor_vocabulary` in validator |
| Shared scripts stay single-source at repo-root `scripts/`; skills reference through committed intra-repo symlinks | repo layout + `validate_script_references` |
| Cross-skill references use sibling-relative form (`../<skill>/`), never repo-root-relative | `validate_cross_skill_links` in validator |
| Context-limit warnings never reduce gates, evidence, or review quality | `validate_context_pressure` in validator |

## Judgment-call rules (docs level — nothing fails when skipped)

- Never apply regex transforms across prose without a semantic audit pass
  after. The validator checks structure, not meaning.
- Do not diverge from upstream pstack skill descriptions for cosmetic
  reasons; upstream sync cost outweighs local polish.
- Invocation-time correctness is not install-time correctness. Any name
  or path that resolves at the moment of use — profile names, cross-skill
  links, script paths — must be traced from the caller's context, not the
  repo's. Profile names resolve against what the session exposes: bare
  under the symlink install, `devin-pstack:`-namespaced under managed.
- Never attach release assets before their final quality bar is met.
  Media ship only after visual review passes the bar the release itself
  claims.
- Verify a constraint exists before mass-editing to satisfy it.
