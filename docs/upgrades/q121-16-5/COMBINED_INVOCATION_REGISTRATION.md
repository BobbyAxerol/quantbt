# Q121-16.5 - Qualified Resolver Successor Registration

## Approved Scope

The owner approves the [narrow resolver proposal](COMBINED_INVOCATION_SUCCESSOR_PROPOSAL.md)
after commit `d077ab7`: exact lexical class/qualified name and runtime code
location, negative source tests, a new seal, remaining proofs, architecture and
cleanup. The [prior report](COMBINED_CLOSURE_REPORT.md), original guide and
all FAIL/cost receipts remain unchanged. No native/account, payload decode,
build, network, optimizer, CI, push, release or phase 16.6 is authorized.

Production Python/Rust accounting and public endpoint behavior are unchanged.
Only research resolver, its authenticated component hash and context dispatch
change; static review also aligns two unrun negative-test expected prefixes
with the existing shared numeric helper (`pilot oracle:`, not `combined oracle:`).
The oracle, exact error suffixes, numeric comparisons and tolerances do not
change. Five frames, 768-byte source span, full audit and all original output
caps remain. Arbitrary Python/OS exception domains remain unqualified.

## Test And Reuse Plan

Reuse 206 PASS from the five unchanged request/oracle/output/wire/literal
files, authenticated against their exact predecessor source, result and roster.
The 19 previously passed closure cases are rerun conservatively because their
module authenticates the changed resolver. Run all closure/golden cases,
including the old FAIL and 35 NOT_RUN, plus 12 qualified-resolver cases. This
plans 67 fresh cases and 206 reused cases, with no overlap or missing original
case. Positive D04 complete-packet proof is synthetic; it is not native or
observed conformance. Other positive packet routes remain unqualified.

New source-pinned output certificates are published only after the entire pure
command passes. They must state any remaining HOLD, retain all outputs and keep
native execution unauthorized. Stop at first failed gate; no automatic repair
or retry within this grant. Architecture follows pure PASS only.

## Budgets And Cleanup Inventory

Carry **667.7691012599156 / 900 seconds**. This successor uses at most **98
seconds**, including 30 seconds reserved for final diagnostic/metadata/host
cleanup. Command timeout is at most 68 seconds and decreases with cumulative
cost. Original 180-second allocation is not reset. Native debit remains
577.6772434144054 seconds, with zero new calls authorized.

One test worker/numeric thread; owned RSS <=512 MiB; scratch <=32 MiB. Combined
retained includes both previous lanes and this lane, <=2 MiB; whole-phase
nonraw <=96 MiB. Existing retained is 1,482,752 bytes; additional entry, gate
outputs and certificates must fit the remaining 614,400 bytes. Do not delete
old evidence or increase caps to admit a new lane. Keep >=5 GiB+512 MiB free
disk, >=512 MiB RAM available and >=10,000 inodes. Gates enforce actual usage;
if predicted/actual capacity fails, stop without claiming source PASS.

Create-only lane: `.maturin/q121-16-5/attempt-001/g-invocation-successor-01`.
Only ignored synthetic scratch
`.maturin/q121-16-5/attempt-001/scratch/g-invocation-successor-01`
is disposable after host PID/cwd/FD/maps checks and custody verification.
Retain source, all evidence/FAILs, source data, exact wheels and environments.
One read-only source reviewer must finish/close before seal; no reviewer tests
or engine imports. No staging or background financial work is part of this grant.
