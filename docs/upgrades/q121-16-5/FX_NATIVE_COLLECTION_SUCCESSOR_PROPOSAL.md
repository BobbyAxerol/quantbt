# FX Public Collection Successor Proposal

12 November 2026, Asia/Saigon. **PROPOSED_NOT_AUTHORIZED_NOT_EXECUTED.**
[Failure report](FX_NATIVE_QUALIFICATION_REPORT.md) and
[immutable facts](fx_native_qualification_result.json).

## Narrow Repair

1. Fix only the package test's fixture import to match the non-package test
   directory. No production, expected amount, clock, risk, fee or method change.
2. Add a native-denied collect-only preparation gate for both new test files:
   require all43cases, including19package cases, without creating any account.
   Keep the original collection FAIL/log/JUnit/source identity unchanged.
3. Register a distinct validated successor context/receipt and fresh staging
   and pytest scratch paths. Reuse shared explicit RECORD/source primitives;
   do not change globals to bypass the original failed generation.
4. Verify unchanged Rust/production inputs and reuse exact sealed wheel
   `e54cdfb1a48be6706f91890d3afc1c1eea70111a2a15faeacbe3ac596a0c16fa`.
   Install into fresh staging, prove RECORD/origin/hash/handshake again, then
   execute the previously unexecuted public/package roster and broad regression.
5. Cold-audit source/candidate/test results and host-clean only those newly
   registered disposable roots. Preserve the old generation and every failure.

No need to repeat580+82Rust tests or rebuild the native wheel for an import-only
repair. Any production/Rust delta would invalidate that reuse and stop this
proposal for a separate review. Old staging was cleaned, so cannot be reused.

## Proposed Limits

Keep the existing cumulative1800sledger, including the already charged roughly
392s plus final static checks. At most900s/command; one worker/numeric thread,
RSS2GiB, scratch512MiB for import/pytest only, phase nonraw96MiB, disk reserve
5GiB plus forecast, RAM available512MiB. Fresh path inventory and retained
forecast must be sealed before execution. No reset of the prior failure/time.

New planned financial calls remain44, bounded by64attempts including failures;
the failed collection used0. Legacy regression calls are reported separately,
not inferred from its test count. Keep the exact source inputs and case roster;
any new error retains evidence and stops, no automatic retry.

Pilot, retained source/normalized/derived-checkpoint decode, HTTP, optimizer,
build, CI, push/release and Q121-16.6 remain outside this proposed successor.
Unavailable positive financial checkpoint/reset and internal-map observability
stay explicit limitations, not newly approved capabilities.
