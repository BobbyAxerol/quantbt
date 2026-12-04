# Execution P0--P3 Review Admission

## Authority And Scope
Owner request on 2026-11-18: verify the proposed execution/bracket/venue/WFO
issues, then register a justified correction plan in `upgrade/implement.md`.
This lane is review/planning, not authorization to implement P0--P3 production
changes. Existing Q121-16.7/16.8 obligations, historical contracts and failures
remain. No optimizer rerun, private alpha, native/JIT/build, CI or release.

## Frozen Diagnostic Controls
Baseline commit `8f2ea68`; current source, interpreted Python only. Twenty
three-bar V3 controls: static/reactive x long/short x five cases (solvent open
before adverse later range; solvent adverse opening gap; positive opening
equity below maintenance; negative opening equity; calm agreement). Four V2
legacy comparators reuse the first case geometry, not its next-open expectation.
These are 24 new public invocations, maximum 32, no financial retry.

Capital 1,000; 19 contracts at 100; multiplier 1; leverage 2; maintenance
0.5%; one-way fee 0.0004; slippage/funding zero. Entry costs 0.76. Independent
opening equity is 999.24 + signed19*(open-100); maintenance is 19*open*0.005.
For a solvent opening reduce-only exit, final equity is opening equity minus
19*open*0.0004. An opening maintenance failure must retain liquidation, not
be rescued by an always-exit-first rule. Full current public objects are saved
before comparisons; mismatches are retained diagnostics, not passing software.

Inspect specialized intrabar and Rust source separately; Python V3 outcomes
do not certify those routes. Verify venue statements against official current
Binance USD-M and OKX documentation, dated in the report, with no historical
or venue-fidelity inference. Inventory existing shared primitives before
proposing new names/modules. The proposed endpoint name does not exist merely
because it appears in this plan.

## Resources And Custody
Fresh 60 minutes from initialization; 300 command seconds including publication
and cleanup; 120 seconds per command. One worker/numeric thread, RSS<=512 MiB,
retained<=32 MiB plus 8 MiB publication, scratch<=16 MiB, disk reserve>=5 GiB
plus the whole remaining forecast, available RAM>=512 MiB. Source and harness
are sealed before execution; no native imports and no JIT. Preserve failures,
all public objects and exact source/artifact hashes. Parent custody is
`event-parent-rust-unit-01/publication/final-protected-delta.json`.

Disposable inventory is only the new lane's `scratch` root. It may be removed
after complete capture, host PID/cwd/maps/FD review and protected-file hash
readback. Do not delete caches, environments or any prior evidence. Report
actual filesystem changes independently of retained evidence sizes. Commit
only this review/plan, excluding the owner's unrelated plan hunk.
