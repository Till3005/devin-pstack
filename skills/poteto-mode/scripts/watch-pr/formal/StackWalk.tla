---- MODULE StackWalk ----
(* Abstraction of orderStack's down-walk (github.ts): follow base->head
   parent links with a `seen` set; a repeated parent throws cyclic-stack,
   a missing parent (0) ends the walk. parent map fixed at Init so TLC
   enumerates every graph shape, cycles included. *)
EXTENDS Naturals

CONSTANT N
PRs == 1..N

VARIABLES parent, cur, seen, outcome
vars == <<parent, cur, seen, outcome>>

RECURSIVE Steps(_, _)
Steps(q, k) ==
  IF k = 0 THEN q
  ELSE LET prev == Steps(q, k - 1)
       IN IF prev = 0 THEN 0 ELSE parent[prev]
OnCycle(q) == \E k \in 1..N : Steps(q, k) = q

Init ==
  /\ parent \in [PRs -> PRs \cup {0}]
  /\ cur \in PRs
  /\ seen = {cur}
  /\ outcome = ""

WalkStep ==
  /\ outcome = "" /\ parent[cur] # 0
  /\ IF parent[cur] \in seen
       THEN /\ outcome' = "cyclic"
            /\ UNCHANGED <<parent, cur, seen>>
       ELSE /\ seen' = seen \cup {parent[cur]}
            /\ cur' = parent[cur]
            /\ UNCHANGED <<parent, outcome>>

WalkEnd ==
  /\ outcome = "" /\ parent[cur] = 0
  /\ outcome' = "done" /\ UNCHANGED <<parent, cur, seen>>

Halt == outcome # "" /\ UNCHANGED vars

Next == WalkStep \/ WalkEnd \/ Halt
Spec == Init /\ [][Next]_vars /\ WF_vars(WalkStep \/ WalkEnd)

CycleCorrect == outcome = "cyclic" => \E q \in seen : OnCycle(q)
DoneCorrect  == outcome = "done" => \A q \in seen : ~OnCycle(q)
Terminates   == <>(outcome # "")
====
