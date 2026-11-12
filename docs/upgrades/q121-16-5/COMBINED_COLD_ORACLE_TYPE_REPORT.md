# Q121-16.5 - Cold Oracle Repair And Remaining Codec Error Contract

## Current Result

**Cold-oracle list/tuple defect fixed and verified.** The new guarded roster
has **61 PASS / one FAIL / zero NOT_RUN**. Its only failure is the final
compact-manifest directory/error-message control, not the D04 financial
oracle. Architecture and final certificate publication are NOT_RUN after
fail-stop. Q121-16.5 remains OPEN; no whole-phase/native qualification claim.

Owner approved the [proposal](COMBINED_COLD_ORACLE_TYPE_SUCCESSOR_PROPOSAL.md)
and [registration](COMBINED_COLD_ORACLE_TYPE_REGISTRATION.md) after `986b127`.
Only the research oracle's zero-tail equality, positive assertion diagnostics
and six regression cases changed. Core/Rust, requests, golden financial facts,
money, fee, risk, clocks, dtypes/masks, tolerances and financial-output caps
are unchanged. No native/account/engine, market decode, build, network,
optimizer, CI/release or phase16.6.

## What Is Now Verified

The exact fix is `tuple(values[2:]) == _ZERO[2:]`, preserving the cash equality
and every zero-obligation check. New regressions call the real `_orders` and
`_ledger`: one all-zero positive and five nonzero locked/principal/interest/
receivable/payable negatives. Negative openings and terminal buckets agree,
so they reach and assert the actual zero-tail invariant rather than passing
because an earlier unrelated check rejects them. All six PASS.

D04 positive whole-packet audit now PASS, without monkeypatches. It verifies
two fills,6,000 algorithm lots,10,000 consumed liquidity lots, quote980,000/
base10,000 counts, NAV100, flat position,19 observations and no unrequested
terminal risk report. All registered early/later corruption tests preserve
their positive prerequisites and exact rejection reasons. This is synthetic
saved-packet conformance, not actual native execution or venue calibration.

| Fresh roster | PASS | FAIL | NOT_RUN |
|---|---:|---:|---:|
| Six actual-ledger regressions | 6 | 0 | 0 |
| Failed/unrun D04 golden cases | 24 | 0 | 0 |
| Precise JSON/header/text-domain cases | 20 | 0 | 0 |
| Compact-manifest codec | 11 | 1 | 0 |
| Total | 61 | 1 | 0 |

The111 prior PASS bodies/helpers and138 foundation witnesses have explicit
source/dependency reuse, not new execution. Only `_ledger` changes in the
oracle; reused component tests do not call it. Three reused golden tests do
not use the changed `_positive` diagnostic helper. Fresh collection seals62
exact nodes before the first fixture. The current311-node union is therefore
**310 distinct PASS / one FAIL / zero NOT_RUN**. Architecture and broader
phase obligations remain separate.

## Remaining Failure

`test_full_reference_requires_valid_json_full_dictionary_tables` expects
`MANIFEST_REFERENCE_REGULAR_FILE` after replacing a reference file with a
directory, but receives `MANIFEST_REFERENCE_UNREADABLE`.

Source `compact165_manifest.py:_read` calls `os.fdopen(fd, "rb")` **before**
the `S_ISREG(fstat(...))` check. On this platform, wrapping the directory fails
first; the outer OSError handler translates that into UNREADABLE. The directory
is still rejected: this is a specific error-contract mismatch, not evidence
that a directory/symlink/payload was accepted, or that accounting is wrong.

No codec or fixture edit, expectation relaxation or rerun occurred after the
failure. The [proposed next step](COMPACT_REGULAR_FILE_SUCCESSOR_PROPOSAL.md)
is to check descriptor type before stream wrapping, preserve close ownership
and all no-follow/path/hash rules, then run only the final failed case plus
architecture/certificate/cleanup gates after admission. It is not activated.

## Evidence And Resources

Entry references the unchanged complete predecessor manifest and an exact
two-file source delta; it retains the full inline command losslessly. Normal
pytest collection is persisted before test fixtures. All186 setup/call/
teardown records reconcile to terminal reports. Full console, failure text,
JUnit XML and their hashes are retained losslessly inside the compressed
receipt; no diagnostic/audit text was dropped to fit caps. No overflow occurred.
All native/import/execution/retained-read guards report zero violations/calls.

Command including preparation **14.087566s**, peak RSS **227,786,752 bytes**;
cleanup **1.021307s**, final metadata allowance2s = **17.108873 / 34s forecast**.
Current grant upper **70.540516 / 90s**, source upper **837.067889 / 900s**;
old FAILs/costs are intact, no new allowance/reset. Native execution debit
stays577.6772434144054s. See [machine facts](combined_cold_oracle_type_result.json).

[Host cleanup](../../maintenance/Q121_16_5_COMBINED_COLD_ORACLE_TYPE_CLEANUP.md)
PASS:167PIDs/1283pins/four current files/zero busy. Exact ignored synthetic
scratch1,515,520 allocatedB removed; observedfree+2,248,704B is not a second
additive saving. Scratch zero. Five retained files occupy **32 KiB / 36 KiB
forecast**. After cleanup receipt, combined retained **2,355,200 / 2,359,296B**
and phase nonraw **64,753,664 / 100,663,296B**;4KiB headroom remains. All old
evidence/source/data/private alphas/wheels/environments remain intact.

Seven declared output domains still fit unchanged caps. Transitive report/
atomic reason source closure remains unproven and no actual combined native
account or observed calibration claim is promoted. No automatic next-phase,
CI/push/release activation.

Final metadata custody reconciles1283sourcepins/five current evidence hashes,
full console/JUnit hashes and exact inline command; source delta remains only
the approved oracle/test pair. Scoped Markdown links/anchors and whitespace
checks PASS, without executing further tests. The unrelated owner plan edit
remains outside staging.
