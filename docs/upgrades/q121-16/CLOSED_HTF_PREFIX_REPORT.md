# Closed HTF Prefix Conformance

23 November 2026 UTC. **Named CAU-03 protocol PASS; Q121-16.8 remains open.**
No account engine, package API, estimator, execution default or native artifact
changed. This is a caller-owned conformance example, not a generic SDK HTF
feature service or a new alpha/economics study.

[Admission](CLOSED_HTF_PREFIX_ADMISSION.md),
[example](../../../examples/q121_closed_htf.py),
[independent tests](../../../tests/htf_q12116/test_closed_htf_feature.py),
[machine index](closed_htf_prefix_result.json),
[phase](../../../upgrade/implement.md#q121-16-8) and
[guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-16).

## What Is Qualified

The strategy receives one immutable closed hourly bar at a time. It normalizes
aware timestamps to UTC and uses pandas resampling, explicitly right-closed,
right-labeled and epoch-UTC anchored. Four hourly closes are required for a
completed4h bin; two consecutive completed bins are required for the feature.
The value is their mean close. Age<=2h is fresh; older is stale. Missing bars
are never interpolated, and a missing completed bin resets consecutive support.
Warmup, stale, readiness, complete counts, clocks and unavailable values are
retained separately on every decision.

| Observed close | Complete/consecutive bins | Feature | Decision status |
|---|---|---:|---|
|04:00 |1/1 |null |Warmup; first completed bin only |
|08:00 |2/2 |104.5 |First ready; create one-unit market command |
|09:00 /10:00 |2/2 |104.5 |Current incomplete4h bin contributes nothing |
|11:00 |2/2 |null |Stale, despite sufficient warmup |
|12:00 baseline |3/3 |108.5 |New completed bin refreshes value |
|13:00 with12:00 missing |2/0 |null |Gap retained, stale and warmup reset |
|16:00 after that gap |3/1 |null |One new consecutive bin is insufficient |
|20:00 after that gap |4/2 |116.5 |Support restored without fabricated bars |

These are the synthetic3November2024 UTC closes101--124. The New York rendering
of the same timestamps includes the two different physical occurrences of01:00
at DST fallback. They are not duplicate UTC observations.

## Four Actual Native Accounts

Each case ran once through `native_event_strategy`, Rust state owner,
single-pass, native-trace audit and explicit classic-V3 next-open. Four account
owners, four fills, zero static-oracle replays, optimizer proposals or fits.

| Case | Actual closes/feature records | Entry and one-way fee | End equity / position |
|---|---:|---|---|
|UTC |24 |09:00 label,108.5; fee0.0434 |20,015.4566 /+1 |
|New York timestamps |24 |Exactly the same physical command/fill/account |20,015.4566 /+1 |
|Suffix after10:00 changed |24 |Earlier entry unchanged |21,015.4566 /+1 |
|Missing12:00 row |23, not24 |Same first eligible entry |20,015.4566 /+1 |

Every equity, position, fee, funding and arithmetic-return observation reconciles
to the original saved result. There is no forced terminal liquidation. With one
unit bought at108.5, zero funding and fee0.0434, ending close124 gives
20,000+(124-108.5)-0.0434. The suffix-control gain is intentionally caused by
adding1,000 to later prices, **not an alpha improvement**.

Timezone conversion preserves complete feature/command/fill/account vectors.
Changing all OHLC after10:00 leaves the full prefix through10:00 unchanged,
including the feature and actual account history; the later12:00 feature changes
from108.5 to358.5. This is not a mutation that had no effect anywhere.

## Execution Phase Evidence

The command is created at08:00 close, emitted for the next bar and filled at
the09:00 label's open108.5. Its public ledger coordinate is8, with exact source
index membership and matching original fill timestamp. Price108.5 differs from
the prior08:00 open107.5,08:00 close108 and09:00 close109.

The retained V3 descriptor declares `next_bar_open` and
`market_next_open_slippage_v1`. The current-source matched executed Rust witness
`session::tests::v3_market_uses_actual_open` also asserts the actual-open pricing
rule and NEXT_OPEN reason; it was reused, not rerun. Together the account
observation, distinct price, source rule and descriptor qualify this finite
bar-contract scheduling claim.

**Instrumentation limit:** the classic public compact-ledger bar is derived
from the retained native fill timestamp. It is not an independently exported
Rust bar array. The canonical trace labels this accounting row `FILL_ACCOUNTING`,
not OPEN. No direct OPEN-phase journal or physical exchange-nanosecond timing
is asserted, and no raw row is relabeled to manufacture one.

## Tests, Raw Joins And Review

- **26 independent pure tests PASS**, with zero SDK/native/Optuna import attempts:
  literal prefix tables, right-boundary membership, leading/incomplete bins,
  age cutoff, gaps/recovery, DST, suffix mutation, rejection before state mutation
  and retained-snapshot immutability.
- **Eight cold negative controls PASS:** incomplete-bin value, stale flag,
  pre-warmup command, same-close fill price, duplicate fee, changed future-prefix
  feature, wrong public bar and wrong activation contract are rejected.
- Four original full result graphs are joined back to projected account vectors,
  source closes/index, arithmetic returns, all feature dataclasses and caller
  state, created/emitted commands, actual fills and route counters. Hashing a
  packet alone was not treated as proof of projection correctness.
- Independent review found no feature-logic defect. Its two evidence warnings
  were retained: raw-to-view correspondence and phase-proof scope. Cold original
  graph joins and the final exact clock/index assertions close the former and
  establish the explicitly limited composed bar-contract proof above. No third
  review or stronger raw-phase claim is implied.
- Architecture, docs anchors, exact wheel RECORDs, origin/current-source checks
  and zero-account identity/preflight PASS. Twenty complete graph capsules
  retain every original public-result field and exposed native fill/event/trace
  metadata. Largest result81,514bytes; native metadata84arrays,57,176byte header,
 9,994array bytes. No overflow, truncated output or audit removal.

The existing core3d7fce69/native315fd984 pair was installed into one fresh target
outside the checkout. Every loaded core module matched current source before
and after each account; the three changed/new APF modules were not loaded.
The example itself is pinned caller code, not a wheel member. This does not
qualify the new APF view or replace its still-required current artifact proof.

## Use And Limits

With the qualified local candidate installed, the repository example can be
used directly without a new execution endpoint:

```python
from examples.q121_closed_htf import (
    ClosedHtfStrategy, example_endpoint, example_frame,
)

strategy = ClosedHtfStrategy()
result = example_endpoint().simulate(
    data=example_frame(), symbols=["X"], strategy=strategy,
)
# strategy.snapshots contains explicit feature support and readiness records.
```

This small fixture deliberately favors readable policy over large-history
performance. It is not a certified general resampler, arbitrary external
indicator/cache, every-backend parity result, observed venue latency model or
replacement for the completed multi-year TA/carry studies. No study was rerun.

Host custody and inactive-target cleanup are required by the machine index.
Exact artifacts, source, packets and prior FAILs are preserved; only the
registered consumer and test scratch may be removed. Scope/budget/deadline are
unchanged. ATM-10 parent-control composition, final requirement/manifest/route
reconciliation, affected APF artifact and handoff remain open. No release action.
