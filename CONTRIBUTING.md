# Contributing

Issues and PRs are welcome, especially upstream drift ports, Devin-native playbooks, and verification reports on platforms you use.

## Run the gates before you push

CI (`.github/workflows/validate.yml`) runs these on every push and pull request. Run them locally first:

```bash
python3 scripts/validate_plugin.py
python3 -m unittest discover -s tests
git diff --check
```

Do not commit when any fail.

## Rules are enforced, not wished for

`.devin/rules/development.md` pairs each repo rule with the validator function or mechanism that enforces it. It is a `.devin/` project rule — auto-loaded in sessions working in this repo, but not part of the plugin contract, so it never ships into plugin users' sessions (a root `AGENTS.md` would). When you change something a rule covers, extend the enforcement, not just the prose. The judgment-call rules in the same file have no enforcer by design; read them before mass-editing anything.

## Commit style

Conventional commits: `type(scope): subject`, imperative, no trailing period. Scopes in use include `statechart`, `media`, `agents`, `devlog`; types in use include `feat`, `fix`, `docs`, `test`, `chore`.

## Where things live

| Path | Contents |
|---|---|
| `skills/` | The 62 skills; shared scripts are reached through committed intra-repo symlinks |
| `agents/` | Subagent profiles (`poteto-agent`, `comment-sicko`) |
| `scripts/` | Validator, execution router, probes, launchd layer. Single source at repo root |
| `tests/` | stdlib `unittest` suite |
| `.devin/rules/` | Always-on contributor rules injected into repo sessions (not shipped by the plugin) |
| `docs/guide/` | Ten-part walkthrough |
| `docs/harness/` | Lane model, adaptation tables, verification matrix |

Cross-skill references use sibling-relative form (`../<skill>/`). The validator fails on repo-root-relative links.
