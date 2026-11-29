# RI Phase 9 — Early multi-block cross-fit output refusal

The public cross-fit v2 reader now refuses an inevitably oversized
training ledger before it scores blocks or computes refit sensitivity.
Each eligible origin contributes a training status row when its fit
cutoff has passed. The reader counts those rows and multiplies by the
minimum canonical row size. It still checks the exact serialized byte
length for reports allowed past that lower bound. The existing
`ResourceLimit` applies at both checks.
[Unified plan](../../../upgrade/implement.md#ri-full-closure-p09) ·
[Machine receipt](ri-full-closure-p09-crossfit-budget-81.json)

The benchmark used one synthetic fixed bank with 512 origins, two
candidates, 64 outer blocks, 384 evaluation origins and eight market
blocks. All five cold processes used the same 193,071 input bytes.
The baseline reader source matches the qualified Q121 /81 direct wheel.
Time and Python allocation peak were measured with `tracemalloc` active.

| At the same 193,071-byte cap | Baseline | Candidate |
| --- | ---: | ---: |
| Score calls | 64 | 0 |
| Uncertainty passes | 2 | 0 |
| Route time | 3.349 s | 0.123 s |
| Peak traced Python bytes | 14,667,852 | 981,559 |
| Process peak RSS | 210,898,944 bytes | 190,337,024 bytes |

The accepted report is byte-identical at 1,363,108 bytes. It contains
all 20,288 training statuses, 384 matched evaluation origins and both
eight-row deletion reports. At 1,363,107 bytes the final serialized
guard still refuses the report. Regressions cover denial before scoring,
exact-cap acceptance, one-byte-short refusal and pending blocks with
no training rows. The 24 affected source tests passed.

Cleanup retired only the admitted synthetic input and pytest directories.
It verified 27 protected files, left zero scratch and observed 3,133,440
additional free bytes on the filesystem.

RI-06/07 and RI-12 own installed requalification on the next eligible
candidate. Wider parsed-memory limits, matched WFO/reactive/native
workloads and scientific qualification of refit sensitivity retain
their existing gates. The current test used synthetic input and zero
financial, optimizer or holdout executions.
