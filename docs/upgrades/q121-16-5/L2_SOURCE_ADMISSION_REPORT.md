# Q121-16.5 L2 Source Admission

**CATALOG_SCHEMA_AND_ACCESS_VERIFIED / REPLAY_NOT_ADMITTED.**
This successor resolves the prior catalog-schema/access unknown, not the
snapshot/sequence/native/calibration gates. The previous truncated docs and
12-request grant remain unchanged. See [machine admission](source_l2_admission.json)
and [sealed queries](source_catalog_query_seal.json).

## Verified Primary Chain

The complete official OKX historical page retained in the previous grant names
the exact JavaScript asset read here. That asset identifies book modules `4`
(400 levels), `5` (5,000 levels), trades `1`, `SPOT` and `daily`. It is inspected
as text only; its UI POST/login/VIP routes were NOT called.

The earlier official API docs link the `python-okx` PyPI project. Its current
project metadata links `okxapi/python-okx`; the two complete SDK source files
establish `GET /api/v5/public/market-data-history` and parameters `module`,
`instType`, `dateAggrType`, `begin`, `end`, optional `instIdList`/`instFamilyList`.
AST/text inspection, not importing downloaded code, seals the exact three GET
queries before execution. All three return HTTP 200, JSON `code="0"` and
`ETH-USDT`/`SPOT` objects. No credentials, pagination or retries were needed for
these bounded three-day queries; that is not a universal access/entitlement claim.

Primary references: [official historical page](https://www.okx.com/historical-data),
[SDK public methods](https://github.com/okxapi/python-okx/blob/master/okx/PublicData.py),
[SDK route constants](https://github.com/okxapi/python-okx/blob/master/okx/consts.py).
Exact response hashes and retrieval times, not mutable branch URLs alone, are
retained in the machine admission. Local UTC retrieval, HTTP `Date` and provider
`ts` differ and are preserved separately; none is historical live availability.

## Actual Catalog Objects

| UTC book date / trade filename date | 400-level book, reported MB | 5,000-level book, reported MB | Trades, reported MB |
|---|---:|---:|---:|
| 2026-11-04 | 175.05 | 59.19 | 4.10 |
| 2026-11-05 | 200.07 | 65.60 | 4.05 |
| 2026-11-06 | 157.04 | 55.61 | 3.96 |
| 2026-11-07, trades only | not requested | not requested | 0.98 |
| Total returned | **532.16** | **180.40** | **13.09** |

The catalog uses `sizeMB`; exact byte length, rounding and MB/MiB convention
are not verified. These are advertised **compressed-file sizes**, not decoded
or retained-slice forecasts. The 5,000-level series is smaller: cadence,
representation/compression and completeness must be decoded before deciding
whether it substitutes for 400-level incrementals. More levels is not evidence
of equivalent update fidelity.

Book `dateTs` is UTC midnight. Returned trade file labels map to `dateTs` at
16:00 UTC on the previous day, consistent with a UTC+8 bucket convention; four
files are returned for the three-UTC-day query. Actual member event times are
still unverified. Do not offset epoch events or drop the Nov7 file as redundant
before decoding; it may cover the end of the Nov6 UTC interval.

## Six Fixed Cells

Each of Nov4/5/6 at 00:00 and 12:00 UTC retains the original half-open 180-second
scoring interval. **All six are CATALOG_PRESENT_REPLAY_NOT_ADMITTED.** No source
or date was replaced after observing output. For each cell, admission still needs:

- Valid snapshot at/before activation, all required updates and explicit
  bootstrap span. If the day archive starts after 00:00 or lacks a snapshot,
  the midnight cell is BLOCKED pending approved preceding source, not shifted.
- Actual snapshot/delta or absolute semantics, sequence/reset/gap convention,
  timestamp resolution, cadence, corruption and bounded-depth evidence.
- Decimal price/size units and historical instrument rules, or a separately
  declared modeled rules profile. Current instrument metadata is not history.
- Cross-stream trade ordering and aggressor semantics; archival download time
  is not exchange-to-client latency. No own-fill/queue/impact target is present.
- Sizes within eligible depth, stale/empty/truncated behavior, opening state and
  independent oracle; later native commands/fill support require separate pilots.

No ADP-L2 pack is yet certified. Category/schema/access and file metadata are
now supported; observed integration and empirical model calibration remain
`NOT_RUN` and `BLOCKED_MISSING_INDEPENDENT_TARGET`, respectively.

## Smallest Next Acquisition Proposal - Not Executed

Recommend **one-day source validation first**, not all six archives:
Nov4 400-level book plus Nov4/5 trade files, advertised total 183.20 MB. This
tests both midnight/noon source paths and the trade bucket boundary without
downloading the 5,000-level alternative or choosing favorable outcomes.

Proposed later grant: at most three exact archive GETs, no redirects/retries or
credentials, <=192 MiB per body and <=224 MiB cumulative, <=600 seconds download
time; oversize/unknown framing must be streamed under the same hard cap and
stop without a free retry. One worker/thread, RSS<=512 MiB, scratch<=512 MiB,
retained normalized evidence<=32 MiB, free disk>=5 GiB+512 MiB. Incremental
decode can inspect <=2 GiB uncompressed input, rejects unsafe tar/ZIP entries,
and stops if these caps cannot certify complete members. Preserve failed
responses/receipts. No native/account/optimizer/CI/release in that proposal.

Those limits are **prospective caps**, not measured expansion/runtime. Before
download, seal exact catalog URLs/hashes, decoder, CRC/checksum rules, capture
manifest, output limits and cleanup inventory. No provider checksum is present
in the catalog: local SHA/CRC validates custody/integrity, not independently
authenticated venue publication. Raw archive disposal after lossless normalized
readback would need explicit approval; no market data is deleted in this stage.
If this first day fails bootstrap/sequence/cadence, report the exact missing
source/contract rather than admitting the remaining four windows automatically.

The new metadata grant spent **7/8 requests, 130,018/2,097,152 body bytes**;
all seven bodies complete, zero archives/redirects/retries. One unused slot is
not transferred into archive or pilot authority. Historical 12 requests remain
separately charged. See [stage report](SOURCE_TRACE_REPORT.md) for tests and
cleanup; resource/metadata success is not whole-phase PASS.
