# Q121-16.4 Completed Collection And Source Admission

Status: COLLECTION_COMPLETE / SOURCE_READBACK_PASS / FINANCIAL_ADMISSION_OPEN.

This is a source prerequisite report, not financial acceptance of the families.
Read the [spot-source audit](SPOT_SOURCE_READBACK.md),
[prospective campaign protocol](CAMPAIGN_PROTOCOL.md) and
[phase plan](../../../upgrade/implement.md#q121-16-4).

## Actual Work, Not Another Allowance

The owner resumed the pending collection on 9 November 2026. All 192 approved
additional GETs are now complete, with 4,381,444 response-body bytes, zero
automatic retries or followed redirects. Including the earlier discovery,
actual cost is 224 requests / 4,939,770 body bytes. The request balance is zero;
unused byte headroom does not authorize another request. No financial account,
optimizer, model fit, native rebuild, CI or publication ran in this collection.

| Retained collection receipt | New requests | New body bytes | SHA-256 |
|---|---:|---:|---|
| `collection-01/collection.json` | 144 | 2,675,955 | `86f2eb2fcf531a6308e1e5d65f42b2543298f1bada38daa9d2c86c906c3a0d5f` |
| `collection-02/collection.json` | 30 | 1,125,930 | `a4b839beaf6940ad1053c11b6656fb84dba71d83c3ffe21e95395681981a0652` |
| `collection-03/collection.json` | 4 | 66,493 | `212577ead4b6648954bb4234611caadd88eb12e4502a4b86ef1ea3a4debc0dd1` |
| `collection-04/collection.json` | 11 | 449,010 | `7bb846054d1767a1114366b2c4f328ac498ae72462049f4e5b19b19cf53927ec` |
| `collection-05/collection.json` | 3 | 64,056 | `dbbd584ebabf7b01c97c36280beb3de0345b966e1f2674119b1636298aeb5911` |

Paths above are under `.maturin/q121-16-4/attempt-001/`. Each continuation
verifies all preceding receipt/body/record hashes and cumulative cost before
network access. A source response `no_data` is preserved as such, not retried
automatically, assigned price zero or converted into a successful campaign.

## Cold Readback And Tests

`collection-readback-01/receipt.json` is `PASS_SOURCE_SCOPE_ONLY`: 475 protected
pins unchanged, 0.358 seconds, observed process peak 29,020,160 bytes, no HTTP
or financial execution. Exact receipt SHA-256:
`45b8fd2e3a5d50f6c5c6afcca495f25413fa77987fbbb752cb3ed10788621b4e`.
The structured source manifest is `collection-readback-01/sources.json`, SHA-256
`1b819fe6cc06a07de1edb092b7a0b5441a3b80b52b1199b3242f11bc9221a9d4`.

Current guard scopes are 81 HTTP/archive cases, 15 followup cases, 10 sequential
custody cases and 17 source clock/unit cases. These are 123 distinct cases;
reruns of the same scope are not additional independent tests. The first
custody test receipt remains `FAIL_RETAINED`: its tamper fixture wrote the same
body, so it did not perform a mutation. The corrected fixture writes different
bytes; the custody scope then passes 10/10. No gate/tolerance was loosened.

## Source Support Now Available

- Binance BTCUSDT/ETHBTC/SOLUSDT: 72 checksummed monthly archives, 2022-2023.
  Each symbol has 17,518 valid regular-hour rows, one excluded irregular close
  and one missing open. All 730 final-hour daily closes exist; only 729 complete
  daily OHLC aggregates are supported without filling gaps.
- OKX ETH-USDT: eight pages, 800 consecutive confirmed UTC days; 730/730 target
  days and 70 pre-target days. Pre-target warmup is not automatically authorized.
- ETH spot/perp/funding from 16.3 is reused, not downloaded again. The separately
  frozen [ETH preflight](EXISTING_ETH_PREFLIGHT.md) retains its own counts/gaps.
- Correct `eth_usdc` official delivery values are retained for January 30,
  February 27, March 27, September 25, October 30 and November 8, 2026. Values
  are respectively 2,731.31 / 2,028.8 / 2,066.89 / 2,671.41 / 2,235.49 /
  2,235.74 USDC per ETH under that source index. Date-only values do not prove
  historical publication, payment or executable price timing.
- Calendar source overlaps now exist for September/December, October/December
  and November/December. Positive-volume observations before near expiry are
  near/far 101/91, 119/145 and 71/60; their common-hour intersections have
  66/110/53 observations. These are source observations, not fills. Individual
  far-chart counts in the structured manifest use each far contract's own expiry;
  the smaller counts here are additionally bounded by the paired near expiry.
  The November near contract was created during the original week; its sampled
  range begins at the first full hour after actual listing. Three sampled cycles
  are not three quarterly cycles or two-year robustness evidence.

## Product And Rate Findings That Must Not Be Hidden

[Linear USDC Options](https://support.deribit.com/hc/en-us/articles/31424932728093-Linear-USDC-Options)
explicitly describes a change from early April 2026: an ITM option creates an
expiry-future position at the strike, then that future cash-settles. The retrieved
document also describes different fee/netting consequences with an existing
expiry-future position. Matching terminal cash alone therefore does not certify
inventory, event ordering, delivery fees or lifecycle parity. Current native
direct-cash option settlement must not be labeled as that physical-future path.

January's fixed 2,500 call returns `no_data` in both the registered short and
full-month source windows. February and March have respectively 1 and 12
positive-volume observations before expiry. Thus only two pre-change option
cycles currently have price support; the three-cycle requirement is not passed.
June and September source prices are retained, but their actual product lifecycle
requires a separately specified implementation or an explicitly reviewed block.
No strike or date was selected for positive PnL.

[Funding Specifications](https://support.deribit.com/hc/en-us/articles/31424939178397-Funding-Specifications)
describes continuous funding accrual, with cash balance settlement at 08:00 UTC.
The retrieved hourly `interest_1h` / `interest_8h` observations do not themselves
reconstruct a continuously changing position's cash entitlement. No eight-hour
rate is silently booked every hour. The five hedge source windows have complete
hourly records (216/216 for January/February, 192/192 for March/June/September),
but observed funding-payment truth is not claimed from those arrays.

The [linear-futures convention](https://support.deribit.com/hc/en-us/articles/31424954805405-Linear-Futures)
also distinguishes underlying-coin order amounts from minimum contract size.
Lot/grid scaling must not multiply a coin-denominated API amount twice. Current
metadata and retrieved rules remain current/counterfactual where historical
vintages are absent. No USD/USDT/USDC accounting peg is introduced.

## Next Admission, Not Whole-Phase PASS

Base funding/basis/finite-financing/pair/basket/triangle/prefunded-venue campaigns
can proceed to exact per-family recipe and modeled-execution admission on these
sources. Bars are not observed BBO, capacity, queue, margin tiers or fill truth.
The [campaign draft](CAMPAIGN_PROTOCOL.md) remains prospective until exact units,
clocks, capacity, risk and per-command budgets are sealed.

Actual option delivery beyond direct-cash scope, the third pre-change option
cycle, continuous Deribit funding reconstruction and receipt issuer/reward/debt
history remain explicit prerequisites. An actual issuer pack or owner-reviewed
`BLOCKED` disposition is needed for mandatory receipt scope. No claim of global
data unavailability is made. Q121-16.5/16.6 remain sequentially waiting; CI,
release and publication are not activated.

## Cleanup

After the corrected custody guard, host checks cover 149 PIDs and 2,371 protected
files, with zero mismatch/busy owner. Only inactive registered pytest scratch is
removed, observing 335,872 bytes net free-space recovery. All failed/passing
receipts, raw objects and exact native/core artifacts remain. The terminal
`cleanup-source-readback-final-01.json` checks 147 host PIDs and 2,447 protected
files, zero mismatch/busy owner. No registered pytest root remains to remove.
Available disk is 14,225,584,128 bytes; the observed delta is -311,296 bytes,
not claimed as recovery. No environment, service or global cache is removed.
