### Dogfooding a skill

**You own two outputs: the task result and the contract feedback.**

A skill that reads executable can still fail at invocation. Static audit finds dead links; only a literal run finds contract defects — steps that name tools the session lacks, assume a surface the runner doesn't have, or give commands that don't paste. Invocation-time correctness is proven by execution, never by reading.

1. **Read the skill literally.** Then execute it exactly as written, step for step, against a real target. The moment you adapt a step to make it work, the adaptation is the defect — log it, don't absorb it.
2. **Check which session the contract assumes before judging a step.** Delegates and child sessions lack `run_subagent` and the Desktop browser surfaces, so a skill prescribing them executes verbatim only in a parent session. Tool presence in the manifest is not capability — probe the tool before a step depends on it.
3. **Log every friction point as skill feedback**, kept separate from the task's own notes: invented tool names, unprobed capabilities, copy-paste commands that fail, assumptions the run disproved.
4. **Fix found defects test-first** where a check exists — reproduce the contract defect before the fix lands, then re-run the failing step verbatim.
5. **Report the executability verdict apart from the task outcome.** A run can fail the task while proving the skill sound, or ship the task while proving the contract wrong.

**Reply:** the task outcome, then the executability verdict — verbatim-clean, or each contract defect with the friction observed and the fix applied or proposed.
