# Venue Profile Source Qualification

19 November 2026 UTC. Baseline `8b13929`.
**TRANSLATION_SOURCE_QUALIFIED / FINANCIAL_AND_FULL_P2_P3_OPEN**.
[Admission](VENUE_PROFILE_SOURCE_ADMISSION.md) /
[contract](VENUE_PROFILE_SOURCE_CONTRACT.md) /
[machine index](venue_profile_source_result.json) /
[usage](../../venue_execution_profiles.md) /
[approved plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3).

## Confirmed Gap And New Boundary

Before this increment there were no BinanceUsdMExecutionAdapter or
OKXSwapExecutionAdapter implementations. The historical Q121-10 mapping matrix
correctly retained NOT_CLAIMED. That historical receipt is unchanged.

Two focused immutable adapters now share versioned DTOs and validation. They
reuse InstrumentDefinitionV1, RevisionWindowV1, DecimalQuantumV1, actual original
EndpointConfig/OrderCommand and quantity preflight. No new account, matcher,
ledger, endpoint, network client, native ABI or Rust source change.

| Aspect | Source-Qualified Behavior | Limit |
|---|---|---|
| Rule vintage | Explicit effective/knowledge checks and counterfactual consent | Caller declarations are not authenticated historical venue evidence |
| Units | Explicit base versus contracts, multiplier separate from quantity | Grids/minimums must come from caller's actual product definition |
| Account | Linear positive-price quote-settled net/cross only | Hedge/isolated/inverse reject, not silently simulated |
| Routing | Ordinary and independent conditional payloads stay distinct | No signed/live request or order placement |
| Protection | Stop/TP fields, source and attached split constraints preserved | Trigger is not fill; attached activation/cancel/partial proof remains open |
| Close-All | Quantity/reduceOnly conflict and ownership authorization checked | No guessed dynamic quantity; canonical lowering rejects it |
| Inspection | Canonical detached payloads, complete provenance and stable identities | A fingerprint is identity, not a venue execution certificate |
| Modeled lowering | Exact original config, currency, multiplier, tick/lot/minimums and V4 clock | Unsupported TP/mark/index/post-only/attached meanings reject |

Current official [Binance trade](https://developers.binance.com/en/docs/catalog/core-trading-derivatives-trading-usd-s-m-futures/api/rest-api/trade)
and [OKX order/instrument](https://www.okx.com/docs-v5/en/#order-book-trading-trade-post-place-order)
documents were reviewed. New-Order/New-Algo links redirect to the same Binance
document: three initial opens, two unique documents, no credentials or bulk
download. Retrieval is not an invented historical effective date. The frozen
contract identifies exactly which rules are used and which remain unqualified.

## Meaningful Unit And Boundary Proofs

The runnable example maps equal illustrative one-ETH exposure to different
payload quantities: Binance1.000base units versus OKX10contracts/multiplier0.1.
The multiplier belongs in account notional/PnL, not multiplied into `sz`.
The lowering requires the original execution config and verifies both configured
and instrument multiplier; an unrelated default1is rejected. Settlement currency
must match, with no USD/USDT peg assumption. Lot/minimum controls are explicit;
translation alone does not prove minimum-notional affordability at an execution
price. Fee/risk/funding economics remain with the original financial owner.

Independent review found and a guarded pure diagnostic **actually reproduced**
another unit hazard: step0.1/lots44032maps to decimal4403.2and recovers its count
through float, but the existing shared quantity preflight returns4403.1,
or44031lots. Source/counterexample packets are retained. New lowering now checks
that unchanged helper and **refuses the unstable input**; it does not clip
quantity or claim that global core rounding was fixed. Positive0.3/three-lot
controls distinguish harmless sub-ULP representation from a lost lot. Exact
payload encoding itself still supports counts beyond float precision; unsafe
legacy-float lowering is refused rather than reducing their precision.

Additional negatives cover wrong product/account/units/source vintage,
future-known rules, counterfactual consent, client-ID syntax, exact GTD and late
expired lowering, Close-All scope/conflicting fields, wrong TIF/trigger fields,
split allocation/runner/duplicates/source/type/count, mutable inspection and
tampered payload/route bindings. Source URLs exclude credentials and queries;
1..8bounded references,64KiBUTF-8payload and11attached-record translation bounds
do not increase native/financial/public output caps.

## Qualification And Work

**443 current pure cases PASS**, including the complete runnable example
construction. The first434and intermediate436/441passes remain historical;
reruns are not added to443. Architecture/current links and exact source/custody
checks are indexed. Import and financial-call guards record **zero native
modules, financial entries, accounts, optimizer calls and builds**; JIT is
disabled. Two disjoint source agents stopped before sealing; an independent
read-only reviewer supplied the preflight counterexample, subsequently fixed
at the lowering boundary and covered by exact negative/positive tests.

There was no failing financial invocation or economic outcome in this source
increment. The pre-fix counterexample remains a counterexample, not recast as
accepted execution. Existing tests/accounts/optimizers/native wheels were not
rerun merely to refresh a receipt. All current-source test repetitions and
resource costs are retained separately from distinct proof count.

The index binds all used production/test versions, source/preimage receipts,
original diagnostic, full logs/JUnit, host ownership, two protected hash passes
and exact inactive-scratch cleanup. Source/failed evidence, existing artifacts,
data/alphas/environments/offline dependencies remain. The new Python modules
invalidate the final core wheel/sdist/installed proof in16.8, not Rust inputs.

## Remaining Required Work

Do not treat this as full P2 or financial acceptance. Next admit exact actual
controls for the supported original modeled event route and unit/config
boundaries, then retained-output accounting/ownership checks. No old optimizer
or financial study needs replay for that new adapter proof.

Effective-dated attached activation, partial parent/TP, cancellation/fill races,
recorded-report plus algorithm/package reconciliation, Close-All execution and
other P0/P1/P3/current-route/performance/soak obligations remain required where
not independently proved. Generic modeled OHLC is not a calibrated exchange
queue, price-band/STP system or authenticated live reconnect.16.7/16.8and the
full goal remain OPEN; no CI/push/merge/release/default promotion.
