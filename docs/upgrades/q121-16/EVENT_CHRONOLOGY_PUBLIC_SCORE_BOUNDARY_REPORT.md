# Chronological Public Scalar Boundary And Prepared Consumer

19 November 2026 UTC. Baseline `be0ddc0`.
**TYPED_PUBLIC_SCALAR_AND_PREPARED_CONSUMER_QUALIFIED / FULL_PUBLIC_WFO_OPEN**.
[Admission](EVENT_CHRONOLOGY_PUBLIC_SCORE_BOUNDARY_ADMISSION.md),
[machine evidence](event_chronology_public_score_boundary_result.json),
[approved plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3).

## What Is Now Connected

The existing native chronological template accepts keyword-only
`public_score_trading_days=None`. Disabled behavior keeps the previous financial
template identity, no-policy request identity and output keys. An explicit
positive integer prepares the shared public scalar plan once per template;
local windows derive their own calendar-bound plan. No mutable account, order
or RNG state is cached. The existing bounded template/request tiers are reused.

The versioned capability `native_event_public_scalar_score_v1` and descriptor
make this opt-in discoverable. Older wheels reject it before account creation.
The 38-field optional `public_event_score_v1` sidecar contains eight policy
fields, 21 score fields and nine actual reducer-work fields. It is separate from
the original native MET V2 output; neither is renamed or substituted.

The shared immutable consumer checks the complete admitted policy, clocks,
source/request identities, account projections, support and reducer completion.
Its copy/pickle outputs retain immutable data. `consume_chronological_public_score`
then projects these already-computed facts into the existing
`NativeEventScalarScoreResult`, without another account run or return reduction.
Caller annotations cannot replace its authoritative identities or amounts.

This is the existing prepared boundary and scalar consumer, **not automatic
adoption by the public facade/planner or whole WFO**. Callback/window/runtime
budget integration must still be completed without bypassing their guards.

## Usage At The Prepared Boundary

Given the caller's validated market, economics and compiled command arrays:

```python
from quantbt.backends.native_chronology_prepared_output import consume_chronological_output
from quantbt.backends.native_chronology_public_score import consume_chronological_public_score

template = cache.chronological_template(
    market, **economics_and_opening_clock, public_score_trading_days=365
)
request = cache.chronological_command_request(
    template, **exact_utc_command_arrays, output_profile=0
)
runner = cache.new_runner(request)
try:
    output = runner.execute_typed()
    snapshot = consume_chronological_output(
        output, request, opening_ns=opening_ns, closing_ns=closing_ns,
        n_symbols=len(market.symbols)
    )
    score = consume_chronological_public_score(snapshot)
    metrics = score.full_report(trading_days=365)
finally:
    runner.close()
```

This fragment uses caller-owned inputs, not an independent runnable market-data
example. A 252-day policy requires `full_report(trading_days=252)`; there is no
retained path from which to recompute another annualization convention. Failed
native-output adaptation retains the committed output/request on the exception.

## Actual Qualification

| Gate | Result |
| --- | --- |
| Current Python pure/source tests | 973 PASS: cache279, trace200, prior output42, score cache136, score output316 |
| Current execution library | 128 PASS, full unfiltered roster |
| Current FFI library | 177 PASS, including five new named boundary/export controls |
| Unchanged domain/engine dependency evidence | 61 + 677 = 738 nodes reused after full source/binary/log checks; not rerun |
| Formatting / architecture | PASS; thresholds unchanged |
| Local native artifact | One completed default 0.4.4 wheel; RECORD/origin/handshake PASS |
| Financial controls | 20 invocations, 20 complete retained outputs, 20 cold readbacks |
| Public metric projection | All 20 match the established Python online reducer over saved observations, with explicit `1e-9` absolute / `1e-11` relative comparison tolerance |
| Account/trace preservation | Twelve declared comparisons to saved prior native witnesses, excluding only the intentionally changed request fingerprint and new sidecar |
| Optimizer / study reruns / financial retries | 0 / 0 / 0 |

