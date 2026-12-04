# FX Native Acceptance Roster

12 November 2026, Asia/Saigon. **PLANNED_NOT_RUN**.
[Admission](FX_NATIVE_QUALIFICATION_ADMISSION.md),
[source evidence](FX_OUTPUT_SOURCE_REPORT.md) and
[frozen contract](FX_INVALIDATION_AND_OUTPUT_DESIGN.md).
This is a test implementation/qualification plan, not newly executed evidence.
All cases use tiny public synthetic facts; no retained market/checkpoint decode.

## Existing Rust Witnesses

Source `rust/crates/quantbt-engine/src/account/carry/fx_invalidation_tests.rs`
contains16`#[test]` functions. G1 must capture every named function and require
its actual PASS, no ignored/filter-missing case. Loops/repeated helper calls do
not become extra independent witnesses. Current functions cover:

| Scope | Required asserted value / boundary |
|---|---|
| Five reason codes | Base/derived FX becomesNone; balance/lifecycle/postings unchanged |
| Resurrection | Old economic quote with later publication rejects; genuinely newer witness restores101and derived126.25 |
| Retry/conflict | Identical admitted identity is idempotent; conflicting reason rejects without extra observation |
| Source/revision/currency/fee/clock | Invalid input leaves frame/validity/report unchanged and posts0operations |
| Rollback | Derived-share error leaves frame/tombstone/trace uncommitted |
| Checkpoint | Fork restores its own quote; parent remains invalid and accounting states remain equal |
| Retention | score/compact/audit preserve validity and0new account operations |
| Registry | Only reasons1..5 accepted; unknown/boundary integers reject |
| Available time | Quote remains present through39; revocation available40 clears it at40, receive45retained |
| Age vs revoke | Age250valid,251stale; explicit revoke clears inside age window |
| Cache | Same valuation cache cannot return old valid NAV after clear |
| Zero vs offsetting debt | Cash-only zero buckets permit valid NAV; nonzero debt/cash offset does not erase missing-FX need |
| Direct share | Direct share revocation survives periodic and underlying refresh |
| Received vintage | Old positive/missing feedback cannot overwrite newer per-currency authority |
| Cross-numeraire | Missing reference clears all dependent cross-rates; unit numeraire remains1; restore uses existing cross law |
| No-op observation | Unchanged price still emits direct/derived authority once, with no duplicate rows |

Most functions deliberately call internal helpers or `process` directly.
Their success cannot alone certify constructor activation, compiled reader,
queued feedback, public history or wheel ownership. The following rows are
mandatory before claiming exact-wheel FX qualification.

## Synthetic Compiled/Public Roster To Implement In G0

