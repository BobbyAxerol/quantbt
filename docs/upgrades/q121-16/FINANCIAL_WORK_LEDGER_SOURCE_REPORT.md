# Financial Work Ledger - Source And Retained Counter Qualification

15 November2026UTC. **PASS_SOURCE_AND_RETAINED_FINANCIAL_COUNTER_POPULATION**.
This closes the registered source/cold lane, not Q121-16.7, a current whole
study, clock certification, installed core or release. Authority:
[admission](FINANCIAL_WORK_LEDGER_SOURCE_ADMISSION.md),
[16.7plan](../../../upgrade/implement.md#q121-16-7),
[completion contract](COMPLETION_EXECUTION_CONTRACT.md).
Machine-readable[index](financial_work_ledger_source_result.json).

## Implementation And Ownership

Existing WorkLedger/InvocationIdentity/InvocationWork schemas, definitions,
authorities and default outputs stay unchanged. Their exact six-counter loop
now uses a shared pure reducer. The new versioned FinancialWorkLedgerV1 uses
that same reduction, with disjoint source-dispatch and financial-account units.
It does not copy a shared strategy evaluation onto every account/shard.

Each generation retains source ID and every logical consumer, not a fabricated
financial-request SHA. Each financial unit keeps its actual request/bridge,
native owner/commit cursor and Python/native provenance. Failed preparation or
factory work keeps its real nullable request and exception, without inventing
an account or fill count. A completed account followed by a metric error remains
a completed account plus a separate failed window/task.

The lazy capture.financial_work_ledger_snapshot() method is additive and opt-in.
Building/exporting does not invoke strategies, getters, native execution or RNG.
Units/reasons are derived init-false fields: dropping units through direct
construction/dataclass replacement cannot produce a smaller certified total.
Exports are detached; typed inputs/units/counters are immutable.

Two independent pre-seal source reviews found five concrete issues, all repaired
and tested: missing generation links, hidden partial windows, bound-request
factory failures incorrectly requiring an account, replaceable unit census,
and inconsistent cache-attempt references. Additional joins check route dispatch,
native owner overlap even across commit cursors, original error provenance and
execution phase. Historical supplied reasons are not cleared by later success.

## Current Tests

All **925distinct nodes ran in this lane**, not 925reused PASS claims. Pure,
architecture and retained cold reduction all PASS; import/execution/IO boundary
denials are empty. No native account, optimizer, build or network was executed.

| Test group | Current PASS |
|---|---:|
|work_lineage / wfo_lineage_wiring |36 /7 |
|work_capture / work_capture_wiring |74 /32 |
|financial_work_capture / native_work_snapshot |35 /509 |
|work_telemetry / exact_is_shard_reuse |67 /35 |
|new shared reducer / new financial ledger |57 /73 |

The new tests cover all six roles, static/feedback FFI populations excluding
getters/close, observed0 versus unavailable/N/A, shared generation/alias/cache,
raise/cancel/partial/missing producers, preflight before/after binding, metric
failure after execution, exact selected-prebuilt exception, source/attempt/owner
conflicts, immutable exports and disabled capture. Cold doubles do not replace
the separately retained exact-wheel/native-owner qualification.

## Already Retained Actual Evidence

Full snapshots from the existing five-account parent and four-account completion
were reconstructed losslessly and reduced without rerunning them.

| Saved case | Logical tasks | Strategy dispatches | Native accounts | Full ledger JSON bytes |
|---|---:|---:|---:|---:|
|retained-primary |5 |6 |5 |55,249 |
|selected score/audit |2 |0 |2 |16,057 |
|IS/full-shard aliases |4 |2 |2 |25,550 |
|Total |11 |8 |9 |Three separate complete packets |

The total has17disjoint work units, not17accounts or trials. Strategy evaluations
are MEASURED8; native execution crossings MEASURED9. Callbacks/fills/commands
are each MEASURED0 from these particular no-order technical controls, not an
assertion about strategy activity elsewhere. Event-only scored bars are
NOT_APPLICABLE/null under the native schema, not guessed0 or daily-NAV samples.
The selected-prebuilt case has no strategy dispatch and reports N/A/null for
that counter; its account executions still count.

The original parent source-clock defect and post-finance public-return FAIL
remain unqualified/retained. Only the two new cases have their prior independent
clock qualification. Counter reconciliation itself establishes no clock, alpha
edge, causal permission, producer attestation or complete-study success.

## Resource, Custody And Cleanup

New commands used16.597911073s; host cleanup1.712125515s. Peak observed tree
RSS226,406,400B, scratch299,008B. Host inspection checked158PIDs and5,614protected
files, then removed only35registered pytest files. Observed free-space change
+290,816B; final free9,570,156,544B. Retained13,856,768B at receipt is within16MiB;
only an empty4,096Bscratch parent remains. Source/artifacts/all old FAILs,
packets/logs/JUnit/environment/offline dependencies were preserved. No new native
wheel or current-installed consumer claim is made; prior finance costs remain
in their original receipts, not reset or charged away.

## Mandatory Remaining Work

Complete legacy authoritative producers and whole-public/current-study lineage,
then current Carry pilot/admission/full28x128mature-meta study, Mode1full-path
regression and matched measurements, reset/cancel/soak/resource gates. Final
source/artifact/installed/coverage/docs/privacy/handoff remain16.8. P-TA/P-EXEC
and these nine completed accounts must not be rerun merely for newer receipts.
