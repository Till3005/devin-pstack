# Devin ports of pstack — a comparison

**Written 2026-12-10 by the maintainer of Till3005/devin-pstack — a
competitor in this field.** Every claim cites evidence gathered by
independent audit agents against public clones at that date; the audit
method was four parallel read-only examiners with a shared rubric, and
this repo was audited twice under the same rubric by agents told not to
grade on a curve. Ports drift; verify before trusting any row today.

## The field

Nine public Devin ports existed at audit time. Four are serious
sustained engineering efforts; the rest are single-burst or thin
wrappers.

| Port | Architecture | Skills | Upstream currency | Adaptation | Verification | Maintenance machine |
|---|---|---|---|---|---|---|
| **Till3005/devin-pstack** | semantic re-derivation | 63+3 benny | pin file + weekly auto drift check (since this audit) | lane model enforced by validator | 174 tests, 13+ validators incl. vocabulary scanner, probe-cited matrix | automated as of 2026-12-10 |
| **Hafointosher/pstack-devin** | transform + per-file ledger | 59 | 0.15.50 | deep, 8 model profiles | measured VALIDATION.md, 3-OS CI | manual drift classifier |
| **raffr85/pstack-devin** | rewrite + substitution ledger | 44 | 0.14.3 (stale) | deepest + hooks + scanner | strongest in field: 317 tests, hashed evidence | machinery present, unexercised |
| **ktctakigawa/pstack-devin** | generator + mirror branch | 61 | 0.15.51, hourly | adapter indirection, skills still speak Cursor, Local-only | structural CI, no runtime tests | best in field: hourly mirror + drift CI |
| **YunosukeYoshino/pstack-devin** | verbatim + single adapter | ~62 | 0.15.51, weekly auto | one adapter file, leaves speak Cursor, Cloud-only | none port-level | automated issue→automation→PR loop |
| **pstack-ports/devin-pstack** (Kaitian Xie) | full rewrite | 61 | 0.15.36, frozen | most Devin-native text | index-consistency CI | none — snapshot decaying |
| kingdomseed | conversion monorepo | 48 | 0.15.1 | full conversion + debt markers | none executable | manual |
| Haaris-7 | dual-plugin adaptation | 24+refs | 0.15.2 | clean, zero directive leftovers | the only competitor validator | manual |
| jaclyn / dabarcenas | hand port / verbatim vendor | 37 / 34 | 0.15.5 / 0.14.5 | moderate / shallow | none | manual / weekly vendor |

## What the audit actually measured

Three architectural philosophies exist, and they are the real choice:

**Verbatim + adapter** (ktctakigawa, Yunosuke, dabarcenas): upstream
text ships unmodified; a mapping layer translates at runtime. Wins:
byte-provable fidelity, cheap upstream tracking. Cost: every leaf
still says `subagent_type: generalPurpose` and `~/.cursor/rules/…` —
correctness depends on the agent applying the adapter faithfully on
every invocation, and one verified Devin fact cuts deep here:
`disable-model-invocation` in frontmatter makes skills unreachable on
Devin (measured: 4/61 callable in a live probe), so byte-faithful
ports carry a verified hazard unless the generator strips it.

**Full rewrite** (pstack-ports, raffr85, jaclyn, kingdomseed):
skills speak Devin natively, zero indirection tax. Cost: every
upstream release requires manual semantic re-porting, and fidelity
becomes unverifiable assertion — pstack-ports, the deepest of them,
froze at 0.15.36 with no update path.

**Re-derivation with enforced structure** (Till3005): rewrite, but
with the porting rules themselves enforced by a validator (lane
names, cross-skill links, vocabulary scanning) and behavioral claims
measured against live sessions. Cost: same manual re-porting burden,
which is why this audit's first consequence was building the drift
machine below.

## What we stole (the audit's real output)

Each of these existed first in a competitor's repo:

| Theft | Source | Shipped in |
|---|---|---|
| Automated upstream drift detection | YunosukeYoshino (weekly pipeline) | `scripts/check_upstream.py` + weekly workflow, PR #17 |
| Cursor-vocabulary scanner with fail-closed allowances | raffr85 | `validate_cursor_vocabulary`, PR #16 |
| Sticky-mode lifecycle hooks (poteto-mode survives compaction) | raffr85 | `hooks.json` + `scripts/hooks/pstack-routing.mjs`, PR #18 |
| Zero-dependency TS test gating discipline | Hafointosher (validation rigor) | CI watch-pr + statechart jobs, PR #14 |

## Honest weaknesses remaining here

The double self-audit found and we fixed: Devin Review triage
blindness, a wrong plugin settings key, stale counts, dead allowlists,
an overstated README row. Still open at writing time: the watch-pr
`bugbotReviewPasses` display drift, CI not covering the TLA+/Lean
toolchain-gated tests (they self-skip), and upstream's statechart Lean
corpus growth (~90 files) not yet synced.

## Bottom line

No port is the finished synthesis. The honest verdict at audit time:
the most production-evidenced runtime behavior lived here; the best
maintenance machinery at ktctakigawa/Yunosuke; the strongest
verification rigor at raffr85; the most native text at pstack-ports.
This document will age — check commit dates before believing it.
