# DCA cycle retirement and portfolio allocation review

25 November2026UTC, local successor after `dd4b681`. Named source/installed controls
qualify the changes below. The general portfolio extension and whole16.7/16.8
remain OPEN; no CI/release/default backend promotion.

## Implemented and checked

| Finding | Current behavior and evidence scope |
|---|---|
| Static DCA could TP, then safety-fill and reopen without protection | Opt-in `cancel_pending_on_exit_v1` on explicit Python V4 closes its symbol/group when an actual reduce-only exit makes inventory flat. Pending members cancel before another match; future placements refuse. Default `static_legacy` retains the old limitation. |
| DCA compiler could use the entry bar's close for orders effective at open | New policy requires an explicit predeclared reference and quantities. Missing reference and notional sizing refuse; a literal compiler test changes the closing price without changing declared ladder prices. Caller owns the reference's actual availability. |
| Base could fail while independent safety orders remained eligible | New safety/exit commands wait for an actual base fill. Both-side margin-refusal controls have no fills/inventory. |
| Replacing into a retired group could cancel the old target before refusal | New early REPLACE guard refuses before target mutation. Actual control preserves the old other-group limit, which subsequently fills95; finalNAV10008. |
| Non-equity `beta_neutral` retained half a one-pole beta exposure | Four independent pure red cases reproduce it. `beta_neutral_two_sided_v2` goes flat unless both beta poles exist, matching the existing equity-sizing rule. With both poles, zero-beta legs are retained consistently; nonzero two-sided scaling is unchanged. Real Numba accounts verify requested/accepted units, beta exposure, turnover and NAV. |

This adds order-lifetime policy to the existing account/matcher, not another
financial engine. Typed `OrderCommand.close_group_on_flat_fill` participates in
request identity and audit provenance. Native compilers refuse the unsupported
field. Static requests refuse unsupported backend/clock combinations before
account construction; callback commands refuse before unsupported submission.
Partial reductions keep the group open. Other symbols/groups remain independent.

For base1at100,safety1at99,TP103,O100/H104/L98/C100, protected OHLC fills
base100 then TP1at103 and ends flat, PnL+3. Protected OLHC fills base100,safety99,
TP2at103 and ends flat, PnL+7. These are modeled full-quantity path scenarios,
before fees at multiplier1. Percentage TP remains anchored to the full planned
ladder, not actual fill VWAP.

## Actual qualification

| Gate | Result |
|---|---|
| Current source |1058 distinct tests and architecture PASS; no skipped tests in that roster |
| Each exact outside-checkout target |399 pure tests and7actual accounts PASS, whole RECORD/core/ELF origins checked |
| Public accounts |28source+7wheel+7sdist-wheel=42complete original returns;36conditional/6portfolio |
| Conditional fills |94actual reported fill-counter events,72retained fills individually checked; score has no invented ledger |
| Account paths |168four-bar equity/position rows checked, including independent signed-cash NAV algebra, fees, basis, realized/unrealized PnL, margin and actual episode authority where retained |
| Real Numba |Four source and one per target execute the compiled portfolio kernel; signatures retained |
| Cold readback |All42original packets read without financial execution; audit committed-fill facts and closed outcomes checked independently; score/portfolio missing outcome sources remain unavailable |
| Native |Unchanged wheel/ELF and Rust sources; zero new native builds or native unit runs |

Controls cover both sides/paths, TP/safety order, SL, base rejection, fees/
slippage/multiplier2, future suffix mutation, retention, symbol permutations,
same-group/different-symbol and different-group/same-symbol isolation, partial
reduction and rejected replacement. Pure allocation tests include causal rolling
volatility, literal allocation modes and the zero-beta leg. This is not all-mode,
all-product, live-venue or real private-strategy acceptance.

The first23conditional accounts preceded the narrow early-REPLACE guard. Their
tapes contain no REPLACE; removing precisely that guard restores the entire
previous matching-module AST. Their raw returns are reused and cold checked.
The beta transform is not executed on DCA routes. No completed account was
replayed for a newer receipt. Both installed targets run the final exact source.

## Artifacts, work and limitations

Core1.2.1wheel and sdist-derived wheel SHA256:
`cb0f14b257fcd53dc4128abc427cac170087c8ef1022b87c64f6f28bac69d356`.
Sdist: `5dc9874fcf41133ca2170212e2c9416672595ed80b9693a7a8e5bd8d4f12e1e0`.
Native0.4.4wheel remains
`496e22f3589a4e3d0fc9c940a10443b303b4885ee3f8d6da156295d4e9261fa9`;
ELF `86ed2710ac65ccd7384db199e7c14809b839c4776d0a00c15f796c635a136a0f`.
666package Python members:11changed,2added,653unchanged relative to the parent.
One offline core producer plus one wheel-only sdist rebuild; no dependencies,
network, Rust source/ABI or production activation changed.

Eight guarded FAILs remain. They include the two red gates, preflight/pytest/
launcher errors and two constructor-profile failures after valid financial
prefixes. Nineteen completed prefix accounts are retained/reused; the two failed
constructors precede simulate/account. A missing-import publication error ran
no publication or numerical work and is also retained. No unexpected financial amount became
PASS through retry. Four rejected atomic manual patches and the runner-cap
diagnostic/enforcement correction are recorded in private operational errata.
All original command outputs, errors and resource debits remain.
Four prior harness versions are recovered exactly against their original entry
digests; original filesystem/stat metadata is not recovered. Genuine numeric
source/docs before-images and the before-REPLACE module remain retained.

Remaining boundaries:

- V2/V3 and legacy DCA still use unordered candle extrema; migrate explicitly
  for chronological experiments. `static_legacy` can still reopen after exit.
- New cycle retirement is Python V4 only, with full eligible quantities and
  one net symbol position. Adaptive DCA, actual-VWAP TP resizing, partial-liquidity
  protection, native group closure and campaign inventory segregation are OPEN.
- `portfolio()` remains a close-target account without TP/limit matching.
  Allocation neutrality before constraints does not guarantee accepted neutrality
  after quantity/tradability/margin filters. No exact-neutrality claim is added.
- The general target-plus-conditional adapter, schedules/re-entry/campaign
  ownership and wider WFO/product/async continuity need their own implementation
  and gates. Missing original market snapshots and observed liquidity remain
  missing; no real-strategy replay or exchange-calibration claim.

See the [public execution/migration example](../../conditional_execution.md),
[general portfolio upgrade contract](../../portfolio_execution_upgrade.md),
[cycle admission](DCA_CYCLE_PORTFOLIO_ADMISSION.md),
[beta repair admission](PORTFOLIO_BETA_REPAIR_ADMISSION.md) and
[structured evidence](dca_cycle_portfolio_result.json).

Private lane `.maturin/q121-16-8/attempt-002/dca-cycle-portfolio-01` retains
requests, original returns, cold checks, source joins, producer and commands.
Required exit terminal is its `closure/final-validation.json`, binding
`closure/custody.json` and `protected-delta.json`. Two full inherited SHA reads
around exact host-reviewed scratch deletion must PASS before commit. This
earlier sealed report does not substitute for that terminal. Register181/3/126,
16.6closed and R05numericalINCONCLUSIVE remain unchanged.
