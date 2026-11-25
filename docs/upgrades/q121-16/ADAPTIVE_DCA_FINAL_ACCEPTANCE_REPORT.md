# Actual-fill DCA: current source and exact installed qualification

25 November2026UTC. **NAMED_SCOPE_COMPLETE / SIX_BROAD_WORKSTREAMS_OPEN**.
This completes the resumed test/artifact gates of the earlier
[resource-stop checkpoint](ADAPTIVE_DCA_PROGRESS.md), under the
[final admission](ADAPTIVE_DCA_FINAL_ACCEPTANCE_ADMISSION.md).
[Structured result](adaptive_dca_final_result.json) and the required
`adaptive-dca-final-01/closure/final-validation.json` bind the final scope.
All six broader execution workstreams and whole16.7/16.8 remain **OPEN**.
No CI/release/push/default promotion, optimizer or private-strategy replay.

## Qualified behavior

Explicit `DcaGridSpec(cycle_policy="actual_fill_vwap_v1", ...)` uses the existing
Python V4 account/matcher with a predeclared full-quantity ladder. Each accepted
base/safety entry updates the actual executed-price VWAP, protective quantity
and percentage TP/SL before the next matching frontier. Fees remain separately
posted costs. A refused safety fill does not change the basis. Exit-to-flat
retires the group and cancels pending safety orders before they can reopen it.
Exclusive symbol ownership rejects foreign entries/reductions and external
cancel/amend/replace changes that would remove protection.

Literal examples checked from original fills and current installed returns:

- Long1@100+1@99: basis99.5, TP102.485, exit quantity2.
- Short1@100+1@101: basis100.5, TP97.485, exit quantity2.
- Long1@100+1@99+2@98: basis98.75, TP101.7125, exit quantity4.
- Capital150/leverage1: refused safety leaves only1@100 and TP1@103; NAV153.
- Slippage, multiplier2 and fees use actual executed prices; costs are deducted
  once, independently of the gross VWAP anchor. Both directions/path orders,
  stops, zero/two safeties, open inventory, conflicts, sequential cycles and
  future suffix changes are included.

This is an opt-in modeled OHLC/OLHC scenario. Full eligible fills, predeclared
ladder and exclusive-symbol ownership define its scope. General adaptive
strategies/partial liquidity, simultaneous per-strategy lots, Rust/Nautilus
cycles and a target-plus-conditional portfolio adapter remain unimplemented.
V2/V3 and legacy DCA retain their documented unsafe sequencing assumptions.

## Final regression and cold accounting/outcome checks

- **1,090 current source tests**, architecture, and **431 pure tests per exact
  installed target** pass without skipped/error nodes. Native899/340 historical
  units retain their own scope; no native suite/build was rerun.
- The30 saved source returns are cold reused.26 audit returns have complete
  fill/basis/realized-unrealized PnL/fee/margin/episode facts;4 score returns
  check every retained position/NAV mark and actual counters, and explicitly
  keep closed outcomes unavailable. The earlier broad wording about all30
  fill ledgers is narrowed to this actual retention support.
- Exactly9 registered new public calls per wheel/sdist-wheel target complete;
  each saves its full return before assertions and passes full cold readback.
  Totals: **48 complete returns**,42 audit/6 score,109 retained audited fill
  facts,192 position/NAV marks and1,821 literal accounting assertions. Those
  assertions are separate from pytest-node counts.
- No original completed account is replayed. Prior32 invocations include two
  incomplete failures; with18 new installed calls the total is50/64 cap.
  One earlier incomplete account regeneration and its unrecovered partial facts
  remain explicit. All failed oracle/supervision/resource attempts remain.
- Additional current-source cold readback covers all124 completed original
  public invocations from the previous outcome/accounting source and installed
  populations:66 financial invocations/63 logical financial groups plus58 bar
  returns,136 bar fills/204 marks. Original two failed invocations remain FAIL.
  Nonzero funding/credits, native balances/lots/realized counts, revised-fill
  lineage, carry closure scope, pending debt/claims/orders and once-only action
  costs agree with their literal saved oracles and current official reductions.
