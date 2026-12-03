---- MODULE Classify ----
(* Exhaustiveness of classifyPr (policy.ts): every abstract PR snapshot
   must reach blocker | waiting | ready | merged, never the defensive
   throw "snapshot has no classified decision". One-shot check: Init
   picks a row, Check computes the decision, TLC explores all rows. *)
EXTENDS Naturals

VARIABLES row, verdict, done
vars == <<row, verdict, done>>

NULL == "null"
CiKinds == {"failing", "rejected", "pending", "clean"}
GateReason(r) ==
  CASE r.kind = "merged" -> NULL
    [] r.kind = "closed" -> "closed"
    [] r.draft -> "draft"
    [] r.changes -> "changes"
    [] OTHER -> NULL
ReadyOk(r) ==
  /\ r.kind = "open" /\ r.ci = "clean" /\ ~r.threads /\ ~r.conflict
  /\ GateReason(r) = NULL
Decide(r) ==
  IF r.kind = "merged" THEN "merged"
  ELSE IF r.conflict THEN "blocker-conflict"
  ELSE IF r.threads THEN "blocker-threads"
  ELSE IF r.ci \in {"failing", "rejected"} THEN "blocker-ci"
  ELSE IF GateReason(r) # NULL
          /\ ~(GateReason(r) = "draft" /\ r.ci = "pending")
       THEN "blocker-gate"
  ELSE IF r.ci = "pending" THEN "waiting"
  ELSE IF ReadyOk(r) THEN "ready"
  ELSE "UNCLASSIFIED"

ClosedRow == [kind |-> "closed", conflict |-> FALSE, threads |-> FALSE,
              ci |-> "clean", draft |-> FALSE, changes |-> FALSE]
MergedRow == [kind |-> "merged", conflict |-> FALSE, threads |-> FALSE,
              ci |-> "clean", draft |-> FALSE, changes |-> FALSE]
OpenRows ==
  [kind : {"open"}, conflict : BOOLEAN, threads : BOOLEAN,
   ci : CiKinds, draft : BOOLEAN, changes : BOOLEAN]

Init ==
  /\ row \in {ClosedRow, MergedRow} \cup OpenRows
  /\ verdict = "" /\ done = FALSE

Check == ~done /\ verdict' = Decide(row) /\ done' = TRUE /\ row' = row
Halt == done /\ UNCHANGED vars
Next == Check \/ Halt
Spec == Init /\ [][Next]_vars

NeverUnclassified == done => verdict # "UNCLASSIFIED"
VerdictDomain == done => verdict \in
  {"merged", "blocker-conflict", "blocker-threads", "blocker-ci",
   "blocker-gate", "waiting", "ready"}
====
