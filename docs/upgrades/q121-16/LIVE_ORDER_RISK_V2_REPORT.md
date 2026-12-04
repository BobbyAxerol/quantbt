# Live risk prices and owned protective handoff

28 November 2026 UTC. Source and installed tests and exact scratch cleanup are
complete. The full inherited custody gate and the full requested program remain OPEN.
[Admission](LIVE_ORDER_RISK_V2_ADMISSION.md), [result](live_order_risk_v2_result.json),
[requirements](GENERAL_COMPLETION_REQUIREMENTS.md), [risk ADR](../../adr/ADR-Q121-034-live-risk-composition.md)
and [handoff ADR](../../adr/ADR-Q121-035-owned-protection-handoff.md).

## Implemented behavior

The existing native financial owner now accepts explicit
`OrderRiskObservationPlanV2` (`committed_carry_prices_v2`) with modeled ordinary,
depth, package and algorithm execution, gross policies, obligations and absolute
horizons. The source retains economic/available/received knowledge, revision and
both source/policy age limits. Client package prices come from received original
source observations, never an advanced physical frame. Policy age budgets and
horizons remain immutable. V1retains its scope/setup identity and refusals.

A separate V2setup ID and directed initialization dependencies avoid the previous
risk/package ID collision and risk/liquidity/algorithm cycles. The V2setup price
copy binds `as_of` to `started_at`; extending the reporting horizon no longer
changes an old setup event. Old prototype17bV2checkpoints retain their original
producer semantics and are not rewritten into17c. New clean roots restore and
extend4to20 in a fresh process with full1MiBcaller bytes and suffix work0at restore.
The root already contains the declared future tape; this is a bounded horizon
continuation certificate, not general previously unseen input admission.

`AlgorithmBracketV2` (`bracket_handoff_v2`) cancels only its owned potentially
crossing entry and waits for actor-known terminal state before placing an exit.
Late entry fills change the protected quantity. Noncrossing limits can remain
working. STP, matching, monetary arithmetic and old serialized enum prefixes stay
unchanged. This algorithm version is separate from legacy OHLCVexecution V2/V3.
No existing default is promoted.

## Actual TP/stop evidence

The original parallel bracket retained cash19700/BASE3/NAV20030 after its TP was
cancelled by `STP_CANCEL_TAKER`. It has no TP fill and remains a failed positive
scenario. Native STP correctly prevented self trading; the protection controller
needed an explicit handoff. The original bytes/binary and failed command remain.

| Static profile | Cancel request/effect/known | Exit | Ending cash/inventory |
|---|---|---|---|
| Client long spot or long/short linear TP | 7/10/12 | 4eligible units at13 | 20040/flat |
| Native explicit ACK long spot or long/short linear TP | 5/8/8 | 4eligible units at8 | 20040/flat |
| Client or native explicit ACK stop | same corresponding clocks | long80 / short120 | 19920/flat |
| Native local spot TP/stop | local5/5/5 | 3units at8 | 20030 /19940, flat |
| Client spot TP, no post-ACK liquidity | 7/10/12 | no exit fill | 19600/BASE4; NAV20040 |

Each4-unit control enters3@100/t3 plus1@100/t7 during cancellation. The derivative
controls also retain a prior profit extreme in an active policy, superseded by
current100before entry. Realized PnL is40or−80 in native cash; marking a position
never substitutes for an exit. Parent demand10still has a cancelled remainder;
closing its eligible inventory does not certify full mandate quantity completion.
Native local actions retain their existing immediate venue model; profile client
transport latency is not native venue delay. Native async uses declared business
responses with explicit effect and receipt clocks.

## Accounting, liquidity and costs

Distinct physical isolated accounts and one pooled cross NETTING account produce
their literal outcomes208and212 from funded capital216, including native ALT fees.
They do not establish independent hedge slots or general liquidation. Display-FX
NAV300withUSD0cannot fund a USDbuy. Underfunded original isolated closes are
explicitly refused; positions[2,−2]/NAV204remain, with one missing original Python
metadata packet. That missing packet is not reconstructed.

