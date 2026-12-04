# Q121-16.3 Study Admission Cleanup

Scope: local output/qualification scratch only. This is not a study-completion,
whole-phase, installed, remote or economic-superiority certificate.

| Round | Host PIDs | Protected files | Mismatches | Observed free-space change | Available after cleanup |
|---|---:|---:|---:|---:|---:|
| Admissionv1 |160|5,340|0|+66,621,440bytes|14,515,892,224bytes|
| First queue terminal failure |151|5,360|0|+5,132,288bytes|14,514,638,848bytes|
| Corrected-source admissionv2 |148|5,402|0|+12,492,800bytes|14,510,358,528bytes|

Each round uses host PID/FD/maps checks with PID1=systemd. No busy scratch owner,
service stop or environment removal. Only registered ignored inactive
`scratch/native-import-v5`, `scratch/pytest` and `scratch/numba` were removed.
The first round includes reproducible storage fixtures, not original financial
accounts. Original writer byte/hash/logical witnesses and failures remain.

All source/user changes, source pins, exact wheels, original market packs,
passing/failed logs/receipts and primary/offline environments remain. The staged
optional CMA-ES copy is scratch, not the retained offline package; it was restored
against its original20-member RECORD witness for final tests, then removed again.

Receipts under `.maturin/q121-16-3/attempt-001/`:

- `cleanup-study-admission-01.json` and its protected-pin manifest.
- `cleanup-public-studies-01.json` and its protected-pin manifest.
- `cleanup-study-admission-02.json` and its protected-pin manifest.
- `study-native-restore-01/receipt.json` and `study-native-restore-02/receipt.json`.

After cleanup, exact non-profiling native005was restored from the retained wheel,
not rebuilt. Its wheel SHA-256 remains
`762c4078471c8280981f5918d3706057199bb5710108b8e48b8576f2d2b4a8f1`.
Restoration PASS is distinct from terminal removal; current import staging is
active again only for the admitted queue. Do not delete it while the queue runs.

Queuev1failed on the first correctly PRUNED price attempt's legacy logger;
no completed candidate/fold or complete ledger is claimed. Queuev2is freshly
admitted after the narrow logger repair, not checkpoint continuation. Its
terminal cleanup is configured after child owners exit, **not yet executed**.
Do not report future cleanup or study/economic gates as PASS.
