# Checkpoint Metadata Schema Successor Result

12 November 2026, Asia/Saigon. **APPROVED_NARROW_SCOPE_PASS.**
[Registration](CHECKPOINT_METADATA_SCHEMA_SUCCESSOR_REGISTRATION.md),
[machine facts](checkpoint_metadata_schema_successor_result.json),
[host cleanup](../../maintenance/Q121_16_5_CHECKPOINT_METADATA_SCHEMA_SUCCESSOR_CLEANUP.md)
and [phase](../../../upgrade/implement.md#q121-16-5).
The metadata mapping/admission/pure task is complete, not whole-phase16.5.

## Corrected Contract

Only quantbt.q121165.normalized_read_execution_result.v1 is accepted. Its
delta_pins map must be present, bounded and contain valid hashes/header;
evidence_pins is not a fallback. The adapter still authenticates metadata,
journal chain, window/old builder identity, source-row lineage and references.
No old receipt, data/reference or source clock was changed to fit the adapter.

Three existing research files changed: metadata reader, its synthetic tests
and closed harness selector; one context and registration added. Production,
Rust, accounting, matching, risk, fee, funding, clock, endpoint, defaults,
frozen getter roster and publisher remain unchanged. No actual payload byte
hash, read/decode/scanner, native import/staging/account/build or network call.

## Sealed Metadata Admission

Entry is create-only at
`.maturin/q121-16-5/attempt-001/checkpoint-schema-successor-01/entry.json`.
Its checkpoint_inventory.admission is bound by SHA256:
`d1c47fadd5b856fc6c2413c0e73888e50ec9c9dd841818174528152ecebe5f8d`.
Source seal1,220pins;99predecessor/metadata hashes,43plain metadata files and
924historical file stat identities reconcile. Four payload files are checked
by canonical path/type/size/stat only; mode/stat custody is checked at exit.

| Window | Checkpoint encoded B | Declared expanded B | Historical rows | Bootstrap B |
|---|---:|---:|---:|---:|
| W0 |399,111 |5,875,250 |10,629 |218 |
| W1 |434,062 |6,492,658 |11,387 |21,603 |
| Total |833,173 |12,367,908 |22,016 |21,821 |

These values come from authenticated historical metadata, not a fresh payload
scan or checksum/CRC certificate. The retained payloads were not opened.
decode_authorized=false, native_authorized=false and actual_source_certified=
false remain explicit. Current read intents/reservation are0. Retained keys/
tombstones, timestamp groups, invalidation dependencies, arrival eligibility,
shifted fanout and actual getter/output-byte terms remain UNKNOWN.

## Actual Pure And Architecture Results

Fresh guarded collection **485 primary cases across12files PASS**; full sealed
execution **485primary +16additional subtests PASS**,0fail/skip/NOT_RUN.
There are501passed call records, not501distinct primary cases. Old375PASS is
historical and is not added to485. This is the registered pure suite, not every
QuantBT endpoint/test or an installed-wheel certification.

| Scope | Fresh primary PASS |
|---|---:|
| Previously registered FX/getter/codec/oracle/default/custody suite |375 |
| Checkpoint immutable admission/window/ref/budget contract |46 |
| Metadata allowlist/stat/hash plus new V1 end-to-end fixture |19 |
| Synthetic preparation journal/checkpoint progress regression |45 |

The new metadata fixture exercises complete prepare(), seven allowlisted JSON
reads, a STARTED/SEALED chain and four stat-only files. Fake payloads are not
valid gzip/bootstrap JSON; builtins.open/io.open/os.open, including dir_fd,
reject byte opens of them. Wrong schema, absent/renamed delta_pins, malformed
hashes, changed metadata bytes and a rehashed broken chain are rejected.
Detached map, canonical identity, no permission escalation and UNKNOWN terms
are covered. Static review corrected three expected-message regexes before
sealing; no post-failure code repair or retry was needed in this successor.

Architecture ownership/import/size gatePASS,0violations; no threshold change.
All worker boundary/IO/native guards remain active, with0denials/violations,
native imports/financial calls/retained payload opens. Synthetic progress tests
may encode/decode their own scratch fixtures; actual inputs remain untouched.

## Costs And Operational Cleanup

Baseline94ccdaf. Collection1.986852s, pure18.607328s (pytest16.75s),
architecture1.419246s; peak sampled owned RSS245,641,216B (234.26MiB), below
512MiB. This is qualification cost, not a matched product speedup benchmark.
Pre-cleanup172.698709s includes carried150.206862s upper debit and sealing;
30s cleanup/static/metadata allowance yields **202.698709/600s upper debit**,
not elapsed benchmark time. The initial cleanup exec wait was1.001352s;
full cleanup elapsed time was not instrumented and is covered by the30s
allowance, not presented as a measured cleanup duration.

HostcleanupPASS:159PIDs/0busy owners;1,220source pins and15current evidence
files checked before/after deletion. Historical hashes/stats remain intact.
Only registered synthetic scratch removed; observedfree **+6,778,880B**.
Receipt legacy removed_logical_bytes=3,817,472B means allocated st_blocks,
not logical length or a second reclaimed-space measurement. At cleanup:
scratch0, five source lanes combinedretained3,035,136B, phase nonraw48,631,808B,
diskfree12,199,976,960B, inodes6,203,088, RAMavailable7,151,595,520B. Later compact
metadata is additional; unchanged4MiB/96MiB caps remain satisfied. Reviewer closed.
All priorFAILs, source/Git, data/alphas/artifacts, env/cache and services stay.

## Disposition And Next Decision

The approved narrow task and preparation/pure gates close. Q121-16.5 staysOPEN:
six actual cases NOT_RUN/full-output UNKNOWN_HOLD. No observed liquidity,
calibration, economic edge, native artifact or whole-guide PASS follows.
Old normalized-read556.990146s, decompression1,806,944,841B, native45/64 and
broad historical account calls NOT_INSTRUMENTED remain unchanged.

Next separate approval is the bounded checkpoint reader/inventory package in
[admission section7](ACTUAL_EMITTER_AND_CASE_ADMISSION.md#7-separately-approved-derived-checkpoint-admission):
qualify reader/scanner on synthetic fixtures before opening exactly two saved
checkpoints and their bootstrap sidecars. Proposed2checkpoint intents/16MiB
aggregate expanded reservation/120s/RSS512MiB remain unactivated. Preserve
old read/debit costs; require raw/encoded hashes, CRC/EOF, identity/row/lineage
checks and no retry. Future reservation would reach1,823,722,057B upper debit;
exact checkpoint completion would reach1,819,312,749B. No raw-archive reread or
native execution is included. Unknown/over-cap terms keep their casesHELD.
No16.6, CI/push/release is authorized or performed by this result.
