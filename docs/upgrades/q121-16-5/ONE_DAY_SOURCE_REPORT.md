# Q121-16.5 One-Day Source Validation

**BOUNDED SOURCE VALIDATION COMPLETE WITH REPLAY BLOCKERS.** All three captured
containers have validated CRC/trailers. This is not HTTP-framing certification,
native execution, empirical calibration or whole-phase PASS.

## Scope And Provenance

Baseline `460a42b`, branch `feat/v1.2.1-economics-apf`.
[Admission](ONE_DAY_ACQUISITION_ADMISSION.md) and
[exact source plan](one_day_acquisition_plan.json) freeze book400 for Nov4 and
trade files labeled Nov4/5, from the already observed ETH-USDT catalog.
Two fixed Nov4 cells: `[00:00,00:03)` and `[12:00,12:03)` UTC. No additional
date, archive, provider, optimizer or financial route is authorized.

Acquisition, container integrity, source schema/coverage and native replay have
separate dispositions. Archive download timestamps are not historical receipt
or publication timestamps. Local SHA256/CRC does not authenticate a provider
publication signature. Raw public prices/orderbooks are not strategy code.

## Work And Gates

| Work | Evidence | Limitation |
|---|---|---|
| Transport/container guards | Final23 pure tests PASS; earlier15/17 revisions retained | Synthetic checks, not real archive coverage |
| Acquisition | Three GETs,192,098,712bytes,527.374s; payload lengths/hashes/headers retained | Original reader did not record Transfer-Encoding; framing witness missing |
| Containers | Full gzip trailer and both ZIP CRC checks PASS | Local integrity, not authenticated venue publication |
| Source decode |4,581,319book rows and984,164trades parsed | Source sequence and historical receive/rules absent |
| Recovery | Exact scientific text,22,016book rows matched to raw prefix, both trade slices lossless | Original parser FAIL kept; no book-state replay or HTTP retry |
| Financial/native | NOT_RUN, allowance0 | No account/fills/calibration/phase16.6 |

Expected source output includes raw member/row references, exact native decimals,
timestamp units and bounds, bootstrap at/before activation, actual update
representation/cadence, sequence/reset/gap status, depth and trade bucket
coverage. Missing source clocks and cross-stream tie ordering stay explicit.

## Actual Sources And Integrity

| File | Captured bytes | Parsed member bytes | Full integrity |
|---|---:|---:|---|
| Nov4 book400 |183,548,656 |1,153,828,899 |gzip/tar stream PASS |
| Nov4 trades |4,302,491 |27,693,813 |ZIP CRC PASS |
| Nov5 trades |4,247,565 |27,742,147 |ZIP CRC PASS |

Exact URLs, SHA256, headers, requests and source references are in
[machine result](one_day_source_result.json) and the ignored lane
`.maturin/q121-16-5/attempt-001/one-day-source-01`.
All three are HTTP200 captures with bytes equal to their recorded Content-Length.
Original Transfer-Encoding was not retained: preserve `FRAMING_WITNESS_MISSING`,
neither claiming conflicting framing existed nor inventing its absence.
The corrected reader rejects ambiguous framing; cold tests do not rewrite the
original receipts. ETag remains opaque, not an assumed provider MD5 certificate.

Provider `sizeMB` display agrees with rounded MiB for these three objects,
not decimal MB. This sample comparison is not a provider-wide unit guarantee.
HTTP Date/cache metadata, Last-Modified and local retrieval times remain separate;
none supplies historical live receipt time or measured network latency.

## Book Facts And Clocks

- 96 snapshots, 4,581,223 updates, 4,581,319 total rows. First event
  `2026-11-04T00:00:00.003Z`; last `23:59:59.986Z`, zero timestamp regressions.
- Every row has exactly `instId,action,ts,asks,bids`; no `seqId`, `prevSeqId`
  or checksum field in any of the4,581,319records. Row order is not a substitute
  for source sequence. Missing-event continuity cannot be certified.
- Observed consecutive timestamp intervals: min10ms, p50=10ms, p95=60ms,
  p99=130ms, max1,620ms, nearest-rank over4,581,318intervals. These are archive
  event intervals, not latency. A long interval does not prove an outage or
  demonstrate no intervening venue activity.
- Conditional snapshot/absolute-update reconstruction retains400levels per side
  throughout this file. That does not establish hidden/out-of-band depth or
  venue queue eligibility. Exact native price/quantity strings remain unchanged.

## Fixed Cell Results

| UTC interval, Nov4 | Book rows | Trade rows | Opening evidence | Status |
|---|---:|---:|---|---|
|00:00-00:03 |10,629 |1,085 |No snapshot at/before0; first snapshot+3ms |NOT_REPLAY_ADMITTED |
|12:00-12:03 |11,387 |1,526 |Provider snapshot11:45:00.002; archive prefix through11:59:59.962 |CONDITIONAL, NOT_REPLAY_ADMITTED |

