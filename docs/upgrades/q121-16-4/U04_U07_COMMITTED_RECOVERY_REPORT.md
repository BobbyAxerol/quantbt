# U04-U07 Committed-Dispatch Recovery And Three-Pilot Result

11 November 2026, UTC. **COLD_RECOVERY_PASS / U05_U06_PASS /
U07_INPUT_GAP_FAIL_RETAINED / Q121-16.4_OPEN**.
[Owner-approved admission](U04_U07_COMMITTED_RECOVERY_ADMISSION.md),
[machine result](u04_u07_committed_recovery_result.json),
[original failed successor](U04_U07_FOUR_PILOT_SUCCESSOR_REPORT.md),
[supplement contracts](SUPPLEMENT_CONTRACTS.md),
[cleanup](../../maintenance/Q121_16_4_U04_U07_COMMITTED_RECOVERY_CLEANUP.md).
Follow the admission's linked Q121-04/05/06/07 detailed guide; no16.5,
CI/push/release or whole-guide PASS is implied.

## Scope And Implementation

Only the cold history oracle, hand-specified test histories, focused regression
tests and explicit continuation owner/transport changed. Rust/core ledger,
account/margin, prices/fees, sizing, expected amounts, request bytes, economic/
available/received clocks and comparison tolerances did not change.
The same source-qualified wheel is restored, not rebuilt.

The old oracle treated an external opportunity as an immediate fill. The
corrected bounded oracle keeps the position unchanged at opportunity dispatch,
requires the zero-latency generated match, then joins account state to the
independently checked posting prefix. No fixed generated event IDs from the
saved outcome are used. Only the protected order-event namespace and relative
opportunity-to-match edge are checked for these fixed graphs. Earlier ID
allocation holes, such as a future package deadline, are not declared missing
observations. This is not a general arbitrary-scheduler or unexposed cause-DAG
certificate; existing `causation_scope` remains explicit in oracle outputs.

Goldens now separate input observation and generated mutation, including
reservation commits. Negative controls reject early/late fills, missing/
duplicate committed dispatch, missing opportunity and incorrect journal despite
correct terminal values. Independent cash/debt/fee/NAV/risk/mask/lifecycle
checks remain. The relative-ID/zero-latency rule is admitted only for the frozen
pilot graph, not arbitrary strategies or competing order allocations.

A distinct `committed-dispatch-v1` context limits new finance to U05/U06/U07.
U04 stays a hash-bound saved packet. The context carries prior58.929099seconds
and retains a historical base plus additive pin overlay rather than copying
account arrays or whole source snapshots. One read-only reviewer found an init
local-import bug and an inconsistent secondary roster check; both were fixed
before execution, with direct regression tests. Bounded recheck found no
remaining findings; reviewer closed without running code/accounts.

## Gates And Actual Work

Evidence root: `.maturin/q121-16-4/attempt-001/u04-u07-native-03/`.

| Gate | Actual Result |
|---|---|
|Create-only source/custody|PASS;1258source pins,3206historical phase files,59prior intents|
|`pure-01`|240PASS,0failed/error/skipped; contract-only boundary0violations|
|`recover-01`|PASS; saved U04packet audited,0native imports/accounts/reruns|
|`restore-01`|PASS; same exact wheel/output seal/RECORD/303Rust inputs|
|`probe-01`|PASS; one zero-account probe, actual origins/API/ABI/all four envelope handshakes|
|`case-01`, manifest5 U05|PASS; one new public account, full packet before oracle|
|`case-02`, manifest10 U06|PASS; one new public fill-replay account, full packet before oracle|
|`case-03`, manifest28 U07|FAIL_RETAINED; native fee-input error, complete partial packet saved|
|Final four-complete-packet command|NOT_RUN: U07 has no complete horizon result; prior failure stops queue|
|Post-failure cold disposition readback|Three full cold oracles PASS; U07 partial stays INCOMPLETE, no new finance|

The240current pure cases comprise177shared packet/oracle/request tests,
47context controls and16committed-dispatch/recovery tests. The context suite
has one fewer count variant than its prior four-call version because the cap
is now three. Do not sum these240with the historical225as independent coverage.
All three authorized new financial slots were spent once; no unused slot or
automatic retry remains. Original intent total62=59+3. Of34original manifest
cases, five have ever been attempted and29remain unadmitted/NOT_RUN.

## Numerical Financial Results

Counts are in currency quantum0.01. Risk names below are actual contract
statuses; an omitted U06risk/history request is not a zero-risk certificate.

| Case | Saved Outcome | Proof And Remaining Obligations |
|---|---|---|
|U04 cash20, cold recovery|cash3000counts,short1,basis10,fee0,NAV20,IM20/MM10|12snapshots/1posting row; accepted1,filled2; SolventAndLiquid; no reserve/debt. Same original account/packet, not rerun.|
|U05 partial recovery|available650/reserved25/principal200counts,short1,basis10,paid fee25,NAV4.75|24snapshots/7posting rows; actual BUY1ofrequested2at10. IM5/MM4,initial deficit0.25/MMdeficit0,MarginBreach; remaining order/reserve/debt retained, no forced close or repayment.|
|U06 quota/grace|available15000/principal10000/interest80counts,NAV49.2|Four exact source carry events; daily booked increments0/0/80,1posting row. Debt outstanding, no order/fill. No observation plan/risk requested; history absent/risk null remain explicit.|
|U07 main branch|partial cash2500counts,0postings,0fills; native NAV null/statusINCOMPLETE|Order record exists but full-horizon acceptance/fill/cancel/risk path is not certified. Do not replace null with25or report the expected NAV24as actual.|