- Each new exact installed reader also rechecks the original source population
  (22 financial invocations/21 groups and40 bar returns). All42 previous DCA
  cycle/portfolio returns pass current-source rational readback, and seven
  corresponding old returns pass at each actual installed origin. These are
  reductions of saved factual inputs, with0 new account/JIT/native executions.
  Old fills do not become a new matcher or venue certificate.

The constructor-only source join proves the final Real-to-Python-float
normalization is the only package change since the30 source accounts; all
their percentages were already Python floats. Current installed calls use the
final constructor. Neither equity statistics nor profitable bars replace
closed-episode/action authority; pending and unavailable outcomes remain so.

## Artifacts, invalidation and current use

Core1.2.1 wheel and the one sdist-derived wheel have identical SHA-256:
`3edfeec40d164a9e15f07afe06e249b81563568226579890daf7f51336f92744`.
Sdist SHA-256:
`4676b5072ac7b828446f57d3f15d98febbe0c4dac04d0f825280318d9d31e05c`.
Unchanged native0.4.4 wheel:
`496e22f3589a4e3d0fc9c940a10443b303b4885ee3f8d6da156295d4e9261fa9`;
loaded ELF:
`86ed2710ac65ccd7384db199e7c14809b839c4776d0a00c15f796c635a136a0f`.

The668-member source inventory has8 changed/2 added/658 unchanged members
against the previous cycle artifact. Exact source/sdist/RECORD/privacy and
whole target-member checks pass; loaded core/native origins are the isolated
targets. Older artifacts remain historical and do not acquire this new option.
The new pair is locally qualified for the named option and current pure/cold
scope; it is not blanket requalification of every old full-study consumer.
After cleanup, retired installed targets require fresh exact staging to rerun.

## Remaining disposition

| Broad workstream | Disposition |
|---|---|
| V2/V3 and legacy DCA | OPEN; warning/refusal/migration guidance does not repair frozen unordered numerics. |
| Rust/Nautilus cycle | OPEN; new policy explicitly refuses, no native build/ABI change. |
| Adaptive DCA | OPEN for general adaptive/partial-liquidity behavior; the named actual-fill/full-quantity Python V4 option above is qualified. |
| Strategy inventory | OPEN; exclusive-symbol refusal is not concurrent strategy lot/PnL segregation. |
| Portfolio target plus TP/limit | OPEN; target endpoint remains close-target only. |
| Wider final acceptance | OPEN; general continuity/composition/ownership/cost clauses and remaining16.7/16.8 obligations remain. |

181 selected/3 accepted limits/126 OPEN,16.6 scoped closed andR05 numerical
INCONCLUSIVE remain unchanged. Arbitrage/orderbook/other FFI work stays deferred.
The final host two-read cleanup/custody and scoped local commit are required
before this named lane exits. Cleanup recovers resources without changing any
financial or original failed result.

## Final custody and scratch retirement

Both full protected SHA reads PASS: 366,688 files /
11,664,311,667 bytes per read. Host PID/FD/maps checks
cover 152/155 processes with no busy
owner. Removed 4,512 exact reproducible scratch entries;
0 symlinks were unlinked without following.
Both registered roots are absent; exact artifacts, all original/new returns,
source, FAILs, logs and offline dependencies remain. Cleaned installed targets
require fresh exact staging before a future rerun.

Available bytes 10169569280 -> 10244108288;
observed scratch recovery 74539008 B is separate
from the earlier3.180GiB host recovery and later receipt writes. Cleanup
312.823s, peak current-image RSS319782912B.
The source/runtime/build cumulative budgets and5GiB reserve remain satisfied.

Cleanup receipt SHA-256: `7fd7c7e9591d909befe9107db1ff8af23dfc65c662ff4b783ab72c8516af9160`. The final-validation
terminal binds this report, public result, publication delta and exact artifacts.
The subsequent post-commit receipt supplies the actual local commit ID; no
self-referential commit hash or remote release is claimed.
