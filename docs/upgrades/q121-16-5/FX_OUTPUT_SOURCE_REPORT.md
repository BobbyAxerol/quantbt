# Q121-16.5 FX/Output Source Successor

**SOURCE IMPLEMENTED / PURE PASS / NATIVE NOT RUN / SIX SOURCE CASES HELD.**
This successor follows owner approval after the immutable
[cold design](FX_INVALIDATION_AND_OUTPUT_DESIGN.md). The
[admission](FX_OUTPUT_SOURCE_ADMISSION.md) governs source/pure work only.
[Machine facts](fx_output_source_result.json) and
[host cleanup](../../maintenance/Q121_16_5_FX_OUTPUT_SOURCE_CLEANUP.md) bind the
final source successor, not the historical compiled artifact.

## Implemented Scope

| Layer | Change | Qualification boundary |
|---|---|---|
| Python ingress | Derive `financial_fx_invalidation_v1` from `fx_invalidate`; reject noninteger/bool payload, unknown reason/currency, numeraire invalidation and unused fields | Cold ingress only; positive-only legacy requests keep their capability/default behavior |
| Rust source | Clear FX to missing, preserve typed source/revision tombstone, propagate through existing share valuation, reject old-witness resurrection | Source written; Cargo/native tests and wheel NOT_RUN |
| Ownership/rollback | Independent checkpoint validity; observation/frame/trace staged together, package metadata rollback on feedback failure | Source tests written, not runtime-certified |
| Public result source | Read-only `fx_validity_ids` and `fx_validity_metadata`, with explicit columns; preserve unsigned identities and all three clocks | Additive getter source, not an installed artifact claim |
| Cold money oracle | Keep posting order and before/after continuity; reconcile each fill's principal/base/fee multiplicity independently | Synthetic pure proof only; source/depth validation remains NOT_PERFORMED |
| Output admission | Typed full-output declaration plus separate codec arithmetic; unknown actual emitter/error/getter bounds stay HELD | No actual native emitter is registered; no supplied integers can certify a source case |

No endpoint, balance engine, valuation formula, fee, margin predicate, alpha,
liquidity rule, default clock, API0.4 or ABI0.5 is replaced. New semantics require
the explicit capability, not merely package version0.4.4. The prior exact wheel
does not acquire the feature because source has changed.

### FX Wire And State

`CarryEvent(kind="fx_invalidate", payload=(asset, reason_code), rate="0",
reference="0", law="per_period", fees=())`. Reasons1..5 are unavailable,
stale, source gap, conflict and explicit revocation. State applies at available
time, retaining economic/available/received times separately. A tombstone binds
source, sequence, revision and economic witness; a later publication of an old
quote cannot restore it. No synthetic zero FX, peg, future quote or liquidity
reset is introduced. Existing age equality remains valid; explicit revocation
does not wait for natural age expiry.

Current validity IDs have columns asset/event_id/source_id/source_sequence
(`uint64`); metadata has economic_at/available_at/received_at/revision/reason
(`int64`, reason0 means valid). Getters return immutable copies. Original events
and causal dependencies remain required provenance; current validity is not a
fabricated complete source/scheduler trace.

Read-only review caught two source hazards before qualification: direct share
revocation being overwritten by share-ratio refresh, and old package feedback
repopulating FX after a newer missing value. The successor keeps direct share
tombstones through refresh and a per-currency received emission frontier,
including missing values. Native emission vintages remain linked to exact
source event IDs; delayed packets cannot regress that frontier. Full received
risk packets retain the established FX authority. These are source fixes with
Rust regressions written, not a claim that native qualification has run.

### Ledger Golden And Negative Controls

Quote quantum0.01, base lot1, opening100000counts: buy1base at100quote with
fee0.0004 gives principal10000, fee4, terminal quote89996/base1. Quote principal
and fee legitimately share an operation and bucket. Separate postings must
remain distinct and contiguous; duplicate/missing/reordered/corrupt postings,
wrong operation/clock and offsetting corruptions must still fail.

The historical limited synthetic fixture merged principal and fee. Its exact
old source is retained; the successor fixture emits principal/base/fee separately
and the zero-fee control emits no fee posting. No real packet is rewritten.

### Output Certificate Limits

