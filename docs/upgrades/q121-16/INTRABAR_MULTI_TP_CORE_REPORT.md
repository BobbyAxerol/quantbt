# Intrabar Multi-TP Core Qualification

19 November 2026 UTC; baseline `1197c94`. Status:
**RUST_CORE_QUALIFIED / PUBLIC_TRANSPORT_AND_FULL_P0_P1_P3_OPEN**.
Follow the [admission](INTRABAR_MULTI_TP_CORE_ADMISSION.md),
[approved P0--P3 plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3)
and [machine index](intrabar_multi_tp_core_result.json).

## What Changed

The existing `IntrabarRequestV1`/`IntrabarStateV1` now accept an explicit
`with_multi_tp(plan)` configuration. Shared exact tick/lot specifications resolve
from actual admitted entry price/quantity. A campaign freezes those targets and
quotas, preserves independent targets and a runner, and posts all fills, fees,
funding and marks through the existing account owner. There is no second PnL
ledger or per-bar Python callback.

This is a full-eligible next-open market-entry, single-campaign, gross-cross/
netting profile on explicitly modeled OHLC/OLHC paths. It does not certify
partial-liquidity matching or exchange attached-order behavior. Default `None`
keeps the existing scalar-TP path and fingerprint calculation. Runtime control
coverage, rather than a blanket byte-equivalence claim, defines this result.

## Independent Financial Controls

Capital is 1,000 unless specified; levels and quantities are fixture contracts,
not alpha performance. Final equity alone is insufficient: controls also inspect
ordered fills, quantities, campaign/target provenance, fees, funding, residual,
turnover, maintenance and explicit liquidation adjustments.

| Control | Expected And Observed |
|---|---|
| Long 10 at 100; four 2-unit TP at 110/120/130/140; runner 2 at stop 90 | Target-first equity **1,180**; turnover 2,180; six fills. TP1 does not cancel later targets or runner. |
| Mirrored short, TP 90/80/70/60 and runner stop 110 | Equity **1,180**; turnover 1,820; six fills. |
| Same candles, adverse-first path | Full-position stop, equity **900**; no later TP fills. Ambiguity is still disclosed. |
| One-way fee 0.0004 | Long **1,179.128**, short **1,179.272**, using actual turnover. |
| Requested quantity 7.9, lot step 1, four 20% targets | Actual entry 7; one lot per target and runner 3; equity **1,070**. Entry 1 gives zero-floor targets and runner 1, equity **990**. |
| Quantity/tick step 0.5, requested 7.9 | Actual 7.5 = 15 lots; target quotas 3 lots each; equity **1,135**. |
| Contract multiplier 10, leverage 20, fee 0.0004 | Equity **2,791.28**, fees **8.72**, turnover **21,800**. Prices are not divided by multiplier. |
| Entry slippage 1% | Actual entry 101; relative distance targets resolve to 111/121/131/141, not signal/open anchors; residual equity **1,198**. |
| Carried target 110, next open 125, all quantity exits | Conservative limit equity **1,100**; explicit opening-improvement policy **1,250**. No double-counted gap mark. |
| Close funding after TP1, rate 1% | Actual residual 8 is charged **8**, not 10; equity **1,012**, position 8. |
| Open funding and pending technical exit | Charge carried quantity before exit; a new entry at that boundary is not charged retroactively. Funding **10**, equity **990**. |
| Funding makes opening equity 2.5 with maintenance 9.5 | Liquidation precedes ordinary exit; funding **997.5**, explicit zero-equity adjustment **-2.5**. |
| Leverage 20, quantity 190, maintenance 5%, adverse-first | First risk crossing **99.72299168975** precedes SL 90. Tick-1 market sell is **99**; post-fill equity **810**, explicit adjustment **-810**, final zero. |
| Same leveraged candle, favorable-first | Targets reduce exposure before the adverse wick; equity **4,420**, no liquidation. |
| Solvent long 19, exit open 80, later low 40, fee 0.0004 | Technical exit equity **618.632**, not liquidation from a later wick. |
| True opening maintenance breach or insolvency | Still liquidates before ordinary exit, including negative equity with maintenance ratio zero. |
| Capital 1,000, leverage 1, requested 10 at 100, fee 0.0004 | New profile rejects before fill because post-fee equity cannot cover IM; equity **1,000**, zero fee. Quantity 9 is admitted, equity **999.64**. |

Additional controls cover cross-bar ladders; unsorted/equal-price stable target
ordering; frozen open-campaign levels despite changed future plan rows;
technical/reversal/final closes on actual residual; distinct campaign IDs;
below-minimum whole-residual risk exits; unsupported/infeasible inputs;
exact float-grid bridge checks; repeat runs, work observation and retention.

## Test Scope And Reuse

- **88 fresh Rust execution-crate tests PASS**, including **21 new multi-TP
  named tests** and all 67 existing regressions; zero failed/ignored/filtered.
  Named functions contain the registered symmetric and boundary controls;
  their internal executions are not counted as separate public accounts.
- The previous **305 Python**, **616 engine** and **48 domain** test witnesses
  were dependency-revalidated by exact source/corpus/binary hashes, not rerun
  and not added to the fresh test count.
- Scoped formatting, architecture, exact compiler binary/roster and result
  verification PASS. Compilation/testing was offline, one numeric worker/thread.
  Guarded commands total **20.230508259 seconds**; sampled peak owned RSS
  **894,758,912 bytes**. These are scoped command measurements, not a speedup
  or complete task-time claim.
- Zero external Python financial/session calls, optimizer calls, wheel producers,
  network/CI/release. Rust library tests do execute synthetic financial state
  transitions. They are not installed/public endpoint proof.
- One prelaunch shell failure (`python` missing from PATH) is retained; no Python
  or compiler work occurred in that attempt. The registered `.venv/bin/python`
  was then used. No library failure or financial retry occurred.

## Remaining Obligations

P0 still owns legacy/default initial-margin-after-fee alignment: the frozen
specialized path currently admits the 10-unit boundary with equity 999.6 and IM
1,000. Its preservation here is compatibility evidence, not correctness approval
or a waiver. Python/Numba/Rust/default migration must be resolved consistently.

P1 still requires versioned public request/FFI/result transport, output/error
custody and bounds, capability rejection on old wheels, Python/Numba coverage
where the same contract is advertised, and generic partial/cancel/child profiles.
Static OHLC targets cannot manufacture an otherwise unreachable closing-only
first-touch witness; modeled path limits remain explicit.

P2 venue profiles and P3 causality/backend/Mode4/5/holdout policy continuity,
closed-campaign outcomes/win rate, performance and affected installed artifacts
remain required. No new endpoint/default, full P1, full phase or release PASS is
claimed. Exact inactive compiler scratch cleanup and protected evidence custody
are indexed in the machine result; exercised binary, inputs, logs and failures
remain retained.
