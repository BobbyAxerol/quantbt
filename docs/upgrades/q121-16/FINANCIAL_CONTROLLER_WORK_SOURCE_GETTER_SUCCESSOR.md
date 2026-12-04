# Controller Sidecar Getter Roster Successor

20 November 2026 UTC, within the unchanged
[source admission](FINANCIAL_CONTROLLER_WORK_SOURCE_ADMISSION.md).

The new 718-node pure suite passed. Existing regression stopped at its first
node because it expected the native class's entire getter roster to equal the
22 scalar V1 fields. The new `bar_controller_work` getter is an explicitly
versioned optional sidecar, not another field read by `NativeWorkSnapshotV1`.

Update that exact assertion to require precisely the one declared getter plus
the unchanged original 22 getters, including its exact optional return type.
Keep the original Python field/slot and one-read-per-original-getter assertions.
Do not permit arbitrary getters or skip the failing check. Preserve the FAIL,
preimage and cost, run the affected/previously unrun regression under a successor
seal, then cold/architecture. No native/compile/account/build, cap or deadline
change; no V1 scalar or financial semantics change.
