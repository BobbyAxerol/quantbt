# WFO Source-Only Qualification

**Disposition: FAIL_RETAINED / WFO runtime HOLD.** The owner approved one
30-minute / 180-command-second source-only window on 13 November 2026,
16:46:00--17:16:00 UTC. The global 20:22:48 UTC deadline and every historical
N04/N05/runtime grant remain unchanged. No automatic successor is authorized.

## Completed Work

The acceptance harness now explicitly captures NumPy dtype descriptors rather
than omitting snapshot headers. Its separate, non-executable descriptor reader
preserves endian, itemsize, alignment, structured offsets/padding/overlap,
titles, nested/subarray shapes and supported typed metadata, including floating
bit patterns. Unsupported metadata fails closed; no pickle/eval or arbitrary
class restoration is used. This is not a reader for complete object graphs or
live snapshot pointers.

Independent source review found contradictory endian headers and malformed
descriptor kinds/hex payloads before qualification. These validators were
hardened and negative tests added before collection. The FullCodec integration
changes three lines in the research harness; production source, Rust,
accounting, objective, sampler, Ridge, default and package artifacts do not
change.

The new AST-only field inventory separates numeric buffers/base64, scalar
JSON, rows/evaluations, metadata/graph wrappers, snapshot owners, and exports.
It includes source identities and writer locations. Its complete-output flag
is deliberately false. **The actual-source integration of this inventory has
not passed qualification; no final field-table artifact was published.**

## Qualification And Failure

| Gate | Result |
|---|---|
| Collection |85 nodes collected, PASS |
| Existing installed codec/custody tests, rerun because affected |33 PASS |
| New dtype and real pure snapshot-header controls |41 PASS |
| New field-bound helper controls |10 PASS, 1 FAIL |
| Total actual executions |84 PASS, 1 FAIL; no additional reused-node sum |
| Source pins in command intents |917 |
| Standalone field-table publication |NOT_RUN after failure |
| Architecture |NOT_RUN after failure |
| Staging/native/account/optimizer/CLI/plot |NOT_RUN |

The failed node is
`test_actual_source_ast_report_is_private_json_and_never_complete`:
`equity.numeric_buffer_upper_bytes` is `None`, while the fixture assertion
requires 6,144 bytes (768 float64 values). The helper's conservative source
predicate searches `np.zeros((n, s), dtype=np.float64)` directly inside
`build_arrays`. Current production `build_arrays` instead delegates to
`build_market_arrays`, which contains that allocation and returns its market
arrays. The helper therefore leaves the field UNKNOWN.

This is an error in the newly authored source-proof matcher, not evidence of
wrong financial output, a changed dtype or an account failure. The first new
qualification failure stopped the lane as registered. **No post-failure code
repair, suite retry, analysis command, architecture run or financial execution
was made.** The FAIL receipt, console, JUnit, source/test bytes and prior
failures remain intact.

## Remaining Limits

The dtype controls pass within their declared schema; the whole WFO grant
does not. Existing 256 KiB financial / 2 MiB public-result storage reservations
are still not complete source-derived output bounds. Further unknown domains
are dynamic metadata/attachments, snapshot backing owners/graph wrappers,
full PNG/SVG/PDF bytes and complete graph reconstruction. A finite fixture or
passing dtype reader cannot close those domains by itself.

No truncation, audit omission, output-cap increase or scientific/accounting
waiver was used. P-EXEC's preceding source-header bound remains 216,819 bytes
within 262,144 bytes; its actual runtime is still NOT_RUN. Broader telemetry,
performance, source/data and release holds are unchanged.

## Resources And Custody

Two guarded commands took 3.652009 seconds total; host cleanup took 0.201482
seconds. A conservative additional 60 seconds is reserved for preparation,
read-only review, metadata and local commit, well inside 180 seconds. Peak
owned RSS was 146,026,496 bytes. The first read and every recorded action were
inside this grant's wall window; no old deadline was reset.

Host cleanup checked 171 PIDs, found zero busy owners, protected 10 retained
files and the 917 source pins, removed 655,360 allocated bytes with the same
observed filesystem free-space increase, and left scratch at zero. Only the
registered `scratch/wfo-source-01` was removed. All five exact-artifact
references rehashed identically, including both core wheel paths, sdist,
native wheel and the producer manifest. Existing environments/private data
were not changed. No background worker remains.

Receipts live in `.maturin/q121-16-8/attempt-001/wfo-source-01`; registration,
preserved original source/test, per-command pins/logs, JUnit and cleanup remain
retained. See [structured result](WFO_SOURCE_RESULT.json) and
[the immutable registration](WFO_SOURCE_REGISTRATION.md).

## Recommended Next Decision

Approve a separate narrow **source-only** successor, not runtime: trace the
actual `build_arrays -> build_market_arrays` call/return/allocation chain and
add a negative control for a missing/changed delegate. Keep all 84 PASS and
the FAIL; rerun only the affected bound controls, then publish the field table
and run architecture/cleanup if they pass. Suggested cap: 15 minutes wall /
90 command seconds, unchanged resources/output caps/global deadline, zero
staging/native/account/optimizer/build/network/CI/release. A new error stops.

Even a passing matcher does not by itself authorize WFO runtime: unresolved
complete-output domains must remain HOLD until actually proved or separately
reconciled by an explicitly approved contract. No additional authority is
assumed from this recommendation.
