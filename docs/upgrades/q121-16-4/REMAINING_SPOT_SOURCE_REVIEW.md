# Q121-16.4 Remaining Spot Sources

Status: SOURCE_ONLY_PREPARATION / FINANCIAL_PILOT_NOT_AUTHORIZED.
Review date: 9 November 2026. Market clocks below are UTC.

Scope: pair, basket, triangle and prefunded cross-venue source prerequisites.
Calendar/product review and shared-account campaign admission are separate.
This review uses existing evidence only: receipt/catalog inspection, eight
receipt/review hashes, six selected raw-body hashes and small raw samples.
It does not repeat full normalization, historical source tests or financial runs.
No network, build, native call, test, new dataset or cleanup is performed.

## Custody And Exact Witnesses

`E = /root/bobby/pool_alpha/quantbt/.maturin/q121-16-4/attempt-001/`.
These hashes were reread from the current retained files, not inferred from URLs:

| Path under E | SHA-256 |
|---|---|
| `collection-01/entry.json` | `5ebb5602b1378705b6ca8618f16357d68640aef58f9c4062aecf0b49db68acc5` |
| `collection-01/collection.json` | `86f2eb2fcf531a6308e1e5d65f42b2543298f1bada38daa9d2c86c906c3a0d5f` |
| `collection-02/entry.json` | `f5246d1240644e63a2b48a3bbd323a1889c5ee3448fbf9bebf0a52d2fd00cba6` |
| `collection-02/collection.json` | `a4b839beaf6940ad1053c11b6656fb84dba71d83c3ffe21e95395681981a0652` |
| `collection-readback-01/receipt.json` | `45b8fd2e3a5d50f6c5c6afcca495f25413fa77987fbbb752cb3ed10788621b4e` |
| `collection-readback-01/sources.json` | `1b819fe6cc06a07de1edb092b7a0b5441a3b80b52b1199b3242f11bc9221a9d4` |
| `existing-eth-inputs-01.json` | `531f3b3b092ca51bc3fd2702a089325eceb6036475fb897a3be580ff2228d66d` |

The eighth witness is
`/root/bobby/pool_alpha/quantbt/.maturin/q121-16-3/attempt-001/market-facts-review-v3.json`,
SHA-256 `d3e23e4f0a7a8135fe1c4e3980ca92d6b664aa390191f0d2bced821b5bf9ad78`.
Reused ETH raw archives live under that phase's
`market-pack/history-202001-202403/spot/`; for example,
`ETHUSDT-1h-2022-01.zip` is cataloged as
`14a3875732b7e404be2522aec94b5f17fc43f81e77c0a68fdd72980ea644ef5a`.
That ETH archive hash is a reused catalog witness, not a new body rehash here.

`collection-01/collection.json.archive_catalog` enumerates all 72 ZIP/member
digests; `objects` joins each ID to its URL/body hash/bytes. Each object also has
`<id>.json` and `<id>.intent.json`; ZIP bytes are `*-zip.body`, not `.zip` files.
`collection-02/collection.json.source_catalog.okx` contains eight page bounds.
The general cold manifest binds custody but is not a normalized spot/OKX pack
or a per-family eligibility manifest. Its historical status is source-only.
Reviewed producers: [archive fields](../../../tools/q121_runtime/collection164_archives.py),
[OKX page clocks](../../../tools/q121_runtime/collection164_followup.py) and
[HTTP custody](../../../tools/q121_runtime/collection164_http.py); none was executed.

Selected raw witnesses rehashed against their object receipts in this review:

