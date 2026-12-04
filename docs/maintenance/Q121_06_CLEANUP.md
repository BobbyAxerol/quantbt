# Q121-06 Cleanup

2026-11-06, Asia/Saigon. See [registration](../upgrades/q121-06/test_execution_plan.json),
[host receipt](../upgrades/q121-06/evidence/cleanup.json) and
[phase report](../upgrades/q121-06/phase-report.md).

All owned build/test sessions and three delegates were terminal before cleanup.
Host PID1 was systemd;164PIDs/maps/FD owners were checked and none used the
registered roots. Only existing cargo/pytest/Numba/Hypothesis/native-import-v2/
native-import-v3 scratch under `.maturin/q121-06/attempt-001/scratch` was removed.
The absent registered import roots were not fabricated as deletions.

879protected files matched before/after. Available bytes:
15236444160 ->16076247040, actual recovery839802880 (800.90MiB).
Exact wheels, logs, pins, failed/passing evidence, private source/data and the
primary/offline environments remain; no service stop or broad purge occurred.
The retained lane is about4.83MiB, below its64MiB ceiling. Cleaned imports need
fresh exact-artifact extraction before re-execution; no active installed consumer
or public-release certification is inferred.

The later [report-renderer amendment](../upgrades/q121-06/report_renderer_amendment.json)
repairs only a report output-name collision; original renderer bytes and failure
are retained. It does not rewrite the historical cleanup observation or waive
any runtime/test/artifact hash. The brief earlier two-suite overlap is separately
[retained for review](../upgrades/q121-06/evidence/operational-deviation.json), not
converted into a conformant resource run by successful cleanup.
