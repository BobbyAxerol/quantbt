# Q121-16.6 - Bounded USD/USDT FX Acquisition Admission

## State And Authority

**F0_APPROVED / NOT_A_FINANCIAL_GRANT.** On 2026-11-14 the
owner first chose "Lập admission lấy FX hữu hạn", then explicitly approved
F0 execution: eight requests / 2 MiB / 300 seconds. This does not authorize
credentials, bulk download, a peg or a change to either strategy.
F0 and the subsequently separately approved F1 are now complete in their
bounded reference scopes: [current report](PACKET_B_FX_AND_INPUT_REPORT.md).
F1 preserves four missing hours; daily FX support is731/731, not full intraday
coverage. Neither grant authorized native financial execution.
Existing source/Packet A grants are not reused or reset. Keep
[the data companion](../../../upgrade/QUANTBT_HISTORICAL_DATA_REQUIREMENTS_ARB_EXECUTION_V1_VI.md),
especially HDT-24 and the distinction between FX_REFERENCE and executable prices.

## Exact Dependency

Need USD per USDT for the shared account/reporting scope, not ETH/USD or
USDT-to-itself. Retain native risk/obligation currency independently. The
registered economic question covers 2022-01-01 through 2024-01-01 UTC;
preload for TA/carry features stays in its existing admitted market pack.
Any FX needed for earlier financial state must be explicitly included, not
borrowed from the first later observation.

Do not choose a source/date/freshness rule according to improved contribution.
Keep the study exploratory/reviewed. FX reference does not supply actual USD
cash, bid/ask conversion, conversion capacity or USD borrowing.

## Stage F0 - Approved Metadata Probe

Candidate source, **unverified until probed**: the official Coinbase Exchange
public API, direct product `USDT-USD`, starting with
`https://api.exchange.coinbase.com/products/USDT-USD` and its public candle
resource. Verify current official documentation, product identity, units,
listing coverage, timestamp definition, pagination and limits before choosing
an exact request manifest. No claim is made that this source already contains
the required history or historical publication clocks.

Recommended grant: <=8 HTTPS requests total, <=2 MiB compressed response bodies
and <=4 MiB decoded, <=300 s combined wall, <=45 s/request, one worker,
RSS <=512 MiB. Count errors/redirects/retries; no automatic retry or redirect
to a different host, no authentication, cookies, private API or live actions.
Allow only official documentation and the named public API host. Save status,
URL without credentials, response headers, retrieval time, byte counts and
SHA-256 before parsing. New unknown source/units/format stops at retained FAIL.

F0 may inspect bounded first/last historical sample responses; it must not
pull the whole interval. No conversion or financial order is sent. This F0
execution was approved first. F1 remained conditional at that checkpoint and
was subsequently approved separately as recorded below.

Implementation uses `tools/q121_runtime/fx166_probe.py` with durable request
intents, create-only response custody and no automatic redirects/retries.
The registered two historical samples each span four hours, around the
opening/closing boundaries, not the entire study. Their response may contain
additional earlier buckets under the documented API convention; retain them
without promoting them to full-period coverage. Pure tests use only synthetic
bytes and do not spend an HTTP request. The new capture root is
`.maturin/q121-16-6/attempt-001/packet-b-fx-f0-01`; its scratch inventory is empty.

## Stage F1 - Historical Reference Pack, Subsequently Approved

Original conditional proposal, retained for chronology: only after F0 passes,
prepare exact URLs/date chunks and a total request bound
from the verified per-response limit. Proposed ceiling: <=96 requests,
<=16 MiB retained raw/normalized evidence, <=64 MiB scratch, <=900 s total,
one worker/RSS <=512 MiB. This is a ceiling, not permission to split around
source limits or to fetch an unregistered symbol. If verified limits cannot
cover the interval inside it, present the exact shortfall; do not enlarge it.

Actual subsequent owner grant is the tighter
[61-request manifest](packet_b_fx_f1_plan.json),16MiB retained/64MiB scratch/
900seconds/RSS512MiB, modeled close+1ms and max-age2hours, no retry/finance.
It was executed once; the earlier96-request proposal was not spent or reset.

Target one-hour reference observations, plus the separately required opening
boundary. Preserve all gaps, corrections, duplicate/conflict records and raw
time units. No interpolation, synthetic parity, nearest-future join or filling
missing early history. A daily-only source may support daily valuation but
cannot certify hourly decisions/risk/fee conversion.

For a candle reference, only the completed candle may be used. Actual API
retrieval time is the real archive availability; historical publication or
client receipt time is not inferred. If publication is absent, a proposed
modeled rule (completed candle +1 ms) and freshness ceiling (two hours) must
be approved **before** financial outcomes. Label the pack
`REAL_REFERENCE_PRICES_WITH_MODELED_AVAILABILITY`, not observed latency or
executable currency conversion. Open-hour OHLC cannot supply its later close.

## Admission, Oracle And Reuse

- Pin schema, quote direction, timestamp units, exact decimal rates, source
  revision and actual capture time. Reject nonpositive/nonfinite values,
  conflicting duplicates, reversed clocks, silently renamed USD/USDT or wrong
  product. If an inverse is needed, register exact inversion/rounding, not a peg.
- Literal conversion controls include 20,000 USDT at 0.98 USD/USDT =19,600 USD;
  a future 1.02 reference must not change the earlier conversion. Units matter:
  multiplying USD by USD/USDT is invalid, not a harmless inverse convention.
- Current APF FX guards own source/revision/as-of/staleness behavior. Qualify
  this pack through those guards and retain every excluded timestamp/reason.
- No backdating new source availability into an as-of study. The historical
  replay can use explicitly modeled availability only under its declared
  retrospective profile, not as proof the archive was known in 2022.
- After F1, present valuation coverage at every requested boundary and the
  independent native-currency funding/conversion plan. Missing coverage keeps
  the actual shared experiment held; no new optimizer is needed.

## Resource And Cleanup Plan

Use new ignored roots below `.maturin/q121-16-6/attempt-001/`, with an exact
source request/cost ledger. Proposed F0 retained <=4 MiB, scratch <=8 MiB;
F1 raw and normalized together <=16 MiB, not per file. Keep >=5 GiB disk reserve
plus the full prospective peak and >=512 MiB available RAM. Measure file entry
and directory allocation as well as body bytes.

Keep compact raw evidence needed to reproduce every admitted FX value and the
request/checksum/availability manifest; do not discard the only source witness
after using it. Remove only duplicated decode buffers/temp files after lossless
readback and host PID/FD/maps checks. No old market pack, artifact, receipt,
private alpha, environment, service or dependency cache is a cleanup target.

F0/F1 do not grant financial pilot/build/render/CI/release, make shared replay
ready, or close Q121-16.6. The
[composition gates](PACKET_B_COMPOSITION_AND_NEXT_ADMISSION.md) still apply.