| ID | Test and independent expected output | Coverage not replaceable by helper-only assertion |
|---|---|---|
| N01 | Fresh staged extension: declared1.2.1/0.4.4, API0.4/ABI0.5, FX capability and schema1, correct readonly getter columns | Actual module origin/hash and descriptor, not version-string mock |
| N02 | Invalid wire: bool/float/mutable payload, reason0/6, unknown/reporting currency, nonliteral unused fields/fees fail before financial dispatch; old descriptor refuses the feature | Both strict Python envelope/bare feature path and direct compiled ingress; no fallback |
| N03 | Constructor-admitted valid ->invalidate ->fresh restore through the real clock/session; late old witness cannot resurrect | Do not set`fx_invalidation_enabled` manually as the qualification witness |
| N04 | Quote quantum0.01/base lot1, opening100000quote counts; buy1@100, fee0.0004: postings100000->90000, base0->1, quote90000->89996 | Actual output/cold oracle, not the hand-authored packet alone; all3retentions keep identical money |
| N05 | Revoke held baseFX: NAVinvalid/null+issue, quote89996/base1and fee4unchanged; all-zero base buckets keep cash NAVvalid, offsetting nonzero debt remains invalid | Native validity masks, raw facts and posted amounts; no numeric0or peg substituted |
| N06 | Explicit observation plan: before availability quotevalid, at availability invalid, no earlier snapshot rewritten; legacy observation_planNone stays no history | Actual retained native snapshots and public wrapper; masks and clocks, not terminalNAV interpolation |
| N07 | Direct-share invalidation and later underlying refresh/restore preserve direct tombstone; checkpoint/reset independent and share derivation still uses existing law | Actual session advance/owned checkpoint, not just map copy |
| N08 | Source sequence/revision/event conflict, genuine fresh restore, failed derived refresh/fee/input and current-event rollback retain earlier committed state | Unchanged raw account/order/clock/report state; distinguish preflight from post-dispatch incomplete output |
| N09 | Positive event available10/received50; revoke available20/received30: client at30 sees missing FX, old feedback at50 cannot restore it | Real queued package/client feedback path, not retain_received_fx alone |
| N10 | Newer restore feedback arrives before older revoke; old missing feedback cannot erase it; unchanged-value observation still updates receive authority | Native emission/source binding, tied timestamp order and no-op delta propagation |
| N11 | Full native risk update with old positive FX cannot bypass revocation; full client risk packet uses received display, not native future knowledge | Actual PackageRiskUpdate and receive dispatch, no manual frame patch |
| N12 | DisplayUSD/riskEUR, revoked EUR makes USD/GBP risk cross-rates missing; restored fresh EUR re-establishes correct ratios without altering marks/haircuts | Both full-packet and delta paths, complete denominator dependency set |
| N13 | Derived-FX/package scheduling failure rolls back new frame/source validity/trace and current generated metadata, but not prior independent committed financial work | Actual staged event/scheduling fault witness, not whole-request undo |
| N14 | Getter arrays correctuint64/int64columns, read-only owned buffers, alias/snapshot/fork isolation, repeatedreadsno mutation | Loaded extension buffers; capture all requested fields and metadata |
| N15 | Positive-only legacy requests retain capability/default behavior and expected financial/carry outcomes; missing feature fails clearly | Existing actual public regressions on the exact new wheel |
| N16 | Output schema/error/depth unknowns remainHELD for actual source;61fills+release vs62+release obligation reported, no capraise/depth trimming | Do not count synthetic codec PASS as a real-source output certificate or observed run |

For new synthetic tests, register the concrete scenario/retention parameterization
and a hard account/session invocation cap<=64 before launch. This cap is for the
new bounded controls only; the separately registered legacy regression suite
must measure/report its own invocations or explicitly state that count was not
instrumented. Every attempted call and failed setup consumes its registered
budget. Counts are not inflated by loops, multiple getters or reused assertions.
If these rows need more calls, stop for revised admission; no silent budget reuse.

Use existing actual public financial/carry/order/package facade and native
session controls. No new endpoint, matching simulator, FX cross law or ledger.
Input IDs/clocks/causes and opening state must be frozen before native outcomes.
Where an existing class cannot expose a required observation, retain the row
BLOCKED/NOT_RUN and report the exact missing interface; do not fake a trace.

## Compatibility Regression

Reuse existing synthetic financial/account/carry/product/risk/order/liquidity/
algorithm/package/family/funding-clock suites on the new wheel. Keep known
carry round-trip cash99200counts/NAV992.0, fees200/200/210/210 and funding+20;
financed98800/98760, zero-funding basis99180. Premium risk-price/fee cases keep
their existing accepted/rejected boundaries. No amendment of these expected
amounts to make new FX tests pass. Focused cases overlapping a broad suite are
reported as overlap, not summed as extra independent coverage.

New fixture/harness repairs may be proposed after a failure, but a production
correctness change, scientific change or relaxed expectation needs owner scope
approval. Keep every failed/partial packet, command intent and charged time.

## Acceptance Is Local And Bounded

Require exact source/build/RECORD/loaded-origin chain, all named rows either
PASS with direct witness or explicitly BLOCKED (BLOCKED cannot yield whole FX
qualificationPASS), no silent skips, unchanged old economics and host cleanup.
No market pilot, observed integration, queue/impact calibration, manylinux fleet,
CPython3.11/3.13matrix, public-PyPI consumer or phase/release certification follows.
Six source cases remainHELD independently of this local qualification plan.