The noon snapshot is an actual provider snapshot at source row2,254,268.
The saved as-of12:00state is **derived**, not a provider snapshot timestamped
12:00. Its complete archived prefix remains in the protected raw file; no
future row was used to produce it. Rebuilding that state from row order still
depends on the declared absolute-update interpretation and unverified source
completeness. No replay/order was run with it.

Both cells retain closing witnesses strictly outside the half-open interval:
00:03:00.093 and12:03:00.002. They are not in-window market facts. Cross-stream
equal timestamps have no recorded common receive/sequence frontier; tie order
is unresolved. Historical tick/lot/eligibility, live receive clocks and original
HTTP framing also remain unqualified. All six registered windows still have
zero strict replay admissions; four windows on other dates were not acquired.

## Trades And Exact Notation

| Filename date | Rows | Actual UTC bounds | Scientific-text rows |
|---|---:|---|---:|
|Nov4 |492,149 |Nov3 16:00:00.114 - Nov4 15:59:59.568 |2,876 |
|Nov5 |492,015 |Nov4 16:00:00.138 - Nov5 15:59:59.990 |2,018 |

Both files have zero timestamp regressions and zero nonincreasing trade IDs,
including their file boundary. This does not independently prove complete
venue trade coverage. Filename dates are UTC+8 buckets, not offsets to add to
native epochs. Native `side` and `source` are preserved; aggressor semantics
are not assumed.984,164public trades are **not**984,164hypothetical own fills.

Original decode stopped at CSV row57 on size `1e-06`. The
[recovery contract](ONE_DAY_TRADE_RECOVERY_CONTRACT.md) adds exact positive finite
scientific text parsing using `Decimal`, without floats, rounding, units changes
or raw rewriting.4,894rows use scientific text. Recovery reused the successful
book scan and byte-compared all22,016saved book rows against545,275,904bytes of
raw prefix. Both successor trade outputs passed lossless raw-row hash readback.
No whole-book state scan, optimizer, account or HTTP request was repeated.

## Tests, Failures And Scope

Final unique tests:23source/container +18decode/recovery =41PASS, no skip,
failure or core/native import.84test-method executions include overlapping
historical source revisions, not84unique domain/native cases. No old24+8cold
tests or parent/package native witnesses were rerun.

The original full decode FAIL and pre-recovery source bytes remain immutable.
Two subsequent wrapper launches stopped before a worker started because the
manual diagnosis had intent/result but lacked the common receipt. That receipt
was reconciled to its actual completed result; both wrapper failures remain in
`recovery-launch-wrapper-failures.json`. No attempted worker/HTTP/account was
invented. The successful successor does not relabel those failures PASS.

## Resources And Cleanup

Three GETs maximum, <=192MiB/body/224MiB cumulative, <=600seconds acquisition;
offline work <=600seconds, aggregate attempted decompressed bytes<=2GiB.
One worker/thread, owned RSS<=512MiB, protected raw+scratch<=512MiB, normalized
facts/preparation evidence<=32MiB, free disk>=5GiB+512MiB.

Recorded offline command/diagnosis time includes failed work; see the machine
result. Full failed decode222.713s, recovery18.044s, controlled peak sampled
owned RSS70,983,680bytes. Acquisition timing is network-bound, not a QuantBT
engine performance benchmark. Cumulative charged decompression1,765,380,253bytes
includes inspection, failed decode, diagnosis, prefix verification, readbacks
and conservative synthetic-fixture allowances, below2,147,483,648bytes.

Only registered inactive temporary scratch is disposable after host/custody
checks. Raw192,098,712bytes remain protected: disposal was not granted.
Normalized compressed source facts are below1MiB; source/metadata retention
and actual free-space changes are recorded in
[cleanup](../../maintenance/Q121_16_5_ONE_DAY_SOURCE_CLEANUP.md).
All previous evidence/source/artifacts and the owner's unrelated plan hunk stay.
No push/build/CI/release, private alpha or financial/source-account mutation.

## Recommended Next Decision

Do **not** bulk-download two more days of the same format to repair absent
sequence fields. First approve an explicit **vendor archive row-order profile**,
including snapshot/reset, unknown-gap/depth/staleness and stream-tie policies,
with scoped observed-data claims; or provide an independently sequenced pack
when strict feed continuity is required. Midnight may only use a separately
approved wait-for-first-snapshot policy, preserving the original scoring
interval/unavailable3ms, never backdating the +3ms snapshot.

Parent/package synthetic conformance can be prepared independently; no missing
L2 pack should be used to block those unrelated financial proofs. Native pilot
counts, tasks/fills, any source acquisition or profile activation still require
their own admission. No own-order target exists for queue/impact/live-latency
calibration. Q121-16.5 remains OPEN;16.6 is not activated.
