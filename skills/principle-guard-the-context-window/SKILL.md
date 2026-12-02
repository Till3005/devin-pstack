---
name: principle-guard-the-context-window
description: "Apply when context is filling up: large outputs, long files, repeated reads, fan-out planning. Route bulk to subagents; keep summaries in the main thread, not raw payloads."
---

# Guard the Context Window

**Why:** Context overflow degrades reasoning quality, creates compression artifacts, and halts progress.

**Pattern:**
- **Size phases and cap scope.** Limit files per phase, set turn budgets, account for mechanism costs.
- **Route bulk to subagents.** Fan out large reads, searches, and parallel units; keep only their summaries in the main thread. Raw payloads belong in files, not in context.
- **Write state before compressing.** Branch, HEAD, commands run, exit codes, evidence paths, next step — exact enough that a fresh agent resumes without re-deriving.
- **Never trade quality for space.** A context-limit warning is memory pressure, not a deadline. Finish or park the current verifiable unit; never skip gates, hide failures, or claim unrun verification because context is low.
