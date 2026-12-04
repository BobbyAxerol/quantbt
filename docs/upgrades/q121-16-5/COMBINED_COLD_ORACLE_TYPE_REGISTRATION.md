# Q121-16.5 - Approved Cold Oracle Representation Repair

## Contract And Scope

Owner approval on 12 November 2026 (Asia/Saigon) activates the
[narrow proposal](COMBINED_COLD_ORACLE_TYPE_SUCCESSOR_PROPOSAL.md) after
`986b127`; [first-divergence evidence](COMBINED_COLD_VERDICT_REPORT.md) stays
unchanged. Follow the
[guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-16).
Only normalize the list/tuple zero-tail equality in the research cold oracle,
improve the positive test's failure reason and add actual-ledger regressions.
No core/Rust/account, money, fees, risk, clocks, tolerance, dtypes/masks or
golden financial facts change. No native/engine/account, market decode, build,
network, optimizer, CI/release or phase16.6.

## Qualification And Reuse

- Authenticate the predecessor manifest, all historical source/evidence and
  explicit two-file hash delta before sealing. AST-check the oracle change
  against exactly the normalized expression, and the unchanged111 passed test
  bodies/helpers; the changed `_positive` assertion is not used by the three
  already-passed golden roster/roundtrip/literal tests. Other138 reused PASS
  have no dependency on `_ledger`; do not count reuse as new execution.
- Fresh roster is62 cases: six actual-ledger regressions (zero positive plus
  five nonzero locked/debt/claim tails), the failed D04 positive and55 unrun
  cases. Normal pytest collection is durably sealed before the first fixture
  executes and must exactly match the planned node roster. No collect-only
  suite replay. Native-import/execution/retained-read guards stay installed.
- Reuse the unchanged source-only journal helper; fsync each setup/call/
  teardown report and reconcile final reports. Keep full failure reasons and
  lossless console/JUnit in the compressed terminal receipt. JUnit temporary
  encoding lives in registered scratch; the retained full text/hash must
  verify before its cleanup. No audit omission or output-cap increase.
- Only pure PASS permits architecture and source-matched declared certificates.
  Existing reason-source closure is unproven: actual-source/native flags remain
  false. First new failure stops; no automatic repair/retry. Downstream
  corruption tests retain their positive-control prerequisites and exact
  failed-invariant assertions, not merely a generic FAIL_CLOSED result.

## Admission And Cleanup

Carry source819.9590154937817/900s and current grant53.43164286494721/90s,
without reset or new30/90s allowance. Forecast at most34 additional seconds:
command guard<=28s, cleanup<=4s, final metadata<=2s; remains within36.568s.
One worker/thread, RSS<=512 MiB/scratch<=32 MiB, retained<=2.25 MiB/phase96MiB,
disk reserve>=5 GiB+512 MiB, RAM available>=512 MiB/inodes>=10,000.

Create-only lane `g-oracle-type-01`. Incremental allocated evidence forecast
<=36 KiB: entry gzip<=8 KiB, collection gzip<=4 KiB, durable journal<=8 KiB,
complete receipt gzip<=12 KiB and cleanup<=4 KiB. Admit entry/roster bounds
before launch; all old evidence retained. This is metadata compression only,
not a change to financial-output serialization or its256/256KiB/4MiB caps.
If an unanticipated complete failure artifact exceeds admission, retain it
untruncated in scratch and HOLD; do not delete that overflow to make cleanup
PASS. No implicit permission to raise retained/output limits.

Only exact ignored inactive synthetic scratch
`.maturin/q121-16-5/attempt-001/scratch/g-oracle-type-01` is disposable after
host PID/cwd/FD/maps and hash/stat checks; preserve overflow custody if any.
Keep source/data/private alphas, all original PASS/FAILs, artifacts and envs.