| Path under E | SHA-256 |
|---|---|
| `collection-01/btcusdt-2023-03-zip.body` | `7f2afb8e0179a57ac31eab5205660298ba5eb77039ac2e21aef9b715ff3d06ce` |
| `collection-01/ethbtc-2023-03-zip.body` | `99493895f150804d0ff451b5859878551eba0d05794d0076def284ebcded110c` |
| `collection-01/solusdt-2023-03-zip.body` | `7345fc8807e3e73e11595b5b371bf96d414048f77d1498964fa5c5f8fe3f02e7` |
| `collection-02/okx-daily-01.body` | `25f8bf0a99d0323e03f2f013a56558bf01beaf48e0a386a41aa9e2ca189dfd4e` |
| `collection-02/okx-daily-08.body` | `4c93fa5d3c85af64ee597aee08ddd61643f99a66bc36dccfe97be84bf1a5ab4a` |
| `discovery-01/second-venue-spot.body` | `26d19c8c680d0ea63c3a1cddabf38220e9271ff5aa0327382b5781b05c469157` |

All three selected ZIPs match their retained published checksum strings and
named CSV members. Only their first CSV rows were sampled now; full field/gap
findings below reuse the stored [spot readback](SPOT_SOURCE_READBACK.md).

## Source Coverage, Not Campaign Support

| Source | Retained scope | Source-only support and limitations |
|---|---|---|
| Binance BTCUSDT / ETHBTC / SOLUSDT | 24 monthly 1h archives each, Jan 2022 through Dec 2023 | Per symbol: 17,519 raw rows, 17,518 regular rows versus 17,520 expected hours; 730 final-hour daily closes, only 729 complete daily OHLC input days. |
| Binance ETHUSDT spot, reused | Same scored two-year scope in `existing-eth-inputs-01.json` | 17,518 valid spot hours and two explicit gaps; source/preload/closing permissions remain separately pinned. This review does not rerun its loader. |
| OKX ETH-USDT spot | `collection-02/okx-daily-01.body` through `08.body`, `bar=1Dutc` | Stored readback: 800 unique consecutive confirmed days, 730 target days in 2022-2023 plus 70 pre-target days; prehistory is not automatically authorized warmup. |

Archive-catalog sums independently reproduce the three Binance raw/missing/
irregular counts without expanding the full panels. Each has an irregular
`2023-03-24T12:00:00Z` row (source row 564), closing respectively at
12:39:41.646 / 12:39:42.981 / 12:39:46.948, instead of 12:59:59.999.
Each lacks the 13:00 open. Preserve raw; exclude irregular regular-hour inputs,
retain missing slots and flag dependent lookbacks/valuation. Do not repair them
with future or last prices. Complete-day OHLC and close-only eligibility differ.

The separate OKX `discovery-01/second-venue-spot.body` is only 24 hourly bars on
1 January 2024, not hourly coverage for 2022-2023. Its receipt identifies
`ETH-USDT`, `bar=1H`; it cannot fill the long-period cadence gap.
Daily OKX bars do not provide an observed 01:00 execution price. Reusing the
carry campaign's 01:00 clock would require a separately disclosed execution
model or an alternative admitted clock, not an invented hourly observation.
Neither source coverage nor calendar slots count as fills or closed campaigns.

## Units And Information Rights

| Instrument/source | Price unit | Quantity / volume units |
|---|---|---|
| Binance BTCUSDT | USDT / BTC | Base BTC; quote USDT. |
| Binance ETHBTC | BTC / ETH | Base ETH; quote BTC, not USDT. |
| Binance SOLUSDT | USDT / SOL | Base SOL; quote USDT. |
| Reused Binance ETHUSDT; OKX ETH-USDT spot | USDT / ETH | Base ETH; quote USDT. No perpetual contract multiplier is implied. |

Binance CSV has 12 fields: open-time, O/H/L/C, base volume, close-time, quote
volume, trade count, taker-buy base/quote volumes and ignored field. Times are
epoch ms; trade count is not money. OKX rows have nine fields: timestamp,
O/H/L/C, `vol`, `volCcy`, `volCcyQuote`, `confirm`. On these spot pages `vol` is
ETH; both quote-volume fields are USDT, not two additive trading volumes.
Preserve decimal strings; register exact currency/lot/tick scales and rounding.
No USD/USDT/USDC peg or implicit BTC-to-USDT conversion is supplied.

