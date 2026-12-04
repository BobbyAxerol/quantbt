# Mode1 Cold Pandas Projection Successor

17 November 2026 UTC. All84 original scheduled calls and nine explicit
restart-conditioning calls completed with input/prefix readback; financial
field and canonical lineage hashes match. The first independent cold checker
then failed at B0 `closes`: the retained value is a typed pandas frame, not a
plain ndarray. Its checker returned the cold pandas record unchanged before
hashing, so it compared different representations. OriginalFAIL/source/log and
11.125492277s remain retained; no account was executed by this check.

Implement a narrowly typed pandas restorer for cold financial values only:
DataFrame/numeric Series and exact Index/RangeIndex/DatetimeIndex, retaining
dtype/unit/timezone/frequency/names/attrs/duplicate-label flag. Unknown kinds
fail closed. This creates pandas analysis values, never SDK results, native
owners, accounts or checkpoints. Add tiny round-trip/unknown-kind tests against
the existing graph projector. Inspect metadata keys without recursively
materializing arbitrary research tables/classes. Recheck three stored prefixes
and all93 existing qualified-call bindings; do not rerun finance or timing.

Reuse all actual runtime, raw source/class bindings, artifacts and output
caps. Complete cold plus architecture within the final300commandseconds and
all-lane3,000seconds, same12:49:09UTC hard stop, sourceRSS<=512MiB, retained384MiB
and scratch256MiB. Cleanup follows host custody. No production/default/build/
network/CI/release or benchmark sample replacement.
