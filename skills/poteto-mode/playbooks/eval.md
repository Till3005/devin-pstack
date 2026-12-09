### Eval

**You own the experiment design. Plan, blind, run, synthesize.** Scale the design to the change: skip full evals for mechanical fixes, and use only the controls that can change the merge decision.

**Non-negotiables for blinding:**

- No `eval`, `test`, `judge`, `experiment`, `rubric`, `score`, `compare`, `benchmark`, `candidate`, or `arena` in any directory, file, or prompt the candidate sees.
- The candidate prompt looks like an organic user request. State the goal, not the meta.
- No chain-eliciting cues. Don't ask the candidate to list which skills, principles, or files they applied. Ask for design notes generally and grade chain-following from code shape, not self-report.
- Sanitize directory and slug names. Use project-shaped names a user might pick.
- Don't tell the candidate other candidates exist.
- The judge can know it's judging but sees outputs by sanitized label only, never by model name.
- Comparing two variants: one judge scores both sets in a single pass on one scale, blind to which set each output came from. For pairwise judging, swap A/B order across two passes (count order flips as ties) to cancel position bias, and check whether winners are simply longer (verbosity bias).

**Steps:**

1. **Frame and preregister.** Freeze the variants, tasks, grading checks, exclusion rule, and promote threshold before running. Pair the variant against an unmodified control arm on identical `(task, model)` cells. Add a negative-control task when the edit could over-trigger or bloat unrelated work. For multi-part edits, run an ablation (minimal subset or leave-one-out) so dead clauses do not ride along. Define deterministic behavioral checks first; write a 3-6 criterion rubric only for subjective dimensions a judge must score, and hold both back from candidates.
2. **Set up sanitized environments.** Per-candidate working dir with the variant in place. Plant any context an organic task would have: a project skeleton, the skills the candidate would naturally read.
3. **Author organic prompts.** Use what a user would type. No leakage of what's being measured. Pilot baseline once to rule out ceiling or floor effects before scaling up.
4. **Choose the lane, then spawn N parallel candidates** per the **arena** skill's lane rules. Prefer `cloud-native` when the eval needs cloud-mode diversity. `local-full` covers everything else, including strong isolation via worktrees, sandbox, or Docker; give each candidate its own sanitized worktree or directory and name the reduced diversity. Same prompt per `(task, model)` cell to each. Run `k >= 2` independent trials per cell when stochastic variance could flip the verdict (report spread or `pass^k`, and call gaps inside noise inconclusive). Pick each worker's reasoning level for the job, per the Subagents section. In cloud lanes an agent that only dispatches, polls, or packs results runs on `fast`. Cloud candidates spend real quota — get explicit user approval of the modes first (or stay inside the pre-approved `pstack-models.md` envelope), per the cost-approval rule. Do not invent local model diversity that configuration does not provide.
5. **Grade deterministically first, then spawn one blinded judge** through the same lane rules per the **arena** skill's cross-judge phase (skip the judge when deterministic checks decide the outcome). Judge sees outputs by sanitized label and the subjective rubric only, never a model name. If the local lane cannot provide a different model or profile, say the diversity check did not run.
6. **Verify manipulation adherence and zero contamination from event evidence, not self-report.** In cloud lanes each candidate is a cloud child session: read its real trail through the owning lane, using `devin_session_events` `action="details"` (action enum UNPROVEN — captured, never invoked) and messages. In the `local-full` lane, use `read_subagent` results plus the schema-probed local session database when tool evidence is available. If local event-level evidence is unavailable, mark the chain-following grade as incomplete rather than treating self-report as proof. Confirm treatment opened the variant and control never read sibling variants, git history, or other runs. Grade chain-following from the files really read plus output shape, never from the candidate's own claims. When dropouts or non-adherence occur, report intention-to-treat totals over all assigned runs before any per-protocol slice.
7. **Read every candidate output yourself** end to end. Compare to the judge's verdict. Disagreement means a model is biased or the rubric is ambiguous. When output quality is human-read prose or judgment, include blinded baseline-vs-variant pairs so the operator can judge quality directly. Synthesize.

**Reply:** variant under test, checks and rubric, per-candidate notes, judge's verdict (if run), blinded pairs (when prose or judgment matters), your synthesis, and a recommendation for whether to promote, trim, or reject the variant.
