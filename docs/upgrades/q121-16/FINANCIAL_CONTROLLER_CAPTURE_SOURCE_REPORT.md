# Financial Controller Capture And Source Join

20 November 2026 UTC. **Source/cold qualified; actual public account proof open.**
[Admission](FINANCIAL_CONTROLLER_CAPTURE_SOURCE_ADMISSION.md),
[machine index](financial_controller_capture_source_result.json),
[native producer qualification](FINANCIAL_CONTROLLER_WORK_NATIVE_REPORT.md).
Closure requires the index's final host custody/cleanup receipt.

## Usable Source Surface

`capture_actual_work(financial_controller=True, lineage=True,
native_work_binding=qualified_binding, ...)` enables a separate controller
collector on the existing financial bridge. `financial_controller_snapshot()`
returns immutable original scalar observations. The existing
`financial_work_ledger_snapshot()` composes a V3 view when this flag is enabled;
optional metric capture still composes the V2 measurement fields underneath.

Default-off calls do not import the new collector or read its sidecar. V1
snapshot classes, pickle layouts, original metadata, financial execution,
sampler/selector/Ridge, clocks and accounting are unchanged. Old wheels reject
the explicit controller capability before account allocation. Native source
and the qualified `cd5274b8...` wheel remain unchanged; no rebuild is needed.

## What The View Means

The raw primary unit remains
`native_bar_controller_completed_ohlc_range_phases_v1`. Dispatch attempts,
installations, retries and completed phases have separately named units.
Original bridge invocation/request/source, native account owner/generation and
actual configured identities are retained. Aliases/cache reads are consumers,
not additional native execution. Open, missing, uncertain, foreign or
contradictory observations cannot become measured zero.

The normalized V3 stores every complete raw snapshot once, beside its original
bridge identity and support; the capture header retains schema/run/revision/
binding/closed state. Exact reconstruction of the original typed capture is
tested, not truncation or discarded audit. `ledger.controller.metadata()` still
returns the original capture on explicit request.

These are **account-lifetime prefixes**, potentially inherited by a checkpoint.
No newly-executed delta or aggregate work total is invented. Legacy six-counter
values/coverage/reasons remain unchanged, including unavailable controller
`scored_bars`. Raw controller phases do not become NAV days or Sharpe samples.
Required whole-study leaf coverage and checkpoint delta qualification stay false.

## Source-Reason Reconciliation

The exact capture-accessor integration test exposed a real new-view gap:
the live lineage collector emits `bridge_capture_incomplete` for V1's missing
controller scoring calendar, unlike the first hand-built fixtures. V3 now
classifies only the exact marker of an existing terminal controller bridge
whose fills and applicable commands are known and whose capture/cleanup have
no error. It exposes that legacy counter-support classification separately;
the original marker remains in base output. Unknown fills/commands, capture
errors, partial accounts and unrelated markers are not forgiven. This is not
a relaxation of any financial or legacy completeness gate.

## Verification And Retained Failures

**1,606 distinct current source nodes:** 40 collector controls, 65 join controls,
one exact capture-accessor integration control and 1,500 affected regressions.
The 40 unchanged nodes are reused after an appended test; V1/V2 regression
dependencies remain exact after the V3-only reason correction. Current join
and accessor nodes are executed against that correction. Historical repeated
passes are not added to the distinct count.

Sixty cold checks retain exact results for 12 default V1 vectors and nine saved
financial scopes, including the original V2 metric view, plus five immutable
dataclass layouts and the complete unchanged Rust input roster. No historical
account or optimizer replay, native import, JIT, build or network occurs.

Four guarded FAIL receipts stay: the round-trip test's list/tuple mismatch,
the cold helper's forbidden Git subprocess attempt (blocked before spawn),
the accessor's initial missing reason assertion and its diagnostic revealing
the live-lineage classification issue. Each preimage, partial result and cost
remains. Successors correct the fixture/manifest adapter and new V3 classifier;
no old receipt is changed to PASS.

## Cost And Next Gate

Opt-in capture adds read-only capability/sidecar/scalar decoding. It adds no
financial execute/advance/submit or extra mutable-account snapshot invocation.
Existing execution-crossing counters exclude those metadata reads by definition;
getter decoding is not claimed free or absent. Performance remains unclaimed.

Architecture, exact source history, two protected hash passes, host-owner checks
and inactive scratch cleanup are required. The index records actual bytes/RSS/
costs and all failures within the original source budget. No service or global
cache cleanup, private alpha, wheel/data/environment deletion or repeated dedup.

Next admission must qualify bounded actual Python static/feedback accounts,
independent accounting, original output/error custody and getter ownership on
the exact retained wheel. Source doubles are not that runtime proof. Remaining
R04/R05/R07, Q121-16.7 and final Q121-16.8 remain open; no CI/release or default
promotion.
