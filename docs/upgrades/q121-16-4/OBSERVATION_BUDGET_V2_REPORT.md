# Observation Budget V2 Local Qualification

Status: LOCAL_OBSERVATION_BUDGET_V2_QUALIFIED / CLEANUP_PASS / PARENT_PHASE_OPEN.
Scope is the [owner-approved local extension](OBSERVATION_BUDGET_V2_ADMISSION.md),
not the long campaign, all Q121-16.4 families, remote matrix or publication.

## Behavior And Compatibility

`FinancialObservationPlanV2` is an independent frozen input record. It permits
2..200,000 snapshots and 1..2,000,000 conceptual cells. V1's fields, defaults,
pickle reconstruction, lowering and literal canonical request/envelope hashes
remain unchanged; its ceilings stay 100,000 / 1,000,000. Observation output is
still schema 1. The collector and accounting/valuation/scheduler owners are
shared, with a private per-owner cell budget copied at checkpoint, not a global
cap increase or a second financial engine.

Typed envelopes require `financial_observation_budget_v2` in addition to the
existing output capability. Direct legacy-component V2 calls also require the
compiled budget-schema constant 2 and output-schema constant 1. Exact prior
wheel V5 accepts V1, rejects V2 at public preflight without executing, and
rejects a bypassed raw-FFI V2 plan before creating an account. A package version
alone does not imply this capability.

## Measured Evidence

All receipts below are retained under `.maturin/q121-16-4/attempt-001/`.
Counts overlap between focused and regression commands and are not added as
distinct cases.

| Receipt | Result | Scope |
|---|---|---|
| `observation-v2-python-contract-01` | 313 PASS | Legacy canonical identities, exact types, cap/clock errors, frozen ownership, copy/pickle, old/new fake-wheel handshake and grant bookkeeping. |
| `observation-v2-rust-observations-01` | 11 PASS | Six new and five existing native observation cases; exact 200,000-row capture, cells, retention/accounting/clocks, fork/reset and incomplete-output poisoning. |
| `observation-v2-native-build-01` | PASS, 178.441 s | Offline non-profiling release native artifact, pinned Rust inputs, one Cargo job. |
| `observation-v2-stage-01` | PASS | Exact wheel member extraction; no site-packages modification. |
| `observation-v2-public-budget-01` | 108 PASS | Actual public direct/envelope/mapping, score/compact/audit, V1/V2 buffers and accounting, callback, mutation and complete maximum-sized output. |
| `observation-v2-previous-wheel-01` | PASS | Real retained V5 artifact compatibility, not merely a fake module. |
| `observation-v2-native-regression-01` | 2,874 PASS | Account/carry/product/risk/order/liquidity/algorithm/package/family Python-native suites and cold contracts. |
| `observation-v2-rust-account-regression-01` | 503 PASS, 0 ignored | Complete engine Rust unit/integration/doc-test command; includes the 11 observation cases, not 11 additional cases. |
| `observation-v2-composed-accounting-01` | 3 PASS | Additional score/compact/audit V1/V2 control with actual recorded fill, fee, frozen funding entitlement and opening principal/interest. |
| `observation-v2-static-01` | PASS | Module architecture/import boundaries, named documentation links/anchors and whitespace. |
| `observation-v2-readback-01` | PASS | 6,057 production hash checks, 2,633 protected prior retained files and original 16-session pilot ledger. |
| `observation-v2-restoration-contract-01` | 7 PASS | Five new fake-wheel custody cases plus two existing grant cases; restore, stale artifact/source rejection and no implicit receipt overwrite. |
| `observation-v2-restoration-exact-01` | PASS | Exact real-wheel restoration after cleanup, unchanged sealed candidate/member hashes; no native execution or rebuild. |

JUnit union is **2,895 distinct Python cases**, with no failures/skips; complete
Rust regression has **503 cases**, with no failures/ignored cases. These are
deduplicated within each language, not summed repeat command counts. The final
three composed cases only add a new test function; AST readback verifies all
previously executed functions in that file are unchanged. Runtime source is
identical across the passing receipts and the artifact's Rust source manifest.

The public maximum-size control retains exactly **200,000 snapshots and
2,000,000 conceptual cells**: each row has one balance, no positions, one
account, seven FX slots and one mark slot. All NAV observations equal 1,000;
no optimizer, trading strategy or long economic campaign is represented by
that stress control. Its command peak owned RSS is 861,691,904 bytes
(821.77 MiB), below 2 GiB. It validates capacity and immutable output lifetime,
not economic benefit or a universal performance speedup.

