# Q121-16.5 - Qualified Invocation Resolver Result

## Disposition

**Resolver qualified; combined output closure FAIL_RETAINED.** The
[approved narrow proposal](COMBINED_INVOCATION_SUCCESSOR_PROPOSAL.md) and
[registration](COMBINED_INVOCATION_REGISTRATION.md) preserve original output
caps, full audit, accounting, failure receipts and all costs. Seal/collection
PASS. Pure stops at a different output-domain failure, without post-seal
repair/retry. Architecture and remaining packet proofs are NOT_RUN.

See [machine facts](combined_invocation_result.json) and
[host cleanup](../../maintenance/Q121_16_5_COMBINED_INVOCATION_CLEANUP.md).
No native/account, payload decode, build, network, optimizer, CI, push, release
or phase 16.6 was executed or authorized in this successor.

## Resolver Work And Proof

The AST resolver now selects methods by exact lexical class and qualified
name. Runtime preflight also binds the code object's qualified name and source
start line, including decorator start. Unrelated methods no longer collide;
missing/ambiguous owners, duplicate definitions, wrong code identity/location,
missing/multiple target calls and oversized source spans are rejected.

All **12 new source-only resolver cases PASS**. Five registered source
callsites qualify; the fixed five-frame/6,592-byte known-native-ValueError
bound and 768-byte source-span limit are unchanged. Runtime source-preflight
logic is tested on synthetic code metadata; the native invocation itself is
not run. Arbitrary Python/OS failures remain outside this defined domain.

One read-only reviewer identified two wrong expected prefixes in previously
unrun corruption cases. Before seal, expectations were aligned with the
existing `_near` helper's `pilot oracle:` prefix. Exact error suffixes, oracle
logic, accounting and tolerances were not changed. These two corruption cases
remain NOT_RUN after the later fail-stop; static correction is not a PASS.

## Test Accounting

| Scope | Result |
|---|---|
| Fresh seal | PASS; 1,267 source/metadata pins |
| Fresh collection | PASS; 67 cases in three files |
| New resolver cases | 12 PASS |
| Closure cases | 26 PASS, one FAIL, one NOT_RUN |
| Complete-packet golden/corruption cases | 27 NOT_RUN |
| Unchanged foundation suites | 206 PASS reused by exact source/result/roster identity |
| Architecture | NOT_RUN |
| Host cleanup/custody and docs links | PASS |

Fresh execution: **38 PASS, one FAIL, 28 NOT_RUN**, zero skips. Reconciled
current roster: **244 PASS = 206 reused + 38 fresh**, one FAIL and 28 NOT_RUN,
273 distinct cases. Nineteen previously passed closure cases were rerun
conservatively and are not counted a second time. The old resolver FAIL and
every old NOT_RUN remain unchanged in their original receipts.

## Remaining Output Blocker

Failing case:
`test_full_d04_native_tree_fits_the_tightened_plan_without_dropping_fields`.
`ClosedCapture.__init__` correctly rejects D04's declared wire domain before
capturing any getter: `actual wire: unknown/oversized wire domain`.

The earlier D04 certificate case now reaches and passes the qualified source
preflight, with the known 200-array layout. The domain still does not satisfy
the shared `DECLARED_WIRE_DOMAIN_FITS` gate. This is **not an observed native
output overflow**, nor evidence that accounting failed. The limits remain
256 arrays, 256 KiB header and 4 MiB payload/archive limits as applicable.
No field was dropped, no cap increased and no acceptance assertion weakened.

This command did not durably export per-constraint/per-field bound numbers
before the capture assertion. Consequently, this report does not invent which
byte inequality failed or claim that all seven new certificates fit. The
post-tests certificate publisher did not run. The next bounded source-only
step should export that breakdown first and refine only source-proven domains;
see [proposal](COMBINED_BOUND_DIAGNOSIS_PROPOSAL.md).

Positive D04 whole-packet conformance is still unqualified; other positive
packet cases and exact G01-G03/P04-P06 tuples remain held. No synthetic fixture
is promoted to native/observed conformance. Existing observed/calibration and
domain limits are unchanged. **Q121-16.5 stays OPEN.**

## Cost And Custody

Measured seal 0.524255 s, collection 1.688165 s and pure 8.780406 s: **10.992826
seconds**. Peak owned RSS 249,634,816 bytes (238.07 MiB); one worker/thread.
This is qualification cost, not a matched public speed benchmark.

Source upper **708.761927 / 900 seconds** carries 667.769101 old seconds and
adds current gates plus a bounded 30-second final diagnostic/metadata/cleanup
allowance. This successor costs 40.992826 / 98 seconds; the original 180-second
allocation has accumulated 122.067511 seconds, not reset. Native execution
debit remains 577.6772434144054 seconds; zero new imports/accounts/calls.

Host cleanup checks 157 PIDs, 1,267 pins, 1,272 historical stat identities and
11 current evidence files, with no busy owner/mismatch. Only registered ignored
synthetic scratch is removed. Receipt key `removed_logical_bytes` reports
40,960 **allocated `st_blocks` bytes**, not measured logical file lengths;
observed disk-free change is +102,400 bytes, not a second saving.

After persisting the cleanup receipt, scratch is zero; all three combined
lanes retain 1,970,176 / 2,097,152 bytes and whole-phase nonraw is 64,376,832 /
100,663,296 bytes. Data, wheels, environments, source and all PASS/FAIL evidence
are preserved. No broad cache deletion or new financial worker was needed.
