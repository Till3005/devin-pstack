### Session pickup

**You own the resume point. Read the prior trail, do not redo it.**

1. **Locate the prior trail.** Take the session id or URL the user hands you first. Otherwise search the correct history lane:
   - In Devin Desktop, search local history with `../scripts/local_sessions.py search`, scoped to the current workspace and the user's time window.
   - In a `cloud-native` session, use direct `devin_session_search` with title keywords, `created_after`, and user filters.
   Only read sessions for the same project. Do not mine other users' or unrelated sessions. A pushed branch or session URL also counts as the trail.
2. **Read the trail through its owning lane.** For local sessions, use `../scripts/local_sessions.py get --session-id <id>` after schema probing; `events`, `files`, and `commands` on the same id reconstruct exactly what the prior agent ran and touched. For cloud sessions, read session details, structured output, summary, recent messages, then detailed events through direct cloud tools. A local session handed a cloud session id does not dead-end: `../scripts/cloud_session.py` `status`, `messages`, and `drain` read cloud sessions of any origin over the v3 API, the ad-hoc read path the execution router sanctions. Parse a long event stream in a worker and keep the reduced timeline in the main thread, per the **principle-guard-the-context-window** skill. Only when neither lane can read the session do you use the execution router's blocked contract rather than guessing.
3. **Reconstruct operational state.** Identify the branch and worktree, what already landed (`git log`, `git diff` against the base), open todos, decisions made, and artifacts produced. The prior trail is authoritative input. Resist the bias to re-derive it.
4. **Diff done versus pending.** Compare what shipped against what was planned, name the resume point, and do not rerun the prior repro or redo completed work. A "verify from scratch" pass treats the trail as untrustworthy when it is authoritative.
5. **Route the remaining work.** Pick the verdict: continue execution, ship a finished recommendation, ratify or override a prior conclusion, or postmortem a failed run. The pickup playbook ends here. The routed playbook owns the rest.
6. **Verify inherited claims.** Check the original goal against the real artifact per the **principle-prove-it-works** skill. A passing prior self-report is not proof.

**Reply:** where the prior agent stopped, what you inherited versus redid, ideally nothing redone, the resume point, and the outcome.