Schema `quantbt.q121165.full_output_bound.v1` binds request/artifact/descriptor,
components/results, retention/history, getter/alias roster, field bounds,
validity masks, codec and closed error schema. Fixed limits remain4MiB,
256arrays,256KiBheader and reserve9175040B. Array bytes, NPY headers, NPZ
members/directory, JSON/manifest/error and encoded bytes are separate.

Only a closed synthetic codec domain has conditional algebraic evidence. It is
not the reflective native packet writer and cannot admit a financial run. The
packet guard now reports caller integer-fit separately from complete proof;
actual requests remain HOLD_OUTPUT_BOUND. A declared over-cap verified synthetic
domain rejects; neither status measures actual W0/W1 output size. Unknown actual
retained keys and error/getter schemas remain genuine proof obligations.

61fills plus one reservation release fit the existing62-operation staging
limit;62fills plus release do not. This arithmetic does not guarantee an actual
sweep, prove atomic rollback of prior acceptance, or authorize trimming depth.
No history is enabled: the six existing descriptors still request none.

## Pure Evidence

| Suite | Parameter cases |
|---|---:|
| FX transport/content/capability/default compatibility |111|
| Independent ledger golden/corruption controls |47|
| Full-output structures/closed codec/limits |56|
| Harness path policy |4|
| Existing limited adapter |36|
| Existing packet/continuity/capture regression |55|
| Existing financial envelope contracts |84|
| Total |393|

Final command PASS:393cases plus9subtests, pytest12.77s; supervised wall
14.457956s, sampled owned RSS240611328B. Entry pins1164source files and verifies
121preserved predecessor files against `f357512`. No native import, financial
call, network or real payload open; imported core originates from this source.
16new Rust test functions are written and **NOT_RUN**, including source clocks,
freshness, tombstone/cache/derived shares, rollback, retries and checkpoint
ownership, delayed/no-change feedback and cross-numeraire risk dependencies.
These are not16executed Rust tests or a wheel certificate.

First pure command remains FAIL_RETAINED:288PASS/101FAIL/9subtests. Its new
harness incorrectly denied opening the `.maturin` directory ancestor while the
secure writer traversed to synthetic scratch. Original harness source, log and
JUnit remain. Successor permits directory traversal only, resolves `dir_fd`
file opens and keeps old payloads denied; four path-policy regressions PASS.
No engine/account retry occurred. Round02 already passed393cases/9subtests;
round03 resealed the final Rust source after the completed static review and
reran the same pure suite, not Rust. Total three-command pure wall43.120205s remains
within the separate600s source-test grant; old read/decompression debits do not
change. No speedup conclusion is derived from these test timings.

Machine receipts are under
`.maturin/q121-16-5/attempt-001/fx-output-source-01/{01,02,03}`. Source is sealed
per successor rather than reusing an old pin claim. All prior FAILs and receipts
remain unchanged. Historical payload custody is stat/reference-only in this
successor: no fresh byte-hash/decode certificate is claimed. Four delegates are
closed. Static review reports no remaining actionable finding in this narrowed
source scope; this does not establish compilation or runtime behavior.

Host cleanupPASS:171PIDs,1164source pins and142evidence files, zero busy owners/
hash mismatch. Only registered synthetic scratch removed (3989504logical bytes;
observed free-space increase7315456B). Scratch0; phase nonraw32862208B and
new lane4075520B at capture, below96/8MiB caps. Disk free12448735232B, inodes
6204041, availableRAM7615270912B. Later compact receipts add metadata only.
No source/data/artifact/environment/service deletion or fresh payload read.
Post-cleanup documentation links/anchors, module ownership/import boundaries
and whitespace gates PASS in1.507423s; named test/static command subtotal
44.627628s. Current source1164pins reverified and scratch remains absent.
Receipt: `.maturin/q121-16-5/attempt-001/fx-output-source-01/static-exit.json`.

## Remaining Work

Six real-source descriptors remain HELD; strict observed admission remains0/6.
No account, native import/build, retained checkpoint/source decode, download,
optimizer, CI, push, release or Q121-16.6 was authorized. Source implementation
is not observed integration, fill support or calibration acceptance.

Next separately admitted work: bounded derived-checkpoint cause/key/density
inventory; actual emitter/error/output certificate and source-fill joins; Rust
tests/build/exact-wheel qualification; only then separately approved pilots.
