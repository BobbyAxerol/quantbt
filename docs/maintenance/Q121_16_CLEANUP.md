# Q121-16 Local Candidate Cleanup

Status: **PASS / HOST_CUSTODY_REVERIFIED**. This is an operational receipt,
not remote qualification, universal profile acceptance or publication.

- Host PID1: `systemd`; 156 processes checked; no busy owner under selected roots.
- Removed 13 existing registered roots: exact Cargo/build/JIT/pytest/UV scratch
  and outside-checkout consumer targets. The originally registered sdist target
  never existed; it was not reported as deleted.
- Immediate available-space increase: **591,634,432 bytes (564.23 MiB)**.
- Reverified **4,390 protected files** before/after cleanup and again at terminal:
  no missing/changed source, artifact, log or historical evidence.
- Retained lane at terminal: **48,693,248 bytes**, below the unchanged 64 MiB cap.
- Available filesystem bytes at terminal: **14,527,803,392**, above 5 GiB reserve.
- All three delegates are closed. No unrelated service/kernel was stopped and
  the primary environment was not installed into or removed.

All consumer work, including failed probe attempts, remains in the exact
8,686,345-byte archive: 40,990,024 original bytes, per-member hashes, verified
content-identical hardlinks and a small PNG review gallery. Exact current and
superseded wheel/sdist artifacts, passing/failed command receipts, XML, source
pins, private inputs and prior Q121-15 evidence remain intact. Consumer sites
are now **REMOVED** and require fresh installation before another run.

Actual [host cleanup receipt](/root/bobby/pool_alpha/quantbt/.maturin/q121-16/attempt-001/cleanup.json),
[protected pins](/root/bobby/pool_alpha/quantbt/.maturin/q121-16/attempt-001/cleanup-protected-pins.json),
[output archive inventory](/root/bobby/pool_alpha/quantbt/.maturin/q121-16/attempt-001/synthetic-output-archive.json)
and [terminal handoff](../upgrades/q121-16/terminal_receipt.json) preserve exact facts.
The [local candidate report](../upgrades/q121-16/release_candidate_report.md)
keeps owner scope review, remote/platform gates and publication separate.
