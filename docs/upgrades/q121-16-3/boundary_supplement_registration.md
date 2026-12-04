# May 1 Closing Funding Supplement

Registered 2026-11-08 UTC before retrieval or financial outcomes. The owner
approved public P-TA/P-CARRY recipes and exactly one official May 2024 funding
ZIP plus its checksum for the May 1 closing calculation fact only. This narrow
amendment does not change the old collection or hybrid reader's date bounds.
It is not data admission, a financial receipt, or permission to start a study.

## Source And Ceilings

Only these two public, credential-free objects are authorized:

- `https://data.binance.vision/data/futures/um/monthly/fundingRate/ETHUSDT/ETHUSDT-fundingRate-2024-05.zip`
- `https://data.binance.vision/data/futures/um/monthly/fundingRate/ETHUSDT/ETHUSDT-fundingRate-2024-05.zip.CHECKSUM`

One worker, one request per object, no retry or alternate source/month/kind.
Reuse the existing HTTPS same-host redirect guard and 30-second bounded fetch.
ZIP <= 2,097,152 bytes; checksum <= 512 bytes; combined response bodies <=
2,097,664 bytes; unpacked single, exactly named, unencrypted CSV <= 4,194,304
bytes. Reuse published SHA256/name/member checks and strict funding CSV
header, width, ordered distinct in-month millisecond clocks, positive integer
interval and finite decimal-rate validation, including the retained suffix.
Reject missing or duplicated exact closing rows; never assume zero funding.

Fresh output is a child of the existing ignored market-pack, for example
`.maturin/q121-16-3/attempt-001/market-pack/boundary-20240501`.
Write `source-registration.json` before the first request, then retain raw ZIP,
checksum, retrieval clocks and terminal `boundary.json`, including failures.
Never write `collection.json`: old pack discovery must not ingest May sources.
No archive extraction, executable data, credentials or scorer-loop fetching.

## Exact Row Rights

The only exposed fact has `calc_time_ms = 1714521600000`, exactly
`2024-05-01T00:00:00Z`. `load_closing_funding` requires that exact closing clock
and `purpose="CLOSING_CALCULATION_ONLY"`; signal, feature, training and other
uses reject before source reads. Later May rows are custody only, not exposed
as a table or appended to `HybridMarketV1`. No extension of prior prefix,
feature, evaluation or RNG identities is authorized.

The exact-row identity binds its registered source and original three CSV
fields, not the monthly archive hash. Archive custody separately binds ZIP,
CSV and checksum digests. Valid suffix changes must change custody but not
the exact-row identity; a changed closing row must change its identity.
Full CSV validation is a custody admission check, not permission to use suffix
values. A malformed suffix blocks admission rather than being ignored.

This is a funding calculation fact, not observed publication, receipt, payment,
entitlement, mark-price or FX evidence. P-CARRY's separately frozen modeled
payment/availability and actual native-lot entitlement contract still apply.
No new decision/order is permitted at closing. No financial-study or venue
calibration PASS follows from this supplement.

## Resources And Deferred Proofs

Parent execution remains serial under the existing 2 GiB RSS, 4 GiB scratch,
64 MiB combined retained, >= 5 GiB reserve beyond forecast and >= 10,000 free
inodes limits. Forecast incremental supplement disk <= 8 MiB; recheck current
combined retention, bytes and inodes before any acquisition. Raw ZIP, checksum,
registration and boundary receipt are protected, not cleanup scratch. Only
previously registered inactive reproducible staging/test scratch is eligible
after host ownership checks. Stop if a ceiling is unavailable; do not enlarge it.

This authoring task performs no fetching, tests/harness, finance, optimizer,
build, CI, push or commit. Parent serializes proofs after all edits. Focused
synthetic tests are `tests/tools/test_wfo163_boundary.py`; run with the existing
primary tooling interpreter, `PYTHONPATH=src`, and pytest cache disabled:

```text
python -m pytest -p no:cacheprovider -q tests/tools/test_wfo163_boundary.py
python -m pytest -p no:cacheprovider -q tests/tools/test_wfo163_boundary.py tests/contracts/test_q121163_data_collection.py tests/contracts/test_q121163_market_facts.py tests/contracts/test_q121163_hybrid_facts.py
```

These are deferred payload commands, not authorizations to run now. Parent
must register their scratch/budget and wrap them in the existing serial proof
owner. The current harness `--tools-only` pins omit `tests/tools`; use its
Q121-16.3 full source scope or separately pin this test and registration file.
The harness does not currently pin this documentation sidecar in either scope.
No existing harness or historical receipt is changed by this amendment.