A resting limit needs qualified passive prints. The BBOlimit baseline fills3and
retains2unfilled despite a later snapshot; new market depth fills3+2, and a
qualified sell print4uses external queue2before granting own2. GTCfee reserve
remains a real reserved bucket. The clean limit continuation endsUSD106available
+1reserved/ALT10/flat/NAV137, with an entry still pending. Its extra proposed lot
is refused by the existing completion envelope; flat inventory is not a closed
action. The bounded market continuation actually rejects its eligible residual
after FX0.1, releases reserve, then admits a later lot at FX3. Funding uses actual
2lots rather than requested99, and the final cash125/ALT20/NAV185includes3fees
and2funding. The financed package independently checks borrow100, interest7,
funding credit2, repayment and zero terminal debt.

Wrong original oracles for native clocks, passive eligibility, reserve buckets
and market risk bounds remain FAIL. Separate cold readers qualify only actual
declared contracts. Locked bid/ask future tapes are refused; their failed roots
and two missing terminal financial returns remain. One saved error counter shows
one new suffix fill; the older failed append has no post-error work capture and
is not assigned an invented0. No successful source account is replayed to repair
capture, readers, oracle or packaging.

## Current local artifacts and checks

753package inputs/750Python/3resources;544native inputs. Source, exact wheel and
wheel rebuilt from sdist each pass3,163strict-pure tests. Final Rust executes
37policy and11observation tests; unit fixture work is separate from public work.
31main financial roles per target yield93main native returns, plus2retained
counterexample returns. Actual public work:97owner constructions/8restore
publications/101physical account instances;199known new original fills. Two
failed restore lifetimes have no terminal native book and remain outside completed
book claims. Scoped source proofs retain exact matcher/account arithmetic and
old policy/action enum prefixes.

Cold readers reconcile all7cash buckets and every retained cash/position posting:
909cash/126position links in93main books.
An independent Decimal oracle checks all95actual returns:204retained fill-to-money
clock links,128linear position fills,76spot legs,48realizing-fill PnL calculations,
flat native fee schedules, funding quantities/rates and debt/interest legs.
Retained prefix links are not counted as fresh executions. Current installed
readers also check51historical books and153native checkpoint views:9stream
outcome reports remain byte-exact;18package reports obey the previously qualified
V5migration with unavailable open net PnL and versioned provenance.

Core wheel/sdist-wheel: `3765a4892c24e8e924de8935951b2dcba65a55ddee4f4e73a7125ae7cf41a346`.
Sdist: `0f50196e38f5930109d02db28482a42d3735b1eaea8bbe9d8f82bc1a9ae28d04`.
Native17c wheel: `0ea9c41b20c25c32efd1b733a4dfcf643db020aaca2970de7f873be09be7ae68`.
Native ELF: `4a5f088fc80af81d10adcd6dd81b31206035576a612fc90bf8b8a10562115ffe`.
Local CPython3.12/linux dev candidate, no CI/release/push/default promotion.
All3native archives, the first17bfailed extraction and every failed receipt remain.

## Remaining scope and resources

General carry-in/corrected-fill/funding/product lineage, shared-owner actions,
independent strategy hedge/cross margin, general liquidation, actual-fill/trailing
and adaptive handoff, arbitrary async/FX/product/liquidity and durable compositions
remain OPEN. V2gross price observations do not implement those capabilities.
Python V4/V5static linear certificates, frozen legacy reproduction, ordinary
close-target portfolio, opt-in Nautilus owned stop and declared OHLC/OLHCremain.
Main arbitrage/orderbook/FFI work is held.

Budgets remain256MiBretained/2GiBscratch/5GiBreserve, one worker. Exact usable
successor/ELF/financial proofs and host PID/FD/maps allowed retirement of only the
native17and17bextractions; observed free changes47620096and47648768bytes. Their
archives and all financial evidence remain. One helper's stale stdout label is
explicitly clarified by the receipt's actual roots; it does not alter custody.
Exact inactive scratch cleanup increased available space by 360,779,776 bytes. After
cleanup the second complete comparison records 15,988 missing paths and
3 changed files. These are inherited owner or VS Code paths. All available
financial evidence, production files and exact archives passed both comparisons.
The source and both current installed routes import the exact native17c ELF.
See the private `live-order-risk-34/exit-custody.json` for the terminal join.
