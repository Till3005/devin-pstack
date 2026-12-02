---
name: principle-laziness-protocol
description: "Apply when refactoring, evaluating diff size, or tempted to add abstractions, layers, or signal threading. Bias toward deletion and the smallest change that solves the problem."
---

# Laziness Protocol

Bias toward deletion and the smallest change that solves the problem. The best code is no code; the second best is less of what is already there.

- **Delete before you add.** Dead code, redundant validators, speculative abstractions — removing them is progress even when it is the whole diff.
- **Question every layer.** Each abstraction, wrapper, and signal thread must earn its place against the inline alternative. If two things vary together, they are one thing.
- **Consolidate decisions.** Do not repeat the same choice in several places. Put it behind one source of truth and pass the result as a simple flag.
- **Minimize the diff.** Make the smallest change that solves the problem. Fewer lines beat "elegant" boilerplate.
