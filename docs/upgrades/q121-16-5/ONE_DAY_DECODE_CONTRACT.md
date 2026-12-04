# One-Day Archive Decode Contract

Frozen after prefix inspection, before the full scan. Source samples bind
`.maturin/q121-16-5/attempt-001/one-day-source-01/inspect/result.json`.
Book member is flat UTF-8 JSONL with `instId,action,ts,asks,bids`; native rows
contain three strings. Trades are UTF-8 CSV with exact header
`instrument_name,trade_id,side,price,size,created_time,source`.

`ts`/`created_time` are interpreted as integer epoch milliseconds in this
explicit profile; values outside the acquired calendar neighborhood are errors,
not automatically re-scaled. Preserve the native texts, opaque third level
field and trade `source`. Price is native USDT/ETH, quantity native ETH as the
SPOT instrument identity implies; historical tick/lot/eligibility rules remain
unqualified. No quantization, fee, queue, received clock or publication inference.

## Ordered Facts And Conditional Reconstruction

Validate all rows, native nonnegative decimals, sides, duplicate price keys,
timestamp/ID order and calendar bounds. Track snapshot/update counts, depth,
integer-millisecond interval frequencies and actual sequence-field presence.
If source sequence is absent, report `SOURCE_SEQUENCE_NOT_PROVIDED`; never
substitute row ordinal or millisecond gaps for exchange continuity.

A diagnostic state may apply snapshot replacement and absolute size updates
(zero deletes) under `ARCHIVE_ROW_ORDER_ABSOLUTE_V1`. This is a declared
interpretation of the observed samples, not a verified live-channel contract.
Keep at most20,000known levels per side, failing rather than silently trimming.
Derived bootstrap is named DERIVED, references the original snapshot/processed
prefix, and uses only rows timestamped <=cutoff. It is not a provider snapshot,
current historical rule witness or a proof of unseen/truncated depth.

For each fixed180second cell, retain exact original row text plus source member
and row ordinal in deterministic gzip JSONL, and a separate conditional bootstrap.
No event at/after the end becomes an in-window fact. Preserve the first closing
boundary witness separately. Ties within a stream retain source order; ties
across book and trade files remain UNRESOLVED, with no fabricated joint clock.

Midnight cannot use the first snapshot at +3ms as an opening state at0.
Later cells can have a conditional reconstructed prefix but cannot receive a
strict sequence completeness certificate when source sequence is missing.
No gap healing, forward fill, new date, native run or financial decision.

## Integrity And Budgets

Consume every member to EOF, validate ZIP CRC and gzip trailer, and reject unsafe
container metadata. Entire book member declares1,153,828,899bytes; trades declare
27,693,813 and27,742,147bytes. Their sum1,209,264,859 plus container overhead,
212,992inspection bytes and a conservative1MiB synthetic-test allowance fits
the2GiB cumulative decompression cap. The full scan receives only the remainder.
Guard commands remain inside600offline seconds; no extra HTTP.

Compressed normalized facts are hard-capped at24MiB combined, leaving8MiB of
the32MiB evidence cap for sources seals/docs/tests/logs/metadata. Raw source is
preserved and counted separately in the approved512MiB source+temporary bound.

All three earlier HTTP captures have Content-Length but did not record
Transfer-Encoding. Preserve `FRAMING_WITNESS_MISSING`, not an assertion of
corruption or absence. The fixed reader and synthetic regression cannot
retroactively qualify those headers. File lengths/hashes and real container
CRC/coverage are checked independently; no network retry is permitted.
