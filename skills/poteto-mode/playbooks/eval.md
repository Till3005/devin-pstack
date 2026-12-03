### Eval

**You own the experiment design. Plan, blind, run, synthesize.**

**Non-negotiables for blinding:**

- No `eval`, `test`, `judge`, `experiment`, `rubric`, `score`, `compare`, `benchmark`, `candidate`, or `arena` in any directory, file, or prompt the candidate sees.
- The candidate prompt looks like an organic user request. State the goal, not the meta.
- No chain-eliciting cues. Don't ask the candidate to list which skills, principles, or files they applied. Ask for design notes generally and grade chain-following from code shape, not self-report.
- Sanitize directory and slug names. Use project-shaped names a user might pick.
- Don't tell the candidate other candidates exist.
- The judge can know it's judging but sees outputs by sanitized label only, never by model name.
- Comparing two variants: one judge scores both sets in a single pass on one scale, blind to which set each came from.

**Steps:**

1. **Frame.** State what variant is under test and what behavior counts as success. Write the rubric (3-6 concrete criteria) for the judge only. Hold it back from candidates.
2. **Set up sanitized environments.** Per-candidate working dir with the variant in place. Plant any context an organic task would have: a project skeleton, the skills the candidate would naturally read.
3. **Author one organic prompt.** What a user would type. No leakage of what's being measured.
4. **Choose the lane, then spawn N parallel candidates** per the **arena** skill's lane rules. Prefer `cloud-native` when the eval needs cloud-mode diversity. `local-full` covers everything else, including strong isolation via worktrees, sandbox, or Docker; give each candidate its own sanitized worktree or directory and name the reduced diversity. Same prompt to each. Pick each worker's reasoning level for the job, per the Subagents section. In cloud lanes an agent that only dispatches, polls, or packs results runs on `fast`. Cloud candidates spend real quota — get explicit user approval of the modes first (or stay inside the pre-approved `pstack-models.md` envelope), per the cost-approval rule. Do not invent local model diversity that configuration does not provide.
5. **Spawn one blinded judge** through the same lane rules per the **arena** skill's cross-judge phase. Judge sees outputs by sanitized label and the rubric, never a model name. If the local lane cannot provide a different model or profile, say the diversity check did not run.
6. **Verify the chain from event evidence, not self-report.** In cloud lanes each candidate is a cloud child session: read its real trail through the owning lane, using `devin_session_events` `action="details"` and messages. In the `local-full` lane, use `read_subagent` results plus the schema-probed local session database when tool evidence is available. If local event-level evidence is unavailable, mark the chain-following grade as incomplete rather than treating self-report as proof. Look at which files each candidate actually opened. Grade chain-following from real evidence plus code shape, never from the candidate's own claims.
7. **Read every candidate output yourself** end to end. Compare to the judge's verdict. Disagreement means a model is biased or the rubric is ambiguous. Synthesize.

**Reply:** variant under test, rubric, per-candidate notes, judge's verdict, your synthesis, and a recommendation for whether to promote the variant.