Literal mixed financial control preserves NAV 1,192, capital pre/post rows,
interest/receivable counts, positions and every observation buffer across V1
and V2. A deliberately exhausted post-commit cell budget retains the accepted
capital and accrued interest while reporting incomplete history. Rust checks
rejection without appending a partial row, independent checkpoint tails and
the prohibition on checkpointing a poisoned owner. Future suffix mutation
changes later NAV but not the earlier observation prefix.

The composed recorded-fact control independently expects
`1100 cash - 100 principal + .3 funding - .001 fee - .01 interest = 1000.289`.
Funding freezes actual short 3 before the later reduction to short 1, not the
requested short 10. All retained wallet/position/posting/history fields match
V1/V2. This qualifies the budget extension on composed facts, not the separate
modeled credit/package policy of the proposed long financed campaign.

## Artifact And Limits

Native wheel: `native-wheel-observation-v2/quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl`.

- Wheel SHA-256: `0554d6dedfcd4238155fb5ffe5103e792b3b9c816947b08561bf95ed4bbc244c`.
- Extension SHA-256: `427c91c3a3f3f1752a88495ec35171212e0091a5da2d8e5320ff93929edd38fb`.
- Rust source manifest SHA-256: `238edd1364d8b8ee99bdd251309816272e37acc57ad0bfa042b1da9ca3ce2443`.
- Existing V5 wheel SHA-256 remains `762c4078471c8280981f5918d3706057199bb5710108b8e48b8576f2d2b4a8f1`.

This is CPython 3.12 local native-artifact qualification with current core
source, not a rebuilt core wheel/sdist or public/multi-platform certification.
The old artifact and all failures/market inputs remain. No HTTP, optimizer,
long campaign, CI, push, version change or publication occurs in this round.
The original 16/18 finite pilot ledger is untouched. A 200,000-row unit control
does not prove an upper bound for the separate long candidate's complete
event/feedback path; its admission and native traded-debt oracle stay separate.

Through the first static/readback commands, cumulative correctness/build wall
time is 1,077.631 seconds (17.96 minutes), below the 1,800-second grant; maximum
observed tree RSS is 1,181,745,152 bytes and scratch is 201,199,616 bytes. These
are observed command samples, not a universal memory bound or speed comparison.
Final metadata-only validation is recorded separately without rebuilding or
rerunning any completed financial test.
The first 12-command total is **1,078.642 seconds / 17.98 minutes**; no command
fails or reaches a guard. The largest command is the 747.028-second complete
Rust regression, below 900 seconds. `observation-v2-final.json` binds the exact
artifact, readback and both terminal cleanup receipts.

Terminal [host-verified cleanup](../../maintenance/Q121_16_4_OBSERVATION_V2_CLEANUP.md)
checks 160 PIDs/6,584 protected files, zero mismatch/busy; it recovers
187,781,120 bytes and leaves 25,190,400 bytes retained, under 64 MiB. Exact
artifacts, source/data, all prior evidence and environments remain. Cleaned
native staging requires verified restoration before reuse. This closes the
narrow budget-extension grant, not the still-unadmitted long campaign or its
native modeled traded-loan policy gate.
Final metadata-fixture cleanup checks 163 PIDs/6,591 files, zero mismatch/busy,
and recovers another 4,096 bytes. Final retained evidence is 26,243,072 bytes
(25.027 MiB) at that checkpoint. A subsequent restoration-lifecycle review
adds explicit `--restore` to the local helper and tests it against fake wheels
and the actual exact wheel, without modifying its sealed receipt or importing
the extension. Including these two commands, cumulative time is 1,080.165
seconds / 18.00 minutes. No runtime source or financial result changes.

Restore cleaned staging with
`python -B -m tools.q121_runtime.observation164_candidate --restore`, only while
the artifact's pinned Rust inputs still match. Ordinary staging refuses an
existing receipt before creating files. Final restoration scratch cleanup is
recorded in the separate successor receipt; earlier receipts are not rewritten.

Final successor `observation-v2-final-v2.json` records **15 passing qualification
commands / 1,081.048 seconds (18.02 minutes)**, 2,895 distinct Python cases and
503 Rust cases. The final restoration cleanup checks 157 host PIDs and 6,608
protected files, zero mismatch/busy, and recovers another 6,152,192 bytes. All
three registered roots are absent; final evidence is 27,553,792 bytes /
26.277 MiB, below 64 MiB. No additional financial execution, native build or
HTTP request is used for the restoration proof. Original 16/18 pilot accounting
and the separate long-campaign admission remain unchanged.
