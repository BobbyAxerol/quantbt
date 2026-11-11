# Exact Trade Scientific Text And Cold Recovery

The original full-decode FAIL is retained. It completed4,581,319book rows and
gzip CRC, then stopped on trade row57, native size `1e-06`. Diagnosis retains
the exact CSV line and charges65,536additional decompressed bytes. No source
data is corrupt merely because the initial parser rejected a valid notation.

The additive CSV dialect accepts positive finite native decimal/scientific
ASCII text using `Decimal` exactly, bounded text/exponent length, without float
conversion, quantization, canonical rewriting or changed units. `1e-06` has
exact ratio1/1,000,000. Nonfinite, zero/negative amounts and malformed values
still fail. Book parsing, fees, models, engine/accounting and defaults unchanged.

Recovery does not rerun the book-state scan. Reuse the saved book source
summary/CRC/conditional bootstraps; byte-compare both saved lossless book slices
against the unchanged raw archive prefix through their highest source row.
Reading that prefix is charged decompression, not a claimed second whole-book
CRC or financial replay. Process the two trade members fully with corrected
notation, CRC and lossless output readback into new successor files. Do not
overwrite the original empty trade slices, FAIL result or source snapshots.

The2GiB lifetime decompression budget subtracts old charged1,155,219,456bytes,
diagnosis65,536bytes and another conservative1MiB fixture allowance. The remaining
budget covers prefix verification, both27MiB trade members and normalized
readback; it is not reset per command. Offline600seconds includes all old
failed work/diagnosis and successor tests. No new HTTP/account/native/optimizer.

Prefix verification is only a byte-level source oracle. Historical framing,
missing source sequences/rules/receive clocks, midnight bootstrap and stream-tie
limitations remain, so recovery cannot promote either window to strict replay.
