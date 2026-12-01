# Mode1 Helper Diagnostic - Cause Not Established

15 November 2026, UTC. **NUMERIC_DIAGNOSTIC_PASS / MODE1_REGRESSION_OPEN**.
Authority: [admission](MODE1_HELPER_DIAGNOSTIC_ADMISSION.md),
[writer/source correction](MODE1_HELPER_WRITER_SUCCESSOR.md),
[evidence index](mode1_helper_diagnostic_result.json).

## What Was Actually Measured

Eight old/current helper controls, each with three warmups/arm and20alternating
pairs, plus one separate current profile. Exact B0 preprocessor/calendar Git
blobs match the retained baseline SHA256s. Current files match retained B2;
the4096daily-bar market/rate factory is the original hash-authenticated source.
Materialized inputs are hashed before timing and unchanged afterwards. Full
outputs/raw samples/profiles and numeric parity are independently reconciled.
The first365rows are representative short controls, not actual scorer windows.

| Helper / rows | B0 median, microseconds | Current median, microseconds | Difference, microseconds |
|---|---:|---:|---:|
| prepare_funding /4096 |11088.472 |10877.700 |-210.772 |
| funding mask /4096 |75.147 |103.171 |+28.025 |
| int64 sealing /4096 |1.348 |4.010 |+2.662 |
| Boolean sealing /4096 |1.310 |2.955 |+1.645 |
| prepare_funding /365 |1935.216 |1990.674 |+55.459 |
| funding mask /365 |68.075 |86.656 |+18.581 |
| int64 sealing /365 |1.296 |2.988 |+1.692 |
| Boolean sealing /365 |1.273 |2.679 |+1.407 |

These are exploratory helper timings, not public-WFO latency, CI-qualified
performance verdicts or a speedup claim. Strong current bytes-backed sealing
is not equivalent to B0's reversible setflags-only ownership guarantee; do not
restore the unsafe old behavior to reduce these few microseconds.

## Reachability And Interpretation

Read-only caller review, checked against the retained recipe, finds:

- The retained16proposal study has7unique IS candidates and4selection
  candidates, giving60scalar score rows over11batches/four folds. These counts
  are retained/source-derived, **not fresh runtime telemetry**.
- Parent market preparation is cached across scoring views; stitched final
  execution prepares its own market. This path calls full4096funding preparation
  twice, not once for every score row. See [parent preparation](../../../src/quantbt/endpoint.py#L5637)
  and [independent final execution](../../../src/quantbt/endpoint.py#L4129).
- Calendar selection keeps `exact_v2`; its plan seals three int64 and three
  Boolean vectors,110592payload bytes total. Full prepared-market float64
  materialization is not this call path. The unopened float64 helper controls
  were replaced prospectively with the relevant integer/Boolean controls,
  based on source, not observed sealing outcomes.

Using those source-derived call weights, without counting nested funding
helpers twice:

`2*delta(funding) + 2*delta(mask) + 3*delta(int64 seal) + 3*delta(bool seal)`

gives **-0.352573ms**, compared with the historical public median difference
**+80.024641ms**. This diagnostic does **not support attributing that80ms to
these particular helpers**. It does not rule out other calendar/preparation
costs, aggregate noise or binary/runtime effects, and is not a measured
whole-call decomposition. Do not treat source weights as the missing work ledger.

## Failure, Support And Cleanup

The initial writer attempted to overwrite create-only `progress.json`; keep
its FAIL. One complete funding cell was reused. A mask attempt reached saved
output/profile but lost raw samples at the writer error and staysUNCERTIFIED;
exactly one replacement was admitted. Seven cells were measured in successor,
not eight reruns. Both versions/costs are retained. Architecture was initially
refused before entry, then passed after the registered recovery.

Nine current cold testsPASS, architecturePASS, eight-cell readback reconciliation
PASS. Original five cold nodes were requalified, not counted again. Their original
test bytes were recovered against the exact sealed hash and labeled as such,
not misrepresented as an original pre-edit capture. No production patch, native
import/account, optimizer, fresh full-WFO study or qualified timing rerun.

All command costs8.441349s include the failed diagnostic and observed rejected
prelaunch; host cleanup0.598693s; combined9.040042s/300s. PeakRSS158097408B,
scratch16384B. Host157PIDs/1625protected files PASS; two empty registered pytest
roots removed, no files/symlinks deleted. Observedfree+4096B/free9731792896B;
retained2486272B within8MiB at receipt, empty scratchparents8192B remain.
All source/receipts/raw samples/FAILs/artifacts/data/envs/dependencies preserved.

## Next Required Work

Do not optimize the sealing guarantee based on this result. The next Mode1
cause investigation needs a frozen-arm full-path diagnostic that separates
Python preparation/request/probe/reduction from native execution, with source/
artifact identity and accounting parity. Profiling is not part of qualified
warm/cold samples. Original p50<=1.05/p95<=1.10/RSS<=1.10 gates and historical
INCONCLUSIVE remain. Physical work lineage/producers, current fullCarry,
soak/resources and final16.8artifact/installed handoff remain mandatory.
