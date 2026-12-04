# Independent native risk keeps account ownership at admission

28 November 2026 UTC. [Admission](NATIVE_MARGIN_RISK_SCOPE_ADMISSION.md),
[machine result](native_margin_risk_scope_result.json) and
[full requirements](GENERAL_COMPLETION_REQUIREMENTS.md).
The scoped software tests and local scratch cleanup are complete.

## Original failures

- Under native17c, account A opened eight working one-lot limits and held
  eight native fee units in reserve. Its ninth order was correctly refused.
  Account B had its own funded ledger and a declared eligible opportunity.
  The old admission loop included A's orders and refused B with the same
  eight-packet error. The original book holds no fill.
- The separate stale-FX control has 100 foreign currency units in A and
  500 available USD in B. A's FX is too old to support its admission.
  The prior report rejected both orders for unavailable risk and recorded
  no fill. That book and its explicit reasons are retained.

## Repair and observed money

For the live committed-price V2 gross policy, the ordinary and depth order
risk checks now enumerate pending completions for the candidate's physical
account. The transition uses that account's actual risk flags and compares the
same native fees, maintenance, initial margin and liquidity conditions.
The risk budget still includes the candidate and all its own active
commitments. The nine-order case still refuses A's ninth proposal. The
account using stale FX still fails closed in the separate control.

In each repaired control, B acquires exactly two linear lots at 100. B
ends with 499 available USD, zero reserved USD and no realized PnL. The
matcher emits one actual fill and the committed ledger charges one fee.
In the capacity control A retains 992 available and eight reserved.
In the stale-FX control A retains 10 USD and 100 units of foreign currency.
Both cases keep the full native audit and original matcher report clocks.

Native risk regression passes 92 Rust tests and both packages compile.
Only two Rust source files changed. All 754 core package inputs are exact.
Native wheel SHA-256 is `614aa9cebb5eb63f6ab32f7c55c11f914a366bfc6641b639cb28f2160ad124ff` and the installed ELF
SHA-256 is `1110d00081ee27397bad47fcf9c2fd92c9454ad8077e7a24efbb9587bebdd026`. The core wheel and rebuilt wheel
are the unchanged [stream-action candidate](STREAM_ACTION_OWNERSHIP_REPORT.md).
Three public input origins each execute both positive cases. Readback checks
eight retained native books, including the two old zero-fill counterexamples.
Six actual fills reconcile to order prices, currency, cash, position and fee
facts. The original books were not replayed to repair the report.

The fix covers the live native gross profile with independent physical
accounts. Shared collateral with independent hedge slots, cross-account
settlement funding, general liquidation and other product/partial/async/FX
profiles still require explicit contracts and tests. Standalone netting
remains a distinct earlier profile. The general program stays OPEN.
Legacy candle results remain reproducible, old missing Rust boundaries
remain missing, Nautilus remains opt-in owned stop and OHLC/OLHC are
declared simulated paths. No CI, release, push or default promotion.

## Terminal custody and scratch cleanup

The terminal host check removed only this run's inactive scratch.
Observed available space increased by 416,337,920 bytes. Exact current artifacts,
installed consumers, original books and offline tooling remain available.
The second full protected read matched 470,574 paths.
It still recorded 15,988 inherited missing paths and
3 external changes. Those gaps remain visible
in both passes. Full inherited custody is OPEN.
The private `native-margin-pool-36/exit-custody.json` links the receipt.
