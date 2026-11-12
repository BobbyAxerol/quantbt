# Q121-16.5 - Combined Source Qualification

## Scope

The [owner-approved registration](COMBINED_SOURCE_REGISTRATION.md) implements
research-only typed builders, an independent cold oracle and closed output
layouts. The [historical design](g_request_designs.json) remains unchanged.
Production Python/Rust accounting, public endpoints, fees, risk gates and the
exact native wheel are not changed or executed by this work.

| Case | Purpose | Independent expectation; not a native measurement |
|---|---|---|
| D01N | Natural price-band stop rejection | Entry 10, zero exit fills; variant, not literal P04 |
| D04 | Shared algorithm/package liquidity | 6,000 + 4,000 lots, never 12,000 |
| D05 | Shared native reservation | Reserve 12,000, spendable 8,000 before the fill |
| D06 | Atomic failure isolation | Earlier algorithm fill survives; no package ghost commit |
| D07 | Firm modeled matched-partial package | Matched 2 of 5; independent public fill remains separate |
| D08 | Late hedge/cancel feedback | Physical/received/projected states separate; residual integral 27e-9 |
| D09 | Revised client mandate | Target changes at receipt 23, not availability 19; integral 49e-9 |

All quantities are native integer lots/counts from the registration. D08/D09
retain actual working primary reservation at as-of 40; neither is a request to
release it at a hypothetical later deadline. Exact G01-G03/P04-P06 remain HELD.
No synthetic test is represented as a native run or observed-market result.

## Implementation

- Builders create fresh immutable public typed envelopes and authenticate the
  entire economic/clock tree, not just counts. Unsupported case IDs fail closed.
- Cold reconciliation joins orders, actual fills, native postings/reservations,
  source budgets, positions, history, task/package ownership and mandate clocks.
  It does not match orders or create financial facts.
- Output layouts include all six source classes and the risk-summary callable,
  native flat history and reshaped public history, nullable branches, masks,
  duplicate aliases and exposed exception/partial ownership.
- Shared research capture now accepts only the exact public history class in
  that branch. Absent-object mask handling cannot excuse a missing array/mask
  within an otherwise present object. No casts, truncation or widened caps.

## Qualification Status

Sealed collection **195 cases**, pure **195 PASS / 0 FAIL / 0 SKIP**, architecture
and host cleanup PASS. The suites are 42 builder/identity, 38 oracle component/
golden/negative, 27 combined output and 88 existing wire regression cases.
Seven full canonical typed input trees and seven request/source-bound output
certificates are retained. See [machine facts](combined_source_result.json)
and [cleanup](../../maintenance/Q121_16_5_COMBINED_SOURCE_CLEANUP.md).

There is **no positive complete-account packet conformance certificate yet**:
oracle tests cover components and whole-packet rejection boundaries. They do
not certify every joined field against native output. This is a source/pure
qualification, not full cold-account or native qualification.

Peak owned RSS 242,036,736 bytes; measured seal/collect/tests/architecture total
18.714230 seconds. With the bounded 30-second final custody/cleanup allowance,
source upper is 586.694416 / 900 seconds, carrying 537.980186 old seconds.
No speedup claim or old cost deletion. Native/account/payload/network/build
counts remain zero; execution debit remains unchanged.

## Remaining Admission Obligations

The combined output certificate is deliberately fail-closed until its complete
emitter bounds are proved. In particular, finite caller caps are not evidence
that a request finishes within them. Flow/report/operation counts, scheduler
fanout, successful observation completion, remaining formatted strings and
exception publication require source closure. All seven certificates have the
same six unresolved obligations: `fills_reports_operations`,
`scheduler_total_and_clock_fanout`, `observation_complete`, `formatted_strings`,
`exception_publication`, `writer_budget`. Conservative declared domains reject
against existing writer limits (approximately 5.30-21.61 MB header bounds);
these are not actual outputs or observed overflows. Existing codec limits and
full audit requirements remain unchanged. No cap was raised or output dropped.

The two review findings fixed before seal were history-wrapper/nullable-mask
capture and the oracle's incorrect demand for a final native risk report from
an initial-only risk request. The source contract publishes no final risk
report in these requests; derived position-margin diagnostics are labeled as
such, not fabricated native evidence.

Next recommendation: close source-derived scheduler/emitter/string/error and
writer bounds, plus positive complete-packet oracle goldens. This is additional
source qualification to approve, not a native launch request. Only after actual
admission PASS should exact-wheel staging and bounded execution be proposed.

Strict observed/calibration acceptance, full ATM-10/LEG-11, base-fee protection
and nested algorithm/package activation are not promoted by this source work.
Q121-16.5 remains OPEN; no phase 16.6, CI, push or release is authorized.