All 152 scoped collection records have `historical_available_at=null` and
`financial_admission=NOT_GRANTED`. Retrieval, HTTP Date/Last-Modified and
`confirm=1` are custody/completion evidence, not historical delivery timestamps.
The [stored readback](SPOT_SOURCE_READBACK.md) also records an unexplained
approximately seven-hour retrieval/HTTP-Date discrepancy; do not fit latency to it.
Missing publication history does not imply bars were unavailable historically:
any availability assumption must be explicit and versioned, not fabricated truth.

Regular Binance completion is close-time +1 ms; OKX UTC-day completion is
open-time +24 h. These are earliest modeled completion bounds, not measured
availability. A +1 ms decision offset remains a policy clock, not observed
timestamp precision. Seal decisions before permitted action; never expose an
unfinished bar's high/low/close/volume. The Dec 31 daily close completes at
Jan 1, 2024 and cannot authorize a prior in-horizon trade. The old ETH source
witness's +1 ns decision role stays historical; do not silently inherit it.

## Required Per-Family Followup Before Any Pilot

| Family | Source mapping | Contract/admission still required |
|---|---|---|
| Stat pair | ETHUSDT + BTCUSDT, both prices in USDT/base | Freeze exact lagged 24h endpoints, first eligible decision and gap rule; register the prospective fixed notional ratio, not full-history fitted beta. Bind finite base borrowing to actual ETH/BTC units, debt interest/accrual, collateral and repayment. Quote-equivalent credit is not a spendable base balance. |
| Shared basket | ETHUSDT + BTCUSDT + SOLUSDT | Pin the fixed three-name universe and 40/30/30 weights as a research fixture, not a historical index. Declare one wallet, joint 2,000-USDT budget, order priority/reservations and residual policy; missing leg blocks the cycle, not silent weight renormalization. |
| Triangle | Buy BTCUSDT, buy ETHBTC, sell ETHUSDT: USDT -> BTC -> ETH -> USDT | Bind all three real price edges, actual net received inputs and fee currencies. Declare sequential timing, synthetic quotes/capacity, lot floors and residuals. No derived missing edge, guaranteed profit, simultaneous OHLC execution or assumed atomicity. |
| Prefunded cross-venue | Binance ETHUSDT hourly; OKX ETH-USDT daily | Resolve cadence/action-price mismatch before pilot. Bind independent venue wallets, opening marks and prefunding, latency/staleness and local limits; equal timestamps do not prove simultaneity. No instant transfer, shared spendable cash or automatic inventory replenishment. |

Observed: archived price/volume records and source timestamps/checksums.
Not observed here: executable BBO/depth, order-arrival liquidity, queue/fills,
historical trading filters, fee/credit/borrow vintages or transfer finality.
Those require an explicitly modeled hybrid profile or remain blocked for the
corresponding observed claim. OHLC volumes are not reusable per-order capacity.
Current OKX SWAP metadata cannot become historical spot rules.

For each proposed pilot, prepare a source-bound manifest joining raw IDs/member
hashes/row roles, prefix cutoffs, exact units, gap/stale rules, opening balances,
valuation/FX paths and modeled execution/risk/financing fields. In particular,
value BTC/ETH liabilities and triangle leftovers in USDT using authorized prices,
without counting conversion proceeds twice or erasing terminal obligations.
Freeze independent checkpoint accounting expectations and family/generic parity
scope; size the source/output/runtime budget and exact cleanup inventory.
Any native pilot, test or further collection requires separate approval.

## Conclusion And Retention

These sources support preparing bounded hybrid recipes, not admission PASS or
the observed MDP-TRI/depth profile in the [data companion](../../../upgrade/QUANTBT_HISTORICAL_DATA_REQUIREMENTS_ARB_EXECUTION_V1_VI.md).
The [campaign protocol](CAMPAIGN_PROTOCOL.md) remains prospective for these
families. No new activity, PnL, decay, financial parity or full-guide claim follows.
This sidecar creates only this document: no scratch/cache, dataset copy,
environment or service is created, deleted or changed. Existing receipts and
artifacts stay intact; Q121-16.5/16.6 and CI/release are not activated here.
