# Joint Long Output - Opt-In Archive V2 Source Contract

## Authority And Boundary

The preceding goal turn made progress: commit `d809979` freezes all five long
requests and records a source-proven V1 header blocker. Continue under the
[full completion authorization](COMPLETION_EXECUTION_CONTRACT.md), not the
expired input-preparation grant. This package is source/cold only: no native
import, account, optimizer, build, download, CI or release.

Implement an explicit archive V2 entry using the existing capture/getter,
audit-column, primitive-array, packet-chain and custody authority. Do not
duplicate the financial engine or switch schemas implicitly in the V1 reader.
Keep V1 default signatures/schema/limits and individual packet limits unchanged.

## Lossless Encoding

After the existing complete tree capture, encode its entire JSON tree as an
explicit `utf8-json-v1` metadata value in bounded primitive uint8 chunks.
The small root descriptor binds encoding, decoded metadata byte count, shape,
hash and every chunk. The same reader reconstructs all original fields before
the existing object/array/audit validation. Lists of issues, reasons, exceptions,
all null masks and both histories remain present. No hidden field projection.

Each packet still has at most 256 arrays, 256 KiB combined header/record and
4 MiB decoded/encoded payload. Global intent/manifest/root descriptor/COMMIT
still fit 256 KiB. Segments remain chained, create-only and independently
hashed, with strict no-orphan/no-reused-reference checks. V1 rejects V2 and
V2 rejects V1; callers choose the format explicitly.

V2 separates finite account decoded-aggregate admission from the shared
per-blob limit: allow an explicitly requested decoded aggregate up to 512 MiB,
with the default still 128 MiB. Encoded aggregate/store remain at most 128 MiB,
metadata at most 64 MiB, at most 1,024 segments and 1 MiB primitive chunks.
These are storage-format ceilings, NOT proof that any long financial request
fits or that whole-result RSS fits 2 GiB. Native observation budgets remain
unchanged and require separate source/count qualification. No long finance is
admitted by a successful codec test.

Keep full supplied exceptions and getter-error references uncertified. On
overflow/capture/publication failure preserve intent, completed chunks and
failure metadata, with no COMMIT and original-owner retention required.
Only a sealed, pinned, complete readback can establish storage custody; it
does not establish accounting or scientific superiority.

## Source And Cold Gates

Prove exact V1/V2 decoded parity including i128, float bits, negative zero,
NaN payloads in numeric arrays, empty/Fortran/noncontiguous/big-endian data,
nullable strings, future metadata and all capture-error/exception fields.
Reproduce the real root-header growth pattern without finance and show V1
rejects while V2 retains every row. Exercise decoded aggregate above the old
192 MiB cap using authored repeated immutable data with full cold readback.
Test malformed metadata encoding/dtype/length/schema/duplicate JSON keys,
tampering, orphan/reused segments, limits, overflow, create-only and unsafe
paths. Existing V1 tests must remain current, not just an API smoke test.

An independent read-only emitter review may refine generated-event bounds in
a disjoint report; it cannot grant accounts or certify a budget from forecasts.
Seal source only after all source writers finish. Report current test nodes
and historical failures separately. Run architecture after pure tests.

## Prospective Budget And Cleanup

Opening read November 14, 2026, 21:41 UTC; hard wall 22:21 UTC. New source
commands at most 600 seconds combined, each at most 180 seconds; one worker
and one numeric thread, RSS at most 512 MiB, scratch 64 MiB, new retained
16 MiB, disk reserve 5 GiB plus 80 MiB forecast and RAM available 512 MiB.
All old costs/evidence/deadlines remain. Source editing/review is within wall
time; full native/build qualification remains a separate prospective lane.

Use only the registered ignored `joint-archive-v2-source-01/scratch/pytest`
and its three empty standard sibling roots for tests. Retain source pins,
JUnit/logs/node inventories/FAILs, full authored output and exact existing
native wheel; clean only inactive synthetic scratch after host PID/hash checks.
No broad cache, data, evidence or environment deletion. If a new failure
occurs, retain its receipt and document a narrow successor before continuing.
