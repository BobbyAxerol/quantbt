# Q121-16.5 - Regular-File Guard And Pure Target Closure

## Result

**Approved narrow successor PASS.** The one previously failed compact-reference
case now passes with its original REGULAR_FILE expectation. Architecture PASS
with zero violations. Current pure target: **311 distinct PASS, zero FAIL,
zero NOT_RUN**, comprising310 reviewed reused results and **one fresh case**.
This is not311 newly executed tests, nor the310 guide requirement records.
Q121-16.5 itself remains OPEN.

The [proposal](COMPACT_REGULAR_FILE_SUCCESSOR_PROPOSAL.md) and
[executable registration](COMPACT_REGULAR_FILE_REGISTRATION.md) were approved
on12 November2026 (Asia/Saigon), following baseline `79dd6ca` and
[the historical oracle repair](COMBINED_COLD_ORACLE_TYPE_REPORT.md).
No earlier receipt, FAIL, JUnit, source artifact or scientific evidence changed.

## Fix And Qualification

`compact165_manifest.py:_read` now registers raw-descriptor cleanup, checks
`fstat(fd)` for a regular file **before** `fdopen`, and wraps with
`closefd=False`. ExitStack closes the stream before closing its descriptor;
type rejection or wrapping failure still closes the raw descriptor. No-follow
traversal, canonical paths, JSON/schema/hash checks and test expectations are
unchanged. No production/core/Rust/accounting change.

The original case covers invalid JSON/UTF-8/duplicate keys followed by a
directory reference. It now rejects the directory with the required named
error. Its setup/call/teardown all PASS and were durably recorded; exactly one
node was collected before fixtures. Full console and JUnit are retained and
hash-verified, not replaced by a summary.

Reuse is explicit:299 prior PASS have no changed codec dependency;11 codec
PASS cover the unchanged regular-file/path/schema/hash behavior or OS-level
no-follow rejection. Those11 are reviewed semantic-equivalence reuse, **not**
an unchanged dependency hash or fresh execution. The exact one-file source
delta and1283 source pins were authenticated before execution and after cleanup.

Native-import/execution/retained-read guards report zero violations. No
native/account/engine, source decode, financial facts, fees, clocks, tolerance,
output caps, build/network/optimizer/CI/push/release or16.6 activity occurred.

## Declared Certificates And Remaining Work

Seven existing declared-domain fits were reconciled for D01N/D04/D05/D06/D07/
D08/D09 with an authenticated diagnostic reference. Their statuses stay
**declared-only**: actual-source=false, complete-output=false and
native-authorized=false. This does not turn synthetic packet witnesses into
actual native execution or observed venue calibration.

Still open before combined G-native admission: transitive report/atomic
reason-source closure, complete failure/output bounds and the corresponding
whole-packet/native conformance. The broader parent/package/observed/calibration
disposition remains separate. Do not declare all Q121-16.5 PASS from this pure
target. Next work needs a fresh explicit admission; no retry/phase progression
was activated by cleanup.

## Resource And Evidence Receipt

| Measurement | Observed |
|---|---:|
| Single pytest case | 1 PASS in0.42s |
| Qualification including preparation/architecture | 2.3591643349500373s |
| Peak owned RSS | 36,700,160B (35MiB) |
| Host cleanup | 0.7058267869288102s |
| Final metadata allowance | 2s |
| Added conservative upper / forecast | 5.0649911218788475 /19s |
| Current source upper / cap | 842.1328800616669 /900s |
| Current90s grant upper / cap | 75.60550743283238 /90s |
| Native execution debit | Unchanged577.6772434144054s |
| Metadata forecast / actual logical / allocated | 2,916 /2,536 /4,096B |
| Combined retained / cap | 2,359,296 /2,359,296B |
| Phase nonraw / cap | 64,757,760 /100,663,296B |
| Scratch after cleanup | 0B |

New create-only evidence stream:
`.maturin/q121-16-5/attempt-001/g-oracle-type-01/regular-file-successor.jsonl.gz`.
Its eight lossless gzip members form an append-only SHA256 chain containing
intent, collection, three node phases, architecture/certificate references,
full console/JUnit/result and host cleanup/costs. Full-stream SHA256:
`8ce664d56495945330b2f491ed855c958cc23412389293d72aa90876ebbeb7cd`.
No overflow/truncation, extra retained block or cap increase occurred.

[Machine facts](compact_regular_file_result.json) and
[host cleanup](../../maintenance/Q121_16_5_COMPACT_REGULAR_FILE_CLEANUP.md)
record the exact custody/resource result. All old evidence/source/data/private
alphas/wheels/environments remain intact. Retained headroom is now **zero**;
14.39449256716762s of the90s grant remains, not permission for more work.

Final metadata-only custody/link audit PASS in0.957123s within the2s allowance:
1283source pins, five prior artifacts and36 transitive evidence hashes,
eight member hash chain, full console/JUnit/counts, scoped Markdown links/
anchors and whitespace reconciled. It did not rerun tests or execute an engine.
