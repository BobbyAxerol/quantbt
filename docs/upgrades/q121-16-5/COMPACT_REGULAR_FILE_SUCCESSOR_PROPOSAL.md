# Q121-16.5 - Compact Reference Regular-File Guard Successor

## Status And Finding

**PROPOSED; separate owner approval required.** The
[oracle repair](COMBINED_COLD_ORACLE_TYPE_REPORT.md) now passes D04 and all
financial-golden controls. The only current311-node failure is the last
compact-reference test: wrapping a directory with `os.fdopen` fails before the
explicit regular-file check and yields UNREADABLE instead of REGULAR_FILE.
Directory rejection itself works. No code/fixture change or retry followed
the failed gate.

## Recommended Scope

1. Move/check `fstat(fd)` regular-file validation before stream wrapping and
   retain correct descriptor ownership/close on rejection. Preserve no-follow
   traversal, schema/hash/path rules and rejection of every nonregular source.
   Do not relax the test or accept a directory/symlink to obtain PASS.
2. Authenticate/reuse310 source/dependency-matched PASS; run only the one
   failed case on fresh source. Preserve its malformed-JSON/schema checks and
   exact REGULAR_FILE expectation. Only after PASS run architecture, truthful
   declared-certificate reconciliation, custody and cleanup.
3. Stop at a new failed sealed gate, no automatic repair/retry. Keep every old
   receipt and cost. Actual reason-source/native/observed obligations remain
   separate even if this completes the pure target union.

## Conditional Admission

Grantupper70.540516/90s leaves19.459s, source837.067889/900s. Combined retained
2,355,200/2,359,296B leaves exactly4KiB. No new time or output/retained-cap grant
is implied. Before running, demonstrate a lossless **single-block append-only
successor metadata stream**: durable fresh intent/source delta and collection,
the single case outcome/full console/JUnit, architecture/certificate references
and cleanup/cost records, preserving all original artifacts. Exact executable
recipe may be pinned in the successor registration rather than duplicated in
the4KiB stream. This concerns test metadata, not financial-output formats.

Only launch if the complete metadata/time forecast fits; otherwise HOLD before
execution and report the exact need. Preserve unexpected full overflow in
scratch without truncation or deletion-to-PASS. One worker/thread, RSS512MiB,
scratch32MiB/phase96MiB, disk5GiB+512MiB/RAM512MiB reserve unchanged. Exact
ignored scratch only disposable after host ownership/hash checks.

No core/Rust/engine/account/native, financial facts, fees, clocks, tolerance,
market decode, build/network/optimizer/CI/push/release or phase16.6 changes.
