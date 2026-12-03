# watch-pr formal models

TLA+ regression specs for the watch-pr state machine. Each spec models one
function and was checked with the `statechart` skill's TLC pipeline. The
last run explored 49,408 distinct states at `N = 3` with zero errors, every
invariant held, and every verdict proved reachable. `StackWalk` ran at
`N = 4`, which enumerates all 1,024 parent maps and proves the walk
terminates on each one.

## What each spec covers

- `QueueMachine.tla` models `runQueued`, `planQueue`, and `evaluateQueue`
  in `../policy.ts`. It abstracts the queue work loop (whole-stack sweep,
  frontier poll, evaluate) and checks the verdict invariants: COMPLETE only
  when every snapshot is merged, BLOCKER only when a blocked snapshot
  exists, TIMEOUT only after the deadline fires, and ADVANCE only after the
  old frontier merged. `SettleTerminates` is a liveness property: once the
  environment settles to terminal classes, the machine reaches `done`.
- `StackWalk.tla` models the `orderStack` down-walk in `../github.ts`. The
  parent map is chosen at `Init`, so TLC explores every graph shape
  including cycles. Invariants: a `cyclic` outcome only on a real cycle, a
  `done` outcome only on an acyclic chain. `Terminates` proves the walk
  always ends.
- `Classify.tla` models `classifyPr` in `../policy.ts`. `Init` ranges over
  the full abstract snapshot space and checks that every row classifies to
  a real verdict and never falls through to the defensive
  `UNCLASSIFIED` throw.
- `probe.tla` extends `QueueMachine` with reachability probes. Each probe
  asserts the negation of an outcome, so a counterexample path from TLC
  proves that outcome is reachable. `probe.cfg` lists all five; every one
  is expected to break. A probe that holds means the outcome is
  unreachable, which would make a clean invariant run vacuous.

## Re-run

Work in a scratch folder outside the repo and call the statechart skill's
runner per spec:

```sh
<repo>/skills/statechart/scripts/statechart QueueMachine.tla --config QueueMachine.cfg --out <scratch>/queue
<repo>/skills/statechart/scripts/statechart StackWalk.tla --config StackWalk.cfg --out <scratch>/stack
<repo>/skills/statechart/scripts/statechart Classify.tla --config Classify.cfg --out <scratch>/classify
<repo>/skills/statechart/scripts/statechart probe.tla --config probe.cfg --out <scratch>/probe
```

The first run installs TLC and Java with mise and needs network access.

## Scope limits

- All blocker subclasses collapse into one `blocked` class. The specs do
  not distinguish which blocker fires or its exit code.
- Retry and backoff behavior is unmodeled. The deadline is a single
  nondeterministic flag.
- GitHub I/O is abstracted to class reads. `EnvShift` mutates the true
  class between polls but cannot un-merge a PR, and `SettleTerminates`
  assumes the environment eventually settles.
- The exit-code-per-blocker mapping in `cli.ts` is unchecked.
