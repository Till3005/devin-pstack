---- MODULE probe ----
EXTENDS QueueMachine
ProbeBlocker == verdict # "BLOCKER"
ProbeComplete == verdict # "COMPLETE"
ProbeTimeout == verdict # "TIMEOUT"
ProbeAdvance == advOld = 0
ProbeWaiting == frontier = 0
====