U05shock clocks remain available5/received8, recovery starts8, actual fill10;
the future mark/risk events at20are retained but unused at cutoff10. U06rates
retain economic/available boundaries and separate +7nsclient receipt; grace
does not add credit or erase the principal. No label0or synthetic flat account
was substituted for the failed U07horizon.

Actual tiny native calls: U05simulate0.016884744seconds/full encoded packet12291
bytes; U06simulate0.006169797seconds/2469bytes. These are scoped work timings,
not alpha economics, matched performance benchmarks or advertised speedups.

## U04 Recovery Custody

Original native-02failed guard/receipt remain byte-identical and FAIL_RETAINED.
New `recover-01/recovered-oracle.json` certifies that saved account under the
corrected cold oracle. Source packet manifest remains
`351bee43bc7e343b35a73c37795b6b198c3527070ed6411cd293244427fa61fd`.
All12snapshots, exact input IDs/clocks, cash/position/fee postings, fill reports,
terminal risk and reservation checks PASS. A new receipt is not backfilling
the historical failure, nor permission to rerun cash19/cash20.

## U07 Input Gap, Not A New Core Fix

`case-03` fails inside the public native adapter with:

```text
InvalidInput("no currently available effective fee schedule")
failed_operation=Some(144115188075855873)
```

The unchanged [builder](../../../tools/q121_runtime/request164/u07.py) creates
one explicit dynamic schedule: revision2,effective6,available6,fee2perlot.
The initial W order is at1. Although its static instrument binding says fee1,
the explicit dynamic profile has no eligible schedule at the initial frontier.
[Native selection](../../../rust/crates/quantbt-engine/src/orders/execution_v1/effective_rules.rs)
requires a currently eligible schedule before selecting a tier; fallback to
static rules applies within a selected tier's omitted override, not when the
entire schedule is unavailable. Silent fallback here would conceal missing
fee knowledge.

Thus the intended positive fixture lacks its initial effective schedule. The
core fails closed before financial posting/fill, and returns a captured partial
result. No evidence here shows an incorrect fee debit or margin calculation.
However, it also does not prove the intended X/amend rejection and later
cancel-remainder behavior. Pure structural/hash/literal checks did not cover
this temporal fee availability; that is a fixture-admission coverage gap.
The related13U07requests reuse this profile builder; their positive-path
qualification must not be inferred from schema-only preparation.

Full partial output is retained in `case-03/full-output.json`, linked to the
original request hash and native exception. Raw native history is present;
adapted public observation history is absent because execution failed.
The expected full-horizon NAV24is not an observed result. U07input/source/
oracle/core were not changed after the failure and the account was not retried.

## Resources, Artifact And Cleanup

Same CPython3.12/Linux source-core1.2.1/native0.4.4, API0.4/ABI0.5:
wheel SHA `b9615a853a8345dc1ce0794e1a940658942fb6af46303a00e01782198b19ae0b`.
All303Rust build inputs match. Only seven named preexisting research-oracle/
harness/test files differ from the prior source entry; focused new modules/
tests and current admission are explicitly pinned. No public API change,
native build, environment install, network, optimizer or release workflow.

Current guarded commands59.015448seconds plus entry2.728458/cleanup6.758988/
external cold-metadata charge30and prior58.929099 total157.431993/1200seconds.
No cost reset; these are guarded charges, not conversation wall time.
Largest sampled child-process-tree RSS220479488bytes; scratch6811648bytes.
After cleanup combined old/new lane retained1368064bytes and whole phase
118534144bytes remain under3MiB/128MiB. Historical-base overlay avoids another
large source/evidence copy. A first metadata export exceeded the tool response
limit; compact re-export changed no authoritative receipt or financial work.

Host cleanup checks160PIDs/1258source pins/3206historical files/63current
evidence files,0busy/protected mismatches. Only registered native-03scratch
was removed; reviewed internal symlinks/FIFO were not followed. Observed free
delta+7675904bytes; disk after13052178432bytes. All successful/partial packets,
FAILs/JUnit/logs/artifacts/data/envs remain. Staging is absent.
Final AST/JSON/diff and18new-document local links pass;1258source and3206
historical hashes match. The updated plan is the only existing metadata delta
from the cleanup's current-file pins. Static custody is not U07acceptance.

## Next Approval

Propose **a separate versioned U07fixture successor**, keeping the original
34manifest/failed input immutable: add explicit revision1fee1schedule with
effective/available0, keep revision2fee2at6and risk revision/expected money
unchanged. Add temporal fee-coverage pure preflight and positive/future/missing
baseline controls. Do not change core fallback behavior or any risk/fee law.

After source/input sealing and pure qualification PASS, fresh exact-wheel
staging/zero-account handshake and **one newly admitted U07successor pilot**
can be requested. No Rust rebuild currently indicated; do not rerun U04/U05/U06
or retry the spent old U07request. The final four-valid-account synthesis stays
pending that positive witness. Other29cases, D01/D02, phase disposition and
16.5remain separate decisions; this report is not full-guide acceptance.
