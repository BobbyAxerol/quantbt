# RI Phase 3 — Bounded confirmation checkpoint serialization on /127

Steps 12 and 15, with Phase 9 steps 41 and 45, verify the existing
`RegimeConfirmationSession` checkpoint under V12-27 and V12-59.
The previous checkpoint copied every output row and validated a
complete immutable record before enforcing its byte cap. The new
checkpoint emits canonical fields and rows into a capped buffer.
Exact-size output is accepted and one byte below is refused with
the existing `ResourceLimit`. The session's tape and idempotent
replay frontier are preserved after refusal.

The empty and 2,048-observation checkpoints match their original
payloads byte for byte, including Unicode lineage, sorted seen
rows and the original schema version. The full checkpoint is
1,698,003 bytes. Its exact digest is accepted by cold resume,
which reconstructs the same tape. The source suite passes all
60 selected provider, forecast, Quick and context cases.

| Matched checkpoint | Baseline traced peak | Candidate traced peak |
| --- | ---: | ---: |
| Accepted 2,048-observation checkpoint | 10,832,061 B | 8,746,161 B |
| Refused 64 KiB checkpoint | 10,829,562 B | 291,666 B |

At 64 KiB the candidate converts 89 emissions before refusal,
down from 2,048. The accepted large trace takes about 1.23 s,
up from 1.09 s. The buffer bounds serialization of the scoped
checkpoint. It retains the per-row conversion and final
immutable-record verification costs. Broader live-provider
continuation and workload acceptance stay open.

Cleanup reverified 32 protected hashes, observed 876,544 bytes
freed and left zero scratch. RI owns this provider and exact
installed recheck. Q121 retains the separate position and direct
correction handoff work.
[Machine receipt](ri-full-closure-p03-confirmation-checkpoint-bound-127.json) ·
[Provider lifecycle guide](../../../upgrade/QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s03)
