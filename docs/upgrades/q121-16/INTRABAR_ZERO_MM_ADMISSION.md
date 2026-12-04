# Zero-Maintenance Opening Insolvency Follow-Up

19 November2026UTC, baseline `f8f8a63`, still approved P0. Final review finds
the Python opening guard excludes zero maintenance, while the ordered native
risk helper already includes nonpositive equity. Verify one literal opening
counterexample before fixing Python: equity1000, long19at100, opening40,
maintenance0, funding credit20% at that opening, pending technical exit.
Opening MTM is-140; credit152 must not rescue an already insolvent account.
Save the full old reference result first. Expected old behavior12/nonliquidated;
required corrected/native behavior0/liquidated with zero funding.

Only extend the new chronological reference opening predicate to nonpositive
equity; legacy contract and Rust are unchanged. Add one named reference control.
Requalify the452source-node roster (five reference calls including four
deliberate source-invalidated regressions, retained separately); then stage the
exact already-qualified9cea3280native wheel and execute at most one new native
control after source/architecture/exact-origin gates. Do not rerun the13native
accounts, optimizer, old studies or a wheel producer. All earlier FAILs and
receipts stay immutable; final scope is still not fullP0--P3/WFO/16.7/16.8.

Fresh bounded continuation from the first read2026-11-19 14:47UTC until16:00UTC,
600commandseconds, <=180s/command, one worker/thread, sourceRSS512MiB/native2GiB,
RAMavailable>=512MiB, scratch64MiB, retained32MiB+8MiBpublication, disk>=5GiB
plus whole104MiBforecast. No network/build/CI/push/release. Exact source/preimages
and raw input/output before assertions, no financial retry. Two host protected
hash passes and inactive-only cleanup precede final commit. The original scoped
qualification remains historical; this follow-up supersedes only the affected
reference opening predicate.
