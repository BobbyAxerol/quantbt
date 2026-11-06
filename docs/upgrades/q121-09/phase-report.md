# Q121-09 Liquidity And Execution Report

## Disposition

**PHASE_REVIEW_READY / LOCAL_SCOPED_PASS**,2026-11-06 Asia/Saigon.
Approved sequence07 ->08 ->09 is complete in each registered local scope.
No10+, push, CI, merge, tag, version activation, installed consumer or publication
was performed. Source implementation is committed at `90a58b5`; the generated
`phase-report.json` binds exact current inputs, receipts, artifact and cleanup.

| Evidence Axis | Current Conclusion |
|---|---|
| Contract conformance | PASS for the declared bounded model, existing native money owner and tested public paths |
| Observed data integration | PASS for one small public Binance spot ETHUSDT taker-book slice |
| Empirical model calibration | NOT_CERTIFIED for live priority, queue, impact or latency; additional impact remains off |
| Promotion | No legacy/default change or downstream package/parent/installed/release certification |

Preflight/source inventories and pre-cleanup headers remain historical
checkpoints. Their pending-cleanup markers do not override this terminal
report or the [actual cleanup receipt](../../maintenance/Q121_09_CLEANUP.md).
No failed receipt has been edited into PASS.

## Architecture And Work Packages

| Work | Actual Implementation / Evidence |
|---|---|
| W01 immutable model/run state | Frozen exact Python records lowered once per run into the existing CarrySession. Native book/queue state and opaque ownership stay run-local. No separate account, Python matcher or per-method prepared cache. |
| W02 observed reconstruction | Versioned snapshot/absolute/delta/trade/gap/bar facts; exact ticks/lots/IDs, sequence bridge, accessible depth and staleness masks. L1 cannot claim extra observed levels. |
| W03 shared replenishment/queue | D/C/A overlay with clipped depletion, duplicate idempotence, explicit new-epoch reset. Displayed depth and print budgets are independently shared once. Conservative external-ahead and own FIFO are a model, not venue truth. |
| W04 bar/synthetic rights | Explicit finite participation, one bar budget across both sides, strictly pre-close order eligibility, close-only source visibility. Deterministic synthetic event tape is not invented OHLC intrabar history. |
| W05 actual financial/cost authority | Multi-level fills enter one native journal at each actual price. Sequential basis/effects, actual role/currency fee minima, staged fee volume, reservations and risk precede atomic commit. No average-price accounting or extra spread/slippage charge. |
| W06 public/size/cost | Static orders and received-only callback route, five actual-slice size scenarios, all retentions, bounded public cost, source/artifact reconciliation and host cleanup. |

New responsibilities stay in focused liquidity, queue, depth-fill, exact FFI and
cold output modules. Public endpoint signatures are stable; optional
`OrderExecutionBundle.liquidity_bundle` requires the new explicit capability.
Old wheels reject it. Do not combine it with legacy opportunities.

## Correctness And Reproductions

- Final Python gate: **1119passed,0skipped**,13.47seconds pytest runtime.
  Includes447Q12109 cold/parser/public cases and672affected prior route cases:
  accounting, carry, products, risk, orders, reactive/R1/sparse and intrabar;
  legacy backend controls run both Python and Rust.
- Final Rust gate: **329passed,0failed,0ignored**:312library tests plus17actual
  order identity/rules/execution/projection/recorded integration cases.
- Three seeded128-event public D/C/A streams independently calculate every
  admitted fill and final displayed/consumed/residual count using integer math.
- Source-only received views and future-suffix mutations exclude future quotes,
  unseen fills/consumption and final bar capacity; two-symbol near-future quotes
  remain unavailable until receipt. Callback failure keeps committed facts and
  discards only unsubmitted intent; a new run has fresh depletion.

Review found real failures in initial private wheel001, then retained their red
receipts: stale amended queues could execute above the new limit; resting limits
could incorrectly become later takers; prints bypassed same-time cancel/expiry
phase ordering; late orders could spend a closed bar; incomplete reset coverage
could poison a valid new epoch. Current wheel002 fixes those paths, plus N+1
order/report generation and operation-ID headroom before financial commit.
Qualified print tokens preserve source priority fences without retaining a full
book snapshot per pending print. Later orders get neither old print volume nor
external-ahead credit. Two same-time prints preserve their individual budgets.

Earlier compilation/type/import failures and test collection-name collision
remain retained. Quote-budget and bar-control fixtures were corrected to their
already frozen admission/eligibility conventions, not to relaxed money gates.

## Exact Economic Oracles

All synthetic quantities below use price/lot/quote quantum1 unless stated.

| Case | Expected And Actual |
|---|---|
| FOK5 against3@100+2@101 | Two real fills; cash19498, base5, NAV19998 at mark100 |
| FOK6 against only5eligible lots | No fills, fee, depletion or remaining reservation; NAV20000 |
| Same two fills, minimum fee1each | Fees total2 separately posted; NAV19996, no extra slippage |
| External ahead5, own FIFO2+3, sell print9 | Own grants2+2, second order still1; no double print funding |
| D10/C6 plus unchanged new snapshot | D10/C6/A4, not newly available10 |
| Quote budget250 at100 |2actual lots, terminal quote dust50, not250contracts |
| Bar volume11, participation333333ppm | Shared capacity3, no future-volume observation or late arrival access |

