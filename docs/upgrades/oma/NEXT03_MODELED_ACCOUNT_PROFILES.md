# NEXT-03 modeled account profiles

The execution clocks, account models and acceptance oracles are frozen in the next-release qualification plan. The examples below use synthetic sources and the existing public endpoint owners. [Qualification plan](../../../upgrade/QUANTBT_NEXT_RELEASE_QUALIFICATION_PLAN_VI.md#next-00-issue-exits)

## Receipt units and perpetual hedging

Use `QuantBTEndpoint.arbitrage("receipt_debt_hedge", family_spec, backend="rust", accounting_backend="native_currency_v1")` with an explicit `FamilyExecutionSpec`. Bind receipt spot and linear hedge instruments to the native account and declare the receipt growth convention in `CarryBundle`. A unit rebase uses the raw price basis and posts its unit increment once. A share-ratio or distribution source has its own entitlement, recognition and settlement terms. The historical `HedgePolicy.freeze_on_entry=True` policy specifies fixed entry units.

A `PackagePlan` with `policy="hedge_after_primary"` and `locus="native"` evaluates the configured `PackageHedge` on native balances and positions. In the 10-receipt, short-10 control, an effective unit rebase adds one receipt and leaves one unit of residual delta until an executable hedge fill occurs. A short fill of one or one-half unit leaves zero or one-half unit of residual delta respectively. Fill fees are assessed on the booked quantity, and a restored owner continues from the same carry event and actual hedge inventory. [Receipt fixture](../../../tests/families_q12112/test_next03_issue71_receipt.py) · [Package hedge examples](../../../tests/packages_q12111/test_public_hedge.py)

## Conditional portfolio chronology

Choose one modeled path and supply verified opening timestamps. `PortfolioConditionalV1` consumes close-observed target positions on the next opening and carries its own protection policy. The legacy close-target portfolio retains its independent adverse-OHLC stress model.

```python
chronology = ChronologicalOHLCV1(opening_ns=opening_timestamps, path="OHLC")
portfolio = PortfolioConditionalV1(
    chronology,
    OwnedProtectionV2(.995, .995, adopt_inventory=True, allow_reversal=True),
    basis="units",
)
endpoint = QuantBTEndpoint.portfolio(
    backend="native_event", native_backend="rust", portfolio_execution=portfolio,
    account=AccountConfig(
        1000., leverage=10., maintenance_ratio=.005,
        liquidation_execution=LiquidationCloseoutV1(additional_fee_rate=.001),
    ),
    fee_rate=0., use_funding=False, report_level="audit",
)
result = endpoint.simulate(data=ohlcv, positions=targets, symbols=["A", "B"])
```

The matched `OHLC` and `OLHC` controls hold long 10 A and short 10 B at 100. A common modeled move keeps equity at 1,000. An opening move to B199 with A100 leaves equity 10 against maintenance 14.95. The native V1 closeout uses the profile’s opening prices, books two system fills and 2.99 in additional fees, and leaves 7.01. On a healthy Open, due MARKET targets can flatten before a later wick. This route supplies synchronous, full-quantity closeout with a modeled last-price proxy. [Public portfolio fixture](../../../tests/q12116/test_next03_issue71_portfolio.py)

## BAR1M maintenance across a seal

`bar1m_maintenance_detection` wraps the initial, quote-free maintenance check and names its exact future event ID and decision clock. The paired arrival check cites the detection and the current qualified mark, FX and optional executable quote. The native owner retains the detection outcome across the previous minute’s seal. The next minute applies the arrival against its current ledger and admitted sources, with actual fill postings at its close and feedback at the declared receipt. The `bar1m_cross_minute_maintenance_v1` capability covers one explicit adjacent-minute pair on a modeled isolated linear account. The existing funded isolated profile retains its separate entitlement and payment clocks.

The example starts with cash 300 and a long fill of 10 at 100. Detection uses a mark of 65 at +22 seconds in the first minute. A bid for four at 66 becomes eligible after the first seal and the arrival check runs at +28 seconds in the next minute. Actual reduction realizes −136 and costs 2, leaving cash 160 and long 6. A funding debit of 2 leaves cash 158. The warm and detached cases inspect both committed accounting and feedback visibility before receipt. [Delay fixture](../../../tests/q12116/test_oma_bar1m_cross_minute_maintenance.py)

## BAR1M coherent cross-market maintenance

Set `cross_margin_pool_id` and `cross_market=Bar1MCrossMarketInputsV1(...)` on the existing `Bar1MCloseInputsV1`. Give the second market its own qualified trade minutes and mark identity. The profile uses two distinct positive-price, unit-multiplier linear markets settling in the same native currency, a trading account and a collateral-only member. The primary uses the existing native bracket. A single scheduled, start-flat hedge entry uses qualified opening price and depth on the second market at the first seal. Later checks run on the primary and the strategy callback observes the existing account and reports. The profile admits immediate maintenance mandates with independent executable quotes. Pooled funding and delayed pooled maintenance remain separate qualification profiles.

The native account receives both trade bars at a shared close and retains both receipts. At a maintenance cursor, the risk owner reads the latest marks already available for each market and independent reporting FX. A simultaneous mark cohort is installed before the check. A healthy staggered check can use a still-current prior hedge mark. Actual IOC execution also requires mark coverage through the accounting close. Each executable quote is scoped to its primary symbol, action side, causal source and age.

In the basis case, both markets entered at 100 and carry +10 A and −10 B. With A90/B110, the pool has NAV 6 and maintenance 20 in settlement currency. Selling four A at the quoted 95 realizes −20 with fee 2. The trader wallet becomes 174, the donor stays 10 and positions become +6/−10. NAV is 24 against maintenance 16.4, with headroom 7.6. The reporting FX is 2. The zero-depth case retains a shortfall of 14 in settlement currency. The `modeled_bar_path_cross_market_maintenance_v1` capability identifies the complete modeled input profile. [Cross-market fixture](../../../tests/q12116/test_oma_bar1m_coherent_cross_market.py)