Native wheel SHA-256:
`9b80c83bf6be3cf2570c902b1f2abeb986c3a6d158afdee11f5a42d28286d5ad`.
These are tiny synthetic financial controls, not market-strategy evidence or
independent OOS. Rust unit tests also execute synthetic transitions; they are
not counted as zero-work merely because no Python account was dispatched.

## Financial Controls And Metric Meaning

Capital1,000; multiplier1; leverage2; maintenance0.005; one-way fee0.0004;
slippage0. Values below round only for display; exact float bits are retained.

| Control | Final Equity | Fee | What It Verifies |
| --- | ---: | ---: | --- |
| Opening exit before later adverse wick, score/audit | 998.48 | 1.52 | Correct opening order priority; same financial fields across retention |
| Solvent long / short opening gap exit | 618.632 / 618.328 | 1.368 / 1.672 | Risk-reducing exit remains valid; not an unconditional exit-first rule |
| Genuine opening MM failure / insolvency | 0 / 0 | 0.76 / 0.76 | Liquidation remains effective |
| Funding before tied close fill | 989.92 | 0.08 | Funding10 retained and attributed; actual final position2 |
| Child after earlier high | 1,020.9156 | 0.0844 | Child cannot use a pre-parent high |
| Compact / audit with zero detail budget | 1,004.918 | 0.082 | Retention does not change accounting or scalar metrics |
| Flat no-loss | 1,000 | 0 | Zero fills, established no-loss ratios and legacy activity count1 |
| Candidate quantity1 /2 | 999.96 /999.92 | 0.04 /0.08 | Shared immutable preparation, independent account/request/reducer |
| Explicit reset after cache clear | 999.96 | 0.04 | Same saved facts; no account/reducer state leakage |
| Local three-bar window | 999.92 | 0.08 | Its own calendar and metric policy, not the full parent tape |
| Two-symbol shared account | 1,009.84 | 0.16 | Four actual fills and two net inventories on one account |

The two-symbol control has a long leg net gain4.918 and a short leg net gain4.922
by independent fill/fee arithmetic. Yet the preserved bar-side long/short hit
rates are both0%, and historical activity count is6, not four fills or two
closed trades. This is concrete evidence that these legacy fields **must not
be presented as closed-trade win rate**. A general realized trade/campaign
ledger and official reporting migration remain P3 obligations, not completed
by relabeling this scalar adapter.

Daily252/365 controls retain identical equity1,004.918 and two daily samples;
Sharpe is11.0453078665 /13.2930300751 as their declared annualization differs.
That is a configuration/parity check, not an adequate performance sample.
The daily liquidation-tail control keeps all four observations, three daily
returns and CAGR-100%. Other fixtures intentionally use10ns intervals to test
exact clocks; their huge annualized Sharpe and zero-duration legacy CAGR are
mathematical controls, not economically interpretable strategy statistics.

## Review, Failures And Resource Exit

Read-only review found a real consumer issue: summing2,097,152 positive flat
drawdowns can put the floating average above its maximum by more than1e-9
percentage points. The initial zero is excluded from that positive-DD mean.
The validator now uses a count-aware accumulation bound, tested against the
independent numerical reproducer and an error beyond the bound. Native metrics,
accounting, fees and their exact same-owner projections are unchanged. The
historical972 pure PASS remain; current973 were run after this fix. Rust and
the completed wheel did not require rebuilding for the Python-only correction.

Retained operational failures: one owner-busy prelaunch before a child started;
one build stopped by the harness's mistaken512MiB source classification. Its
successor used the already approved2GiB build cap. Two producer attempts yielded
one wheel; the original FAIL and all costs remain. A separate certificate adds
the sole wheel hash to the successful raw producer receipt without overwriting
either receipt or counting its producer duration twice.

Only this admission's inactive compiler/staging/test scratch is eligible for
cleanup, after host owner checks and two complete protected-file hash passes.
Exact binaries/wheel, packets, source preimages, logs and FAILs remain retained.
Actual bytes/RSS/cost/custody are in the machine index. No speed claim, final
installed core-pair certificate, full public/WFO/P0--P3/16.7/16.8 completion,
default promotion, CI or release.
