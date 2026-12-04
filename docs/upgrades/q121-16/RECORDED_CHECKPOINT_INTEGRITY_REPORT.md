# Recorded financial stream V2 checkpoint integrity

The previous engine could restore two incorrect fills after its live commit
checks had already been fixed. The historical checkpoint held either a sell
at 104 against its accepted limit of 105 or a sell that changed an already
flat reduce-only position from zero to short one lot. The checkpoint digest
and the numerical ledger structure were valid. A historical sell at its
limit of 105 was the positive control.

The native V2 decoder checks committed recorded operations before it
publishes the decoded owner. It binds price to the original accepted order
revision and compares original reduce-only fills with the position posting
immediately before each fill. Pending reports still go through live ingress.
The checkpoint format and caller payload are compatible with qualifying
historical checkpoints. Existing replay data remains available for audit.

Current source and both installed core artifacts restored the valid
checkpoint without executing a fill. The restored report has two closed
actions, net PnL −5, fees 5 and win rate 50%. All three artifacts rejected
both bad checkpoints before publishing a restored owner. The immediately
preceding native provider is refused for the recorded stream because it
lacks `order_recorded_checkpoint_integrity_v1`.

Cold readback compares the three original checkpoint hashes, six preceding
native books, three qualifying restored books and six refusals. General
durable restore, corrected inventory, package, async venue, hedge and
historical evidence gaps remain OPEN. CI and release await approval.

The Rust, native integration and strict regressions pass 1,035, 110
and 3,319 cases respectively. The Python suites pass on each of the
three artifacts. Local build and test scratch was reclaimed.
