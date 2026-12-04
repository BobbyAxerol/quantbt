# Q121-16.4 U07 Successor: Host Cleanup Receipt

11 November 2026, UTC. **PASS_REGISTERED_INACTIVE_SCRATCH_CLEANUP**.
[Approved inventory](../upgrades/q121-16-4/U07_SUCCESSOR_EXECUTION_ADMISSION.md#budgets-and-cleanup),
[execution report](../upgrades/q121-16-4/U07_SUCCESSOR_EXECUTION_REPORT.md),
[machine result](../upgrades/q121-16-4/u07_successor_execution_result.json).
Cleanup is an operational gate, not a whole-phase, remote or release certificate.

## Removed Inventory And Ownership

Only this ignored, reproducible root was removed:

```text
.maturin/q121-16-4/attempt-001/scratch/u07-fee-baseline-native-01
```

It held fresh native staging and pure-test scratch, not authoritative packet
evidence. Host PID 1 is `systemd`; checks covered 159 host PIDs and cwd/fd/maps,
with no busy owner. Internal fixture symlinks and one FIFO were reviewed and
not followed. No account result needed emergency relocation. No service,
notebook, active environment, data, source, Git or broad cache cleanup occurred.
Staging is absent; future use requires fresh verified installation and approval.

## Preservation And Resources

| Check | Actual result at cleanup |
|---|---|
| Protected current source | 1,267 files |
| Protected historical files | 3,312 |
| Protected current evidence | 39 files |
| Protected mismatches / busy owners | 0 / 0 |
| Original financial intents | 63 total, exactly 1 new |
| Registered scratch allocation before | 7,872,512 bytes |
| Free bytes before / after | 12,992,770,048 / 13,002,276,864 |
| Observed free-byte change | +9,506,816 |
| Lane / whole-phase retained at capture | 393,216 / 121,266,176 bytes |
| Maximum monitored process-tree RSS | 220,733,440 bytes |
| Cumulative / additional charged work | 290.550928 / 71.133243 seconds |

Free-space delta is observed filesystem movement, not a claim that directory
size equals reclaimed blocks; concurrent host activity may affect it. Inodes
and byte reserve were checked independently. Both 2 MiB incremental and
128 MiB whole-phase retained caps, 64 MiB scratch cap, 2 GiB RSS cap and
5 GiB + 64 MiB free-byte reserve held at capture. All original 303 Rust build
inputs, exact wheel/build seal, original/successor inputs and old FAILs remain.

The cleanup aggregate includes prior 219.417685 seconds, current entry and
monitored command costs, cleanup itself, and a 30-second cold metadata charge.
The new owner-specific hook checks the 600-second additional ceiling as well
as the 1,200-second aggregate ceiling. No budget reset or timing claim follows.

Metadata readback after removal has zero native imports/accounts and reports
405,504 bytes in the lane / 121,278,464 bytes whole phase. The first mapping
display error is retained separately; its correction is metadata only.
Public report/plan updates are outside frozen runtime inputs; historical and
current financial evidence remain immutable. Final metadata checks must verify
all protected hashes except the explicitly updated current plan overview.

## Retained Local Proof

Root: `.maturin/q121-16-4/attempt-001/u07-fee-baseline-native-01/`.
`cleanup.json` SHA-256:
`dde83b9ca8b82ca9c3c16f8ec5ef4677d1fe639c931adcd18db5937984a84374`.
Keep entry/historical overlays, all five child/parent receipts and logs/JUnit,
single durable intent, full packet/blob store, independent oracle and four
cold audits. Keep `metadata-readback-failure.json` and corrected
`financial-closeout.json`; no failure receipt is rewritten.
Q121-16.4 remains OPEN; no Q121-16.5, build, HTTP, CI, push or release.
