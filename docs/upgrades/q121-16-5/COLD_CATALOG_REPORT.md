# Q121-16.5 Cold Validation And Catalog Report

11 November 2026, Asia/Saigon.
**24 COLD CASES PASS / 8 HARNESS TESTS PASS / CATALOG PROBED / NO PILOT ADMISSION**.

## 1. Actual Status

Completed the owner's approved cold/preflight and bounded public catalog grant.
Q121-16.5 remains open. No new account, matching, native lifecycle, observed
six-window integration, empirical calibration or release certificate.

[Machine result](cold_catalog_result.json), [admission](COLD_CATALOG_ADMISSION.md)
and [phase plan](../../../upgrade/implement.md#q121-16-5) define the scope.
The original preparation report/manifests stay immutable historical checkpoints.
The machine result provides their explicit current-state successor.

## 2. Baseline And Source

Base `6968496`, feature branch `feat/v1.2.1-economics-apf`.
Production Python/Rust/accounting/financial metrics, public endpoints, defaults,
scientific estimators and native wheel are unchanged. Source core1.2.1/native0.4.4.
Only dedicated research harness/tests, metadata and current plan are added.
The owner's unrelated plan edit is excluded from the commit.

Entry SHA256:
`9a0935f46ad15d201ffb017e92ad4e6d0651970462d440edcebe2ce1f8229ef6`.
It binds4,693unique source/history/current input paths, the24case roster and
fixed catalog objects. Historical16.4failed packets/receipts and accepted limits
remain intact. This is not final installed-artifact qualification.

## 3. Planned Versus Actual

| Work | Actual evidence | Still not certified |
| --- | --- | --- |
| Import gate | Ordinary source imports,196core module origins, no QuantBT-native import/account or endpoint instance | Arbitrary-code sandbox/security guarantee |
| O01-O08 |8PASS: existing OCO choices, invalid enums, time/action bounds, split-TP capacity | Actual stop/TP/cancel/late-fill financial traces |
| F01-F08 |8PASS: base-fee guards, quote/zero controls, definitions and fee schedules | Nonzero-base-fee spot protection execution |
| P01-P08 |8PASS: namespaces, symbol/setup clocks and unsupported nested command type | Actual parent/package coexistence, reversal, matched-partial recovery |
| Harness |8PASS: name/type guards, metadata URL rules, byte/redirect and durable reservation boundaries | Real negative native/financial execution or live fill calibration |
| Catalog |12requests,10complete responses,2incomplete at cap | Admitted book/trade pack or per-window completeness |

All24domain tests are singleton nodes, with passing setup/call/teardown and no
skip/xfail/deselection. There are five accepted typed-construction cases and
19specific expected-rejection cases, not five accepted financial requests.
Eight harness tests are reported separately; their failed-connection control is
synthetic and performs no DNS/HTTP.

## 4. Shared Authority And Implementation

Real constructors in `quantbt.core.order_algorithms`, `order_execution`,
`order_execution_rules`, `package_execution` and `package_events` are tested.
No fake package or copied validation implementation substitutes for them.
Dedicated factories avoid old public fixtures that deliberately call native.

Native-import/call/IO guards precede imports and pytest. Financial constructors
are checked by actual instance type/module, including dataclass-generated
initializers. Python endpoint definitions do load transitively; this is recorded,
**not described as an instantiated endpoint**. No constructor or execution call
is observed. Project imports verify source bytes before execution and do not
load shared bytecode. The sealed inventory also rejects unpinned executable
additions. No source cache is deleted to make the gate pass.

## 5. Contract Decisions

Fill-OCO and trigger-OCO remain different, with no new enum or fallback.
Nonzero base-fee protection remains explicitly rejected; quote/zero controls
do not authorize gross-sized exits under a different fee currency.
P07's missing-FX frame is structural input for a setup-time rejection only,
not an admissible valued account. Constructor namespaces are not live resource
sharing or nested algorithm-owned package support.

No financial/scientific mathematics changed. Displayed-cost attribution retains
the previously specified instantaneous-taker versus child-clock distinction;
this grant runs no cost-model fit or new fill-cost experiment.

## 6. Tests And Review

| Command | Outcome | Full guarded wall time | Peak sampled owned RSS |
| --- | --- | ---: | ---: |
| imports | PASS |24.372s |229.20MiB |
| harness |8PASS, pytest0.23s |5.887s |69.97MiB |
| cold |24PASS, pytest24.06s |31.594s |237.20MiB |
| catalog |Within approved transport limits |7.757s |62.42MiB |

Cold command sum61.853s<=600s. Pytest time includes collection/import overhead;
these source-only cold measurements are not a production latency benchmark.
All three test phases, exact selectors and module origins are retained.
No suite failure or automatic rerun occurred after sealing.

Static review identified harness issues before execution: actual constructor
identities, collect-only environment injection, source additions/ignored
artifacts, clock finalization and HTTP prerequisites. They were corrected before
the single sealed execution. Final review had no remaining actionable finding
in that delta. Review was static, not native financial validation.
Both author/inventory delegates and the reviewer are closed.

## 7. Actual Catalog Findings

All12HTTP responses have status200; ten bodies are complete. The two large OKX
documents are retained **incomplete**, not successful whole-schema verification.
Total bytes read872,021(about851.6KiB), below4MiB. No retry, redirect follow,
archive download, credentials, WebSocket or provider trading/account API.

### Binance Scope

The official index established the registered S3 catalog-host reference before
S3 queries were sent. Complete, non-truncated spot root listings show daily
and monthly prefixes. Monthly categories are aggTrades/klines/trades. Daily also
has an unexplored double-slash prefix `data/spot/daily//`; do not silently erase
this anomaly or claim every possible descendant was searched.

For ETHUSDT, each of the three fixed dates lists one trade ZIP and checksum:

| Date UTC | Listed trade ZIP size | Body downloaded |
| --- | ---: | --- |
|2026-11-04 |21,142,350bytes |No |
|2026-11-05 |22,900,948bytes |No |
|2026-11-06 |16,188,813bytes |No |

These are object metadata, not decoded trades, snapshots or continuous L2.
**No eligible historical L2 pack was identified in the inspected catalog scope.**
This is not a claim that Binance or the host has no L2 anywhere. Do not download
roughly60MB of trades and pretend that it supplies the missing book sequence.

### OKX Scope

The complete [historical-data page](https://www.okx.com/historical-data) advertises
L2 history from March2023. This is category availability, not an ETH-USDT pack
or guaranteed access/completeness at six registered windows.
The docs body stopped at524,288bytes, changelog at262,144bytes. Full catalog
parameter/range/entitlement and sequence-rule qualification remains unresolved;
the known route was not found as a complete schema in those prefixes.

Current public metadata confirms ETH-USDT spot, tick0.01USDT/ETH,
lot0.000001ETH and minimum0.0001ETH. These are current OKX facts, **not historical
rules**, and cannot reuse Binance's0.0001ETHlot as the same encoding.
No parameterized catalog API or archive URL was guessed or requested.

## 8. Economics, Performance And Resources

No profit/alpha/queue/latency/impact conclusion follows. Public trade prints are
not fills for our hypothetical orders. No independent own-order/ack target was
obtained, so empirical queue/impact/actual execution latency remains
NOT_IDENTIFIABLE in this inventory.

One serial worker and one configured numeric thread; maximum sampled owned RSS
248,717,312bytes(237.20MiB)<=512MiB. Import worker self peak206,729,216bytes is
retained separately. No kernel execution or a Rust-versus-Python timing claim.
All source/clock/accounting contracts and original trials remain unchanged.

## 9. Public Compatibility And Privacy

No endpoint, default, dependency or ABI change. New harness/tests are research
tooling, not an installed feature claim or package runtime dependency.
Bodies/intent/JUnit/receipts live in ignored `.maturin/q121-16-5`, not PyPI.
No private alpha was read or run. No token, credential or environment dump is
included. No CI, push, merge, tag, release or publication.

## 10. Remaining Gaps

- Six bootstrapped, clock/sequence/depth-qualified windows across three dates:
  **not admitted**. The old14-second cell remains separate historical evidence.
- Parent/package financial race/recovery/ATM-10/LEG-11 evidence: **NOT_RUN**.
- Nonzero-base-fee net-acquired protection and nested legs: **not activated**;
  guard PASS is not a scope waiver or execution support.
- Independent queue/impact/ack targets: absent in inspected handoffs; no fit.
- Source-final APF/performance/installed gates stay16.6/16.7/16.8.

No unresolved failure was found in the32executed cold/harness cases. That is not
a claim of zero untested domain gaps or whole-phase PASS.

## 11. Recommended Next Approval

[Next source/trace proposal](NEXT_SOURCE_AND_TRACE_PROPOSAL.md): prepare public
OKX catalog/schema admission and exact parent/package expected traces, using
current witnesses and no optimizer rerun. No additional request quota, archive,
native build or financial pilot is activated by this report. Acquisition/pilots
need a concrete pack/request/output/time forecast and separate owner approval.

## 12. Cleanup And Rollback

[Host cleanup](../../maintenance/Q121_16_5_COLD_CATALOG_CLEANUP.md) PASS:
161host PIDs,4,748protected paths, zero busy owners/hash mismatches.
Removed only registered inactive scratch, reviewed one internal pytest link,
observed free disk+40,960bytes. Raw scratch allocation was8,192bytes; the free
delta is an observed filesystem change, not attribution of every byte to us.
Retained allocation at cleanup1,957,888bytes<8MiB, before these final reports.

Bodies, FAIL history, JUnit/logs, source/data/artifacts/environments remain.
Scratch consumers are gone; no native installation was ever staged. These
test/tooling changes can be disabled without changing production behavior.
No old receipt is edited into PASS and no new phase is auto-activated.

## 13. Reproduction And Artifacts

The exact admission source, command intents/logs/receipts, JUnit, result JSON,
catalog body hashes and cleanup remain at:
`.maturin/q121-16-5/attempt-001/cold-catalog-01/`.
[Machine result](cold_catalog_result.json) joins all24cases and every catalog
object, with separate axes/current-manifest dispositions. Entry is single-use;
do not rerun the spent probe or claim cleaned scratch is an installed consumer.
