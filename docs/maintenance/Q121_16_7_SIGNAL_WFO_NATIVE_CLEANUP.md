# Q121-16.7 Signal WFO Native Serial Cleanup

18 November 2026 UTC. [Admission](../upgrades/q121-16/SIGNAL_WFO_NATIVE_QUALIFICATION_ADMISSION.md),
[retained-tail amendment](../upgrades/q121-16/SIGNAL_WFO_NATIVE_STORAGE_SUCCESSOR.md),
[report](../upgrades/q121-16/SIGNAL_WFO_NATIVE_QUALIFICATION_REPORT.md).

| Stage | Deleted | Observed Free Delta | Scope |
|---|---:|---:|---|
| Batch compiler |54files/0links |+54,464,512B |Exercised33PASS binary and earlier failed binary kept. |
| FFI compiler |547files/0links |+248,639,488B |Exact99PASS/initial89PASS10FAIL executable kept, reused without rebuilding. |
| Final compiler/staging/test scratch |342files/10internal links |+139,755,520B |Wheel/RECORD/source proof/all logs and FAILs kept; symlinks unlinked, not followed. |

Final150hostPIDs/63,913protected files/three exact preimage transitions,
scratch0/current-image HWM75,186,176B. Retained34,623,488B before publication
within prospective36MiB; free5,715,857,408B/5,872,276inodes. Keep source/Git/
artifacts/data/private alphas/env/offline cache; no blanket target cleanup.

The post-build81,920B overrun of old32MiB remains **NOT_PASS_OVERRUN_RETAINED**;
the new allowance does not retrospectively certify it. A post-exit resource
check now saves measurements before enforcing the cap. Three original failed
compile/unit commands remain. Raw rusage is not current-image RSS authority.

Native-only staging is gone; future runtime work requires fresh exact staging.
This receipt is not public-runtime/soak/full-WFO/whole-phase qualification or
CI/release. Exact private receipt:
`.maturin/q121-16-7/attempt-001/signal-wfo-native-01/cleanup-final/result.json`,
SHA256`be264b7bebcb8e98c1fcbe564d2998f0d3da6f95a98845a42ac1290885be52dd`.
