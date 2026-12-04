# Q121-16.4 Spot Source Readback

Status: PASS_SOURCE_READBACK_ONLY / FINANCIAL_ADMISSION_NOT_GRANTED.

This document records the read-only inspection completed on 9 November 2026.
It covers the retained Binance 2022-2023 BTCUSDT, ETHBTC and SOLUSDT monthly
hourly ZIP/checksum objects in `collection-01`, and the eight OKX ETH-USDT UTC
daily pages in `collection-02`. It does not admit a financial campaign or an
observed execution profile.

Inspection used standard-library JSON, CSV, ZIP and Decimal parsing, bounded
reads and hash comparisons. No tests, network requests, financial execution,
optimizer runs or private-alpha access occurred. This document persists those
findings without rerunning the inspection. No pinned source was edited, and
no staging or commit is part of this task.

## Receipt Identity And Custody

The evidence root is `.maturin/q121-16-4/attempt-001/` in this repository.
The following SHA-256 values were computed during the inspection:

| Receipt under the evidence root | SHA-256 |
|---|---|
| `collection-01/entry.json` | `5ebb5602b1378705b6ca8618f16357d68640aef58f9c4062aecf0b49db68acc5` |
| `collection-01/collection.json` | `86f2eb2fcf531a6308e1e5d65f42b2543298f1bada38daa9d2c86c906c3a0d5f` |
| `collection-02/entry.json` | `f5246d1240644e63a2b48a3bbd323a1889c5ee3448fbf9bebf0a52d2fd00cba6` |
| `collection-02/collection.json` | `a4b839beaf6940ad1053c11b6656fb84dba71d83c3ffe21e95395681981a0652` |

The collection receipts' `objects` arrays enumerate the exact source IDs.
Each inspected ID maps directly to `<id>.body`, `<id>.json` and
`<id>.intent.json` in its collection directory. ZIP bytes are retained in
`*-zip.body`, not in files with a `.zip` extension.

- Binance: 72 ZIPs and 72 published checksum bodies, totaling 2,675,955 bytes.
  All 72 published archive SHA-256 values and named archive identities match.
  The single expected CSV member in each ZIP was checked with bounded
  decompression; all member hashes and lengths match the archive catalog.
- OKX: eight JSON bodies totaling 91,994 bytes. Body hashes and lengths match
  their receipts.
- Across all 152 scoped objects, body hashes, individual and aggregate
  receipts, and intent identities agree. All have HTTP status 200 and
  `financial_admission="NOT_GRANTED"`.
- Entry-pin comparisons match 7/7 entries for collection-01 and 301/301 for
  collection-02. These are per-entry comparison counts, not a claim of 308
  distinct source files.

## Binance Coverage And Defects

All three symbols have 24 monthly archives covering 1 January 2022 through
31 December 2023. First open: `2022-01-01T00:00:00Z`; last open:
`2023-12-31T23:00:00Z`. The target is 17,520 hourly slots across 730 UTC days.

| Symbol | Retained rows | Regular hourly rows | Days with any row | Complete daily OHLC input days |
|---|---:|---:|---:|---:|
| BTCUSDT | 17,519 | 17,518 | 730 | 729 |
| ETHBTC | 17,519 | 17,518 | 730 | 729 |
| SOLUSDT | 17,519 | 17,518 | 730 | 729 |

Each symbol has one irregular close and one missing open in March 2023.
The irregular row opens at `2023-03-24T12:00:00Z`, timestamp
`1679659200000`, and is CSV line 565, or zero-based source row 564:

| Exact filename in collection-01 | CSV member | Actual close UTC on 24 March 2023 | Actual close, ms |
|---|---|---|---:|
| `btcusdt-2023-03-zip.body` | `BTCUSDT-1h-2023-03.csv` | 12:39:41.646 | 1679661581646 |
| `ethbtc-2023-03-zip.body` | `ETHBTC-1h-2023-03.csv` | 12:39:42.981 | 1679661582981 |
| `solusdt-2023-03-zip.body` | `SOLUSDT-1h-2023-03.csv` | 12:39:46.948 | 1679661586948 |

The expected regular close is `1679662799999`, or 12:59:59.999 UTC.
All three irregular rows have zero base volume, quote volume, trade count,
taker-buy base volume and taker-buy quote volume. This is the only zero-volume
and zero-trade row in each symbol's retained range; it is not an additional
defect at another hour.

All three lack the `2023-03-24T13:00:00Z` open, timestamp `1679662800000`.
After excluding the irregular row, 24 March has 22 regular hourly rows.
No other field-count, numeric/OHLC, volume, duplicate/open-order or hourly-grid
defects were found in the inspected Binance rows.

