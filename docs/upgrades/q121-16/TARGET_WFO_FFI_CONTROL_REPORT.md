# Target-WFO Actual FFI And Capture Qualification

17 November 2026 UTC. **SCOPED_TARGET_WFO_ACTUAL_FFI_AND_CAPTURE_QUALIFIED**.
[Admission](TARGET_WFO_FFI_CONTROL_ADMISSION.md),
[counter recovery](TARGET_WFO_COUNTER_SUCCESSOR.md),
[retention recovery](TARGET_WFO_RETENTION_SUCCESSOR.md),
[machine index](target_wfo_ffi_control_result.json), SHA-256
`d4a1b7304246eda513d2672b28171da88aadb2cbb2c384c4fe1566a41af6023b`.
Canonical base d042dac; production source unchanged. Exact native0.4.4 wheel
796637c2 was reused, not rebuilt. No optimizer, fit, alpha study or default change.

## What Actually Ran

| Item | Result and scope |
|---|---|
| Execution FFI attempts | 18, never replayed |
| Executing batches | 15, including four batches with an expected failed metric row |
| Native preexecution rejects | 2: insufficient capture capacity and reused capsule |
| Cancelled batch | 1, six queued rows and known zero account starts |
| Candidate/fold executions | 82 source-derived rows; not all directly instrumented |
| Probe-observed account starts | 50 across ten captured invocations |
| Uninstrumented rows | 32; measured starts unavailable, not zero |
| Probe-observed work | 150 entered /148 completed opening-inclusive bars;50openings;141commands /141fills |
| Stored outputs | 16 complete native/public matrices,18attempt packets and full error/metadata sidecars |

Direct shared-tape and shared-account per-fold routes use real prepared owners,
same-close weight semantics and fresh accounts for each candidate/fold. Inputs
include uint64max and2**53+1, deliberately unsorted candidate/fold IDs. Actual
row mappings are[5,1,3,4,0,2]for scores and[3,1,2,0]for selected audits. No float
rounding of IDs, hidden sorting of input, or equating shared tape with shared
account is allowed.

## Accounting And Financial Noninterference

Complete financial/status/error columns and terminal fingerprints match within
off/on pairs. Selected audit economics match the corresponding score rows.
All request hashes remain checked individually against24canonical prepared
requests for score0/audit2; different retention is not a request-hash equality.
Independent Decimal two-rebalance equations cover12direct/shared account rows:
NAV, return identity, fees, funding, turnover, fill/rejection counts. Maximum
absolute currency error **1.8189894035458565e-12**, within the unchanged1e-8gate.

Representative observed values, from initial10000numeraire units:

| Route / Fold | Final NAV | Fees | Signed Funding | Fills |
|---|---:|---:|---:|---:|
| Direct /10 |10000.892921 |0.050477 |-0.020189 |2 |
| Direct /20 |10000.890093 |0.050491 |+0.010097 |2 |
| Shared /10 |10000.107559 |0.044139 |-0.002533 |4 |
| Shared /20 |10000.219722 |0.088298 |+0.002535 |4 |

These rows use the first input candidate; full precision remains in packets.
Funding occurs after entry and therefore tests actual carried debits/credits.
These are three-observation synthetic accounting controls, **not meaningful
Sharpe, alpha-edge, independent-OOS or regime-robustness evidence**.

## Failure, Ownership And Cancellation

The finite-overflow suffix runs after a real entry. Each captured failed row
keeps one account/opening, three entered/two completed bars and direct1/1or
shared2/2prior commands/fills. Its public metric status remains failure9with
the error table, not a valid zero-PnL account. Complete work capture is not
successful financial execution or a complete terminal NAV for that failed row.
Other successful rows still pass their independent accounting goldens.

Fresh parsed/native/matrix snapshots agree, dictionary mutation is isolated,
reset preserves runtime ID and increments generation, and clear-cancel restores
the same financial result on fresh accounts. Eight current-process snapshots
survive later execution, reset, cancellation and batch/runtime close. Earlier
capsules2/4retain their same-call/copy/serialized proof; they were not falsely
restored as live native objects after process termination. Common frozen owner
types have additional actual lifetime witnesses in the remaining calls.
Call IDs are process-context identities, not globally unique archive IDs.

## Two Checker Corrections, No Financial Retry

The first stopped comparison expected cumulative metadata.worker_tasks to be
equal:6and12were both correct. Every new call now checks before/after logical
row and score/audit-batch deltas; all other metadata is compared exactly.
This counter also includes cancelled rows and is **not account-start evidence**.

The second stopped comparison incorrectly equated score/audit request hashes.
The request fingerprint includes output profile. Canonical nonexecuting request
preparation plus swapped-profile/economic negative tests repaired that oracle.
Both failures and four completed calls stay; only unused attempts continued
on fresh immutable owners. No claimed exact mutable-session restoration.
A later publisher syntax error was retained with its source preimage; its
expression-only correction did not rerun finance/tests or modify production.

## Resources And Cleanup

Guarded command debit10.615478seconds includes both failed wrappers, cold
recovery, preparation and architecture; cleanup7.055389seconds. Conservative
other preparation booking180seconds gives197.670867/900seconds. The booking
is not a measured runtime. Successful suffix runtime2.027098seconds /sampled
owned peak RSS182,464,512B is **not a matched latency or speedup result**.

Complete measured packet maxima:17arrays /666raw-array bytes /35,734JSON bytes;
all fit256arrays /4MiB /256KiBwithout dropping fields. This is an actual-output
certificate, not a falsely proved static upper bound. Host cleanup checked
147PIDs /33,118protected files;7,969original pins unchangedlive plus eight exact
source preimages. Six staged files removed/no links, scratch0, observedfree
+18,325,504B; finalfree8,449,880,064B /5,919,413inodes. Retained3,731,456B /32MiB
at receipt. Exact wheel, all packets, old failures/source/data/env/cache stay.

## Remaining Qualification

This strengthens Q121-03ownership/reset/cancel and Q121-15prepared/score-audit
boundaries. It does not qualify public WFO/source-generation/mixed-route
six-counter joins, mid-execution interruption, long plateau soak or matched
Mode1performance. Historical Mode1p50regression and INCONCLUSIVE rows remain.
Q121-16.6 stays CLOSED_SCOPED; **16.7 and16.8 remain OPEN**. No CI, push, merge,
tag, activation, release, publication or scope reduction.
