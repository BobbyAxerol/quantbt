# Current Installed Execution And Export Qualification

22 November2026UTC. **SCOPED_PASS / Q121-16.8_STILL_OPEN**.
Existing16.8B/E/F and approvedP3 only; no production code, Rust, default,
methodology, optimizer, network, build, CI or release change in this tranche.
[Admission](INSTALLED_EXECUTION_ADMISSION.md),
[cold scalar successor](INSTALLED_EXECUTION_COLD_SUCCESSOR.md),
[timing disposition](INSTALLED_EXECUTION_TIMING_DISPOSITION.md),
[machine index](installed_execution_result.json).

## Exact Artifacts And Actual Calls

Both outside-checkout targets used core1.2.1wheelSHA`3d7fce69` and native0.4.4
SHA`315fd984`. The second core wheel was independently built from the qualified
sdist and is byte-identical. Separate installs/RECORD ownership/import origins
were checked; no checkout/src or global QuantBT/native fallback. One shared
optional PyArrow25wheelSHA`5d1dbf24` was installed offline; it is not a new core
dependency. See [producer qualification](FINAL_CORE_ARTIFACT_REPORT.md).

| Control, once per target | Actual expected accounting | Additional proof |
|---|---|---|
| I01: OHLC multi-TP |1000opening;entry10@100;four exits2@110/120/130/140;runner2@90;final1180,flat,6fills |One closed episode, net+180, win-rate100%; structured metrics and displayed values |
| I02: OLHC adverse |1000opening;entry10@100;stop10@90;final900,flat,2fills |One closed episode, net-100, win-rate0%; not two trades because there are two fills |
| I03: chronological JSONL |Parent BUY1@90 then child SELL1@110 on remaining path;final1020,flat,2fills |Actual three export tables; parent-fill activation segment0/fraction0.5; canonical lineage |
| I04: same chronological recipe, Parquet |Same asI03;separate actual endpoint/account |Actual Arrow and complete pandas Arrow-backed readback, not mocked codec |

Eight financial invocations total,24fills; no hidden second backend runs,
proposal slots or model fits. Fees/funding are explicitly zero in these tiny
controls, not a new proof of nonzero-cost/carry economics. The two-bar Sharpe/
CAGR values are captured for completeness, not interpreted as strategy evidence.

## Output And Decision Semantics

Every account retained all17declared result fields before financial/report
assertions:136actual field captures, plus separate synthetic zero-account
identity/codec probes. Largest actual field152,414bytes; largest complete
result171,829bytes, below unchanged2MiB/field and4MiB/result caps. All actual
full reports, default text and12export files are retained. No replay or owner
reconstruction was used to recover the outputs.

All16non-metadata fields match across artifacts; metadata is fully inspected
after mapping only declared case/installation roots. The sole remaining
non-equality dimension is the explicitly measured `execution_counters.native_step_ns`:
I03=2,417,923/2,426,139ns;I04=2,398,059/2,401,780ns. Both actual observations
remain; this is not bitwise metadata equality or a benchmark/speed claim.
Whole structured reports and displayed text match across the two artifacts.

Actual child-fill metadata preserves tag, campaign/cycle/level, parent andOCO;
campaign`2**62+19`, nestedID`2**60+1` and null stay exact. Export paths are unique,
regular, non-linked files under each case's exclusive directory. Command/
lifecycle schemas are checked for their declared order/parent/activation fields;
they do not promise all six fill-lineage columns. JSONL retains its documented
millisecond timestamp/finite-float convention. Parquet uses raw Arrow and
`dtype_backend="pyarrow"`; default pandas conversion is not certified.

## Tests, Review And Failures

Thirty distinct current pure tests:16initial isolation/RECORD/capture negatives,
7cold-gap controls,3numeric-record controls and4timing-disposition controls.
Architecture/docs/whitespace and zero-account target identities PASS. Independent
read-only review found missing assertions, not endpoint failures. The missing
sequence/display/export/whole-report checks were completed from saved outputs.

Two supplementary cold FAILs remain unchanged: first a numpy-scalar archive
record was incorrectly compared directly to a number; then metadata equality
incorrectly included a measured runtime duration. Seven cold tests and the
completed I01/I02 cold pairs were reused where unchanged. No financial account
was repeated. Failure costs and full diagnostic differences stay in the index.

Before custody, all guarded command time was90.73seconds, including failures;
source charge upper436.64seconds includes270initial/sidecar,120review and20
diagnostic allowance. Maximum observed child-tree RSS246,087,680bytes. These
are qualification costs, not performance comparisons; cleanup/final publication
costs are charged separately in terminal custody.

## Cleanup And Remaining Scope

The machine index requires host-visible ownership checks and two full inherited
protected-file hash passes before deleting only this tranche's scratch and
three installed targets. Exact artifacts, input/result/report/export/error
packets and offline wheels are protected. After cleanup these targets are not
claimed currently installed; later consumers require fresh installation.

This closes the named current installed intrabar/chronological export/closed-
outcome-display witnesses. Remaining current family/Mode4/Mode5/financial-WFO/
APF/CLI/plot consumers,310records/96WPs, final manifests/privacy/migration/
handoff remain separate16.8obligations. Do not reopen16.6, repeat completed
optimizers, expand fidelity claims or promote defaults from this report.
Remote portability, CI/release/publication remain unauthorized.
