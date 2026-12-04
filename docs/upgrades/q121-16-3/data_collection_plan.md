# Bounded Public Historical Collection

Registered2026-11-08UTC before retrieval or financial outcomes. Owner approved
bounded public pack collection with admission before a study. This file fixes
acquisition limits, not a financial study or an observed publication certificate.

## Objects And Budget

Source: Binance-owned `https://data.binance.vision/data/`; see its
[official format/checksum description](https://github.com/binance/binance-public-data)
and [dataset terms](https://github.com/binance/binance-public-data/blob/master/TERMS_AND_CONDITIONS.md).
Use no credentials, exchange accounts or API keys. Only ETHUSDT:

- `spot/monthly/klines/ETHUSDT/1h/ETHUSDT-1h-YYYY-MM.zip`;
- `futures/um/monthly/klines/ETHUSDT/1h/ETHUSDT-1h-YYYY-MM.zip`;
- `futures/um/monthly/fundingRate/ETHUSDT/ETHUSDT-fundingRate-YYYY-MM.zip`.

The only permitted months are2020-01through2024-04inclusive:52months,
156ZIPs and their156`.CHECKSUM` siblings at most. Start with the three
2024-04objects as format/network admission; no financial study follows from
that probe. Do not substitute a third-party archive or a different date on404.
Per ZIP<=2MiB, checksum<=512bytes, unpacked single CSV<=4MiB; whole download
body ceiling32MiB. One worker, bounded30-second requests, no unbounded retry.
Reject redirect outside the same HTTPS host, checksum/name mismatch, unexpected
ZIP entries, row/schema/timestamp/unit failures. Missing objects are retained
as collection failure, not treated as zero funding or silently filled bars.

The fixed calendar can support a prospective730D IS with monthly origins
2022-01through2024-04(28origins); reserving13history origins leaves15evaluation
origins spanning455days. This is a calendar forecast only. Actual valid matured
labels/activity and source completeness are not yet measured. Exact study
recipe/window admission will be presented separately before optimizer work.

## Custody And Limits

Output is ignored `.maturin/q121-16-3/attempt-001/market-pack`. Preserve exact
checksummed ZIPs, source URLs, retrieved-at clocks and manifests with content
digests. No downloaded executable code is run. Parse CSV as data only. Use a
reviewed single-member reader; never extract arbitrary archive paths.

`download-staging` alone is reproducible scratch. No deletion of the sole
checksummed raw or normalized evidence copy. Keep combined retention under
the registered64MiB budget and disk reserve>=5GiB beyond forecast; stop rather
than enlarge a cap implicitly. No dataset is added to Git or the package.

## Evidence Classification Before Admission

Kline open/close timestamps and settled funding values are source facts, not
an observed historical receive/publication log. Bar OHLC is unavailable before
the bar closes. Present-day retrieval timestamps cannot be backdated as live
publication. No future settled rate is a signal. A deliberately lagged predictor
and any availability lag must be labeled modeled and frozen before outcomes.

Historical lot/tick/fee rules, credit/capacity/borrow terms, mark/index/FX data
and actual funding entitlement/payment conventions require independent inputs.
No current exchange-info response proves historical rules. Missing sources
block their observed claim. A real-price/rate plus modeled-execution pilot may
be admitted only with explicit assumptions; it is not venue calibration.
