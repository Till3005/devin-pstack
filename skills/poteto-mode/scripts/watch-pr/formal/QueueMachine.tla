---- MODULE QueueMachine ----
(* Abstraction of watch-pr runQueued (policy.ts): QueueState.work in
   {whole-stack-sweep(remaining), frontier-poll, none} plus evaluateQueue
   verdicts COMPLETE/BLOCKER/ADVANCE/TIMEOUT/WAITING.
   Env abstracted: each PR has a fixed true class read deterministically;
   deadline fires nondeterministically (monotone). *)
EXTENDS Naturals, FiniteSets

CONSTANT N
PRs == 1..N

Classes == {"merged", "ready", "pending", "blocked"}

VARIABLES cls, snap, phase, work, sweepSet, fPoll,
          frontier, deadline, verdict, advOld

vars == <<cls, snap, phase, work, sweepSet, fPoll,
          frontier, deadline, verdict, advOld>>

Active == {p \in PRs : snap[p] \in {"ready", "pending", "blocked"}}
Remaining == {p \in PRs : snap[p] # "merged"}   \* includes never-polled
MinS(S) == CHOOSE x \in S : \A y \in S : x <= y

Init ==
  /\ cls \in [PRs -> Classes]
  /\ snap = [p \in PRs |-> "unknown"]
  /\ phase = "poll"          \* createQueueState: first work is the full sweep
  /\ work = "sweep"
  /\ sweepSet = PRs
  /\ fPoll = 0
  /\ frontier = 0
  /\ deadline = FALSE
  /\ verdict = ""
  /\ advOld = 0

PlanSweep ==                       \* planQueue picks whole-stack-sweep
  /\ phase = "plan" /\ work = "none"
  /\ Remaining # {}
  /\ work' = "sweep" /\ sweepSet' = Remaining
  /\ phase' = "poll"
  /\ UNCHANGED <<cls, snap, fPoll, frontier, deadline, verdict, advOld>>

PlanFrontier ==                    \* planQueue picks frontier-poll
  /\ phase = "plan" /\ work = "none"
  /\ Active # {}
  /\ work' = "frontier" /\ fPoll' = MinS(Active)
  /\ phase' = "poll"
  /\ UNCHANGED <<cls, snap, sweepSet, frontier, deadline, verdict, advOld>>

PlanEval ==                        \* work stays null: straight to evaluate
  /\ phase = "plan" /\ work = "none"
  /\ Remaining = {}                \* all snapshotted PRs are merged
  /\ phase' = "eval"
  /\ UNCHANGED <<cls, snap, work, sweepSet, fPoll, frontier, deadline,
                verdict, advOld>>

PollSweepHead ==                   \* applyQueueSnapshot on sweep head
  /\ phase = "poll" /\ work = "sweep" /\ sweepSet # {}
  /\ LET h == MinS(sweepSet) IN
       /\ snap' = [snap EXCEPT ![h] = cls[h]]
       /\ sweepSet' = sweepSet \ {h}
       /\ IF sweepSet' = {}
            THEN /\ work' = "none" /\ phase' = "eval"
            ELSE /\ UNCHANGED <<work, phase>>
  /\ UNCHANGED <<cls, fPoll, frontier, deadline, verdict, advOld>>

PollFrontier ==                    \* applyQueueSnapshot on frontier-poll
  /\ phase = "poll" /\ work = "frontier"
  /\ snap' = [snap EXCEPT ![fPoll] = cls[fPoll]]
  /\ work' = "none" /\ phase' = "eval"
  /\ UNCHANGED <<cls, sweepSet, fPoll, frontier, deadline, verdict, advOld>>

Eval ==                            \* evaluateQueue, code order preserved
  /\ phase = "eval" /\ work = "none"
  /\ IF Active = {}
       THEN /\ verdict' = "COMPLETE" /\ phase' = "done"
            /\ UNCHANGED <<frontier, advOld>>
       ELSE IF \E p \in Active : snap[p] = "blocked"
       THEN /\ verdict' = "BLOCKER" /\ phase' = "done"
            /\ UNCHANGED <<frontier, advOld>>
       ELSE IF frontier # 0 /\ frontier # MinS(Active)
       THEN /\ advOld' = frontier /\ frontier' = MinS(Active)
            /\ phase' = "plan" /\ verdict' = verdict
       ELSE IF deadline
       THEN /\ verdict' = "TIMEOUT" /\ phase' = "done"
            /\ frontier' = MinS(Active) /\ advOld' = advOld
       ELSE /\ frontier' = MinS(Active) /\ phase' = "sleep"
            /\ UNCHANGED <<verdict, advOld>>
  /\ UNCHANGED <<cls, snap, work, sweepSet, fPoll, deadline>>

DeadlineFire ==
  /\ phase # "done" /\ deadline = FALSE /\ deadline' = TRUE
  /\ UNCHANGED <<cls, snap, phase, work, sweepSet, fPoll, frontier,
                verdict, advOld>>

\* GitHub evolves between polls. A merged PR never un-merges; every other
\* class can change. Frozen once all observations are terminal so the
\* liveness property assumes a settling environment, not a frozen one.
EnvShift ==
  /\ phase # "done"
  /\ \E p \in PRs : snap[p] \notin {"merged", "blocked"}
  /\ \E p \in PRs :
       /\ cls[p] # "merged"
       /\ \E c \in Classes \ {cls[p]} :
            cls' = [cls EXCEPT ![p] = c]
  /\ UNCHANGED <<snap, phase, work, sweepSet, fPoll, frontier, deadline,
                verdict, advOld>>

Sleep == phase = "sleep" /\ phase' = "plan"
       /\ UNCHANGED <<cls, snap, work, sweepSet, fPoll, frontier,
                     deadline, verdict, advOld>>

Done == phase = "done" /\ UNCHANGED vars

Next == PlanSweep \/ PlanFrontier \/ PlanEval \/ PollSweepHead
        \/ PollFrontier \/ Eval \/ DeadlineFire \/ EnvShift \/ Sleep \/ Done

Spec == Init /\ [][Next]_vars /\ WF_vars(Next)

\* --- invariants ---
InvVerdicts ==
  /\ verdict \in {"", "COMPLETE", "BLOCKER", "TIMEOUT"}
  /\ (phase = "done") <=> (verdict # "")
InvComplete ==
  verdict = "COMPLETE" => \A p \in PRs : snap[p] = "merged"
InvBlocker ==
  verdict = "BLOCKER" => \E p \in PRs : snap[p] = "blocked"
InvTimeout ==
  verdict = "TIMEOUT" => deadline = TRUE
InvAdvance ==                       \* ADVANCE only after old frontier merged
  advOld # 0 => snap[advOld] = "merged"
InvFrontier ==                      \* frontier is always the lowest unmerged PR
  frontier # 0 => \A p \in PRs : p < frontier => snap[p] = "merged"

\* --- liveness ---
SettleTerminates ==
  (\A p \in PRs : snap[p] \in {"merged", "blocked"}) ~> (phase = "done")
====