Each symbol nevertheless has all 730 regular final-hour daily closes. Thus
730 close-only source observations are available, but only 729 days have the
complete hourly inputs needed to construct daily OHLC without filling gaps.
The raw day containing the defects must not be certified as complete OHLC.

## OKX Daily Coverage

Requests identify `ETH-USDT`, `bar=1Dutc`, with backward pagination from
`2024-01-01T00:00:00Z`. Each file contains 100 rows:

| Exact filename in collection-02 | First UTC date | Last UTC date | Target days |
|---|---|---|---:|
| `okx-daily-01.body` | 2023-09-23 | 2023-12-31 | 100 |
| `okx-daily-02.body` | 2023-06-15 | 2023-09-22 | 100 |
| `okx-daily-03.body` | 2023-03-07 | 2023-06-14 | 100 |
| `okx-daily-04.body` | 2022-11-27 | 2023-03-06 | 100 |
| `okx-daily-05.body` | 2022-08-19 | 2022-11-26 | 100 |
| `okx-daily-06.body` | 2022-05-11 | 2022-08-18 | 100 |
| `okx-daily-07.body` | 2022-01-31 | 2022-05-10 | 100 |
| `okx-daily-08.body` | 2021-10-23 | 2022-01-30 | 30 |

There are 800 unique consecutive days, including all 730 target days and
70 pre-target days. There are no missing target days, duplicate timestamps,
pagination overlaps, malformed timestamps/OHLCV or zero-volume days. Rows are
strictly descending within each page, strictly before their request cursor,
and all seven page boundaries advance backward by exactly one day.
All 800 rows have `confirm="1"`.

## Exact Units And Clock Limits

All inspected candle timestamps are UTC epoch milliseconds. Decimal source
values remain in the retained bodies; financial quantities must not be
replaced by binary floating-point approximations.

| Source | OHLC price unit | Base and taker-buy base volume | Quote and taker-buy quote volume |
|---|---|---|---|
| Binance BTCUSDT | USDT per BTC | BTC | USDT |
| Binance ETHBTC | BTC per ETH | ETH | BTC |
| Binance SOLUSDT | USDT per SOL | SOL | USDT |

Binance trade count is an integer count, not a currency amount. The final
ignored field is not volume. For OKX ETH-USDT, OHLC is USDT per ETH and `vol`
is ETH. Spot `volCcy` and `volCcyQuote` are USDT; they are equal in 800/800
rows and must not be added as separate trading volumes. No USD/USDT peg or
automatic BTC-to-USDT conversion is supplied by these files.

All 152 scoped receipts have `historical_available_at=null`. Recorded client
retrieval times span `2026-11-09T08:22:03.476631+00:00` through
`2026-11-09T08:32:22.150705+00:00`. Client retrieval minus HTTP `Date` ranges
from 25,158.539855 to 25,159.672550 seconds, approximately 6 hours 59 minutes
19 seconds. The discrepancy's cause is not established by this inspection.
Neither those clocks, HTTP `Last-Modified`, nor OKX `confirm="1"` proves
historical candle publication or delivery latency.

A modeled availability rule may be no earlier than regular Binance close
plus one millisecond, or OKX day-open plus 24 hours, with any further latency
and event ordering explicitly declared. These are interval-completion lower
bounds, not observed availability timestamps. The final 31 December 2023
daily close completes at the 1 January 2024 boundary and cannot authorize
an order strictly inside the preceding execution horizon.

## Minimum Deterministic Exclusions Before Campaigns

1. Exclude the three irregular 12:00 rows from regular-hour inputs and retain
   the three missing 13:00 slots as gaps. Do not change their close timestamps,
   forward-fill, or fabricate prices or fills. Dependent lookbacks must be
   rejected or handled by a prospectively frozen missing-data policy.
2. Exclude 24 March 2023 from complete-day OHLC aggregates. Do not automatically
   exclude its independently valid final-hour close from a close-only recipe.
3. Exclude the 70 pre-target OKX days from scored target coverage. Any warmup
   permission must be explicit; OKX prehistory does not supply Binance
   prehistory or establish first-day eligibility for a lagged recipe.
4. Enforce interval-completion availability, explicit ordering and the terminal
   boundary. Source-bar coverage is not a count of eligible decisions, fills
   or closed campaigns.
5. Do not derive observed BBO, spread, depth, capacity, fillability, borrow,
   fees or transfer permissions from bars. Any synthetic execution or credit
   profile requires separate, explicit admission. Binance ETHUSDT remains a
   separately pinned reused-pack dependency for relevant families; SOLUSDT is
   not a substitute, and that ETHUSDT raw pack was not re-audited here.

These findings establish retained custody and input coverage only. Separate
per-family manifest, recipe, source/model and causal-clock admission, followed
by the required financial pilot, remains necessary. No financial admission,
campaign activity certificate or whole-phase PASS is granted.
