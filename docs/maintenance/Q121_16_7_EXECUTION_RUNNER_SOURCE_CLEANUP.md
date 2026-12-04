# Reusable Runner Source Cleanup

18 November 2026 UTC. **PASS_RUNNER_SOURCE_HOST_CLEANUP**.
[Admission](../upgrades/q121-16/EXECUTION_RUNNER_WORK_SOURCE_ADMISSION.md),
[report](../upgrades/q121-16/EXECUTION_RUNNER_WORK_SOURCE_REPORT.md).

Only `.maturin/q121-16-7/attempt-001/execution-runner-work-source-01/scratch`
was disposable. Host checks found no active owner. The cleanup removed empty
synthetic directories only: zero files and zero links. All 72,580 protected
paths passed hash readback, including four authorized source/document changes
with exact content preimages. Host PIDs examined: 149.

| Observation before report publication | Value |
|---|---:|
| Scratch remaining | 0 bytes |
| Observed free delta | -110,592 bytes |
| Free space | 5,552,308,224 bytes |
| Free inodes | 5,863,672 |
| Retained evidence | 3,014,656 bytes / 32 MiB |
| Current-image VmHWM | 76,242,944 bytes / 512 MiB |
| Cleanup duration | 17.210151 seconds |

No positive recovery is claimed. Source, original/failure evidence, exact wheels,
private alphas, data, active environments and offline caches were preserved.
Historical 429-group dedup was not repeated. The parent plan archive is exact
hash-verified content reconstruction, not original live inode/timestamp metadata.
Final report/document custody is a separate later observation.
