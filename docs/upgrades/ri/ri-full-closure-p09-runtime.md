# RI full closure Phase 9 — Bounded diagnostic runtime

The local runtime exit is qualified on RI `ffccb65` plus Q121 /72
`d0245b4` and the Phase 9 overlay. The synchronized source suite passed
156 cases. Steps 41–42 passed in the admitted diagnostic scope. Steps
43–45 retain local measurements and authenticated historical workloads.
Comparative qualification of the full live workloads on the current tuple
remains open. [Unified plan](../../../upgrade/implement.md#ri-full-closure-p09) ·
[Machine receipt](ri-full-closure-p09-runtime.json)

## Runtime evidence

The shared catalog authorizes every source before loading, applies
per-source and total byte limits before parsing, verifies each snapshot
through a bounded file descriptor and checks current hashes without
loading the full file. Supported source objects keep their canonical
key order and readers receive detached values. The default intake caps
are 64 MiB each. The response-v2 reducer budgets each retained neighbor
as it is generated and still enforces the exact final report cap.

| Workload | Registered roster | Observed result |
| --- | --- | --- |
| Dense response, 8 MiB cap | 512 origins, 65,536 neighbors, 176,626 input bytes | Both arms returned the same 3,973,425 bytes and SHA-256. Public call 0.506 s before and 0.546 s after. Peak RSS 223,092 and 222,600 KiB. |
| Same response, 512 KiB cap | Same origins, inputs and retention request | Baseline reached final serialization before its `ValueError`, 0.450 s and 224,268 KiB. Candidate gave the early typed `ResourceLimit`, 0.050 s and 181,604 KiB. |
| Sparse public Quick | 156 weekly intervals, one account, two requested outputs | Fresh service and warmed service produced the same 35,705 bytes. Five public-call observations per arm, medians 0.0348 s and 0.0171 s. Five warm hits and zero financial executions. |
| Public APF cohort | 100 periods, three accounts, cohort audit enabled | Same 56,576 bytes fresh and warm. Five observations per arm, medians 0.1808 s and 0.1198 s. Fifteen warm hits and zero financial executions. |
| Retained Mode 5 | Original four attempts, 3 accounts, 2,304 marks | Original selection, ask/tell digest, exact plan, partial and complete checkpoints and report. Single-worker and overlapping two-worker output identical. Cancellation preserved checkpoint and resume executed attempts 2–3. Complete checkpoint 4,579 bytes. Zero financial calls and optimizer asks. |

Fresh diagnostic measurements create a new service in the same process.
Construction time is recorded separately. Dense response has one
observation per arm and limit. Its successful run was slightly slower
after the change, and the refusal measurements apply to the declared
fixture. The historical Q121 performance readback authenticated 109
owner paths, including 17 public workloads, 1,428 successful public
calls and 34 comparisons. Its six PASS, 28 INCONCLUSIVE and one extra
unknown interrupted attempt keep their original dispositions. The
separate 84-call Mode 1 record preserves exact financial parity and
overall INCONCLUSIVE with incomplete work counters. Those measurements
remain bound to their original source and native tuples.

## Exit and owner gates

| Item | Disposition |
| --- | --- |
| Qualification | 156 synchronized source cases cover catalog limits and key order, cutoff and grants, provider/cache invalidation, response, forecast, cross-fit, APF and frozen checkpoints. Exact candidate pack and original readback remain in local custody. |
| Debt | Shared catalog limits bound input bytes, while parsed structures and detached large reads still require route-level budgets. WFO and Q121 own the missing callback, command and fill counters and current reactive parity. |
| Evidence gap | RI-12, WFO and Q121 still need a current matched retained-output public Mode 1/4/5 and reactive/native roster, including RI disabled, complete account and late/failed-origin support, and matched process, thread and cache conditions. Phase 8 awaits exact producer bindings and per-run approval. |
| Shared baseline | Q121 /72 remained terminal at local exit. The pending /73 work changes recorded reduce-only replay and native restore contracts. Q121 owns those symbols. RI will requalify applicable native, dossier and reporting paths after the next terminal tuple. |
| Custody | Reserved 5 GiB with a 48 MiB incremental envelope. Verified 196 protected paths after removing 22,302,720 allocated scratch bytes. Observed free space increased 22,306,816 bytes, with zero lane scratch. The reserve refusal and three stopped owner-readback probes preserve their original outcomes. |
| Approval | Phase 10 local dossiers, examples and pilot evidence reconciliation have advance approval. Independent pilot review needs an authenticated reviewer. Fresh execution, optimizer, RI-F, CI, merge and release keep their own gates. |