The existing guide39.2 actual-feedback hedge trace also passes on current
artifact:27BASE-seconds residual and30%primary completion. It does not certify
native spread atomicity, new parent algorithms or live hedging.

## Actual Public Slice

One authorized15-second acquisition produced14.11seconds of captured activity,
297,831raw bytes,134depth messages and209unique trades. Four stale depth messages
were discarded; snapshot200rows plus130admitted absolute updates/3815rows have
a contiguous U/u bridge, epoch1 and ten supported levels per side.
Price tick0.01USDT/ETH and lot0.0001ETH convert exactly, with no rounding.
See [source qualification](observed_mini_slice_qualification.json).

| Pilot | Requested / Filled / Unfilled | Exact Price/Cost Result |
|---|---|---|
| Separate20000USDT cases |100/100/0;1000/1000/0;10000/10000/0lots | All at2241.16USDT/ETH, depth component0 versus that arrival quote |
| Funded depth-boundary control |44655/44655/0lots |44654@2241.16 plus1@2241.17; depth cost0.000001USDT |
| Ten-level exhaustion control |131918/131917/1lots | Exact ten-level fills; depth cost1.294494USDT; no invented tail |

Boundary controls use a separately declared hypothetical100,000,000USDT account
to isolate depth from funding capacity. All native cash/base counts match
independent exact decimal/integer oracles; reporting NAV is checked separately
at binary64 precision. These are five scenarios on the **same slice**, not five
independent market experiments, strategy returns or venue access certification.
The fixture values base inventory at the frozen arrival ask, not midpoint or
liquidation bid. Zero depth cost does not mean spread-free trading. A read-only
[cost reconciliation](observed-cost-components.json) separates spread0.0659585
and depth1.294494USDT for the largest filled size: total shortfall to arrival
midpoint1.3604525USDT. Same decision/arrival benchmark gives modeled delay0;
commission is explicitly0in this fixture and additional impact is off. These
components explain actual prices and are never added as new accounting charges.
Cross-stream book/trade ordering is not guaranteed, so this slice does not
qualify passive causal fills or live queue/impact/latency parameters.
The official [Binance stream contract](https://developers.binance.com/en/docs/catalog/core-trading-spot-trading/api/ws-streams/~)
defines the feed; provider/current-rule and initial-band limits stay explicit.

## Costs And Remaining Limits

Registered full public calls use one numeric thread, one warmup and nine repeats
for18cells: fresh or reused immutable Python request, three sizes of source/order/
depth workload, and score/compact/audit. Retention/freshness changes never alter
financial outcomes; detailed liquidity/queue arrays are absent in score/compact.

| Source Events / Orders / Depth | Score p50 Fresh / Reused | Audit p50 Fresh / Reused |
|---|---|---|
|1/1/1 |0.582/0.398ms |0.617/0.287ms |
|128/1/1 |42.089/41.588ms |59.408/51.358ms |
|128/8/10 |91.287/72.584ms |69.584/70.651ms |

All samples/p95 and visited-work counters are in
`.maturin/q121-09/attempt-001/public-cost-v2.json`. Nine-repeat p95 is descriptive,
not a statistical speed guarantee. Reused Python requests are not universally
faster, and still lower/pack native input per run. State/clock previews clone;
this is bounded correctness-first modeling, not a constant-memory streaming or
maximum-throughput claim. There is no matched full Python L2 comparator here.
Earlier Q12103/08 cost NOT_MET remains tracked for phase13, not silently closed.

No new financial callback reset/replay, stochastic/distributed execution,
additional-impact fit, hidden queue inference, private alpha study or new
WFO/parent/package capability is claimed. Zero known unresolved correctness
defects remain in the declared tested scope; broader cases keep their own gates.

## Source, Artifact And Cleanup

- Exact local CPython3.12 native002 wheel SHA256:
  `d2db3e195c7932e22160524b20e3e872965dcb8eed02db377ee3a0405472d2ec`.
- Loaded extension SHA256:
  `e6f1fd1a530ea4ef3d248ab38689f4e5047daeb41f3783d6f24fda8224406689`.
- Matching native-build/Rust-test source manifest:
  `0da9a012e2ad6b9fe8dac8c0109f0d457f0c12c3e120293d1a493161ff83d6e1`.
- Final public source/test manifest:
  `11963949f34693719847c3448a0552a7ca1dc5b1b2d60148cfac7041d9892d1c`.
- Host cleanup:149PIDs,1101protected hashes, zero mismatch;
 1,088,045,056bytes recovered. Raw downloaded payload/full temporary normalization
  and inactive compiler/JIT/extracted candidates removed. Exact wheels, source,
  failures, hashes, normalized request facts and existing environments remain.

This is source plus exact unpacked local native proof, **not an installed or
public release pair**. Core/native versions were not bumped or published.
No10+ work is authorized automatically. Next owner review is Q121-10.
