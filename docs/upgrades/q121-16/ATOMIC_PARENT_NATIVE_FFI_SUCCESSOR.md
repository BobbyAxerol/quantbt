# Atomic Parent FFI Output Successor

Under the unchanged [native admission](ATOMIC_PARENT_NATIVE_ADMISSION.md) and
[causal recovery](ATOMIC_PARENT_NATIVE_CAUSAL_SUCCESSOR.md), the current engine
library passed all896 exact nodes. The first FFI compile then failed with
E0614 at `order_output/package_parent.rs`: destructuring the quantities result
shadowed the borrowed boolean `terminal` with an i64 terminal remainder.
No FFI tests, release build or public controls ran on that attempt.

Preserve the exact FFI preimage and compiler output. Rename only that local
quantity to `terminal_units`; the physical-terminal boolean, all array schemas,
quantities, expected tests, ledger and clocks remain unchanged. Do not weaken
the compiler/test gate. This is a compiler correctness fix, not a performance
change or financial policy revision.

Seal a new source entry, check the exact three-line local diff and architecture,
then compile/run the previously unqualified339-node FFI library. Reuse the896
engine PASS only after matching every engine/dependent-crate source pin to the
executed engine receipt; the changed file is exclusively in the FFI crate.
Do not rerun the engine or521 unchanged Python contracts for another receipt.
The original90-minute deadline and all resource/command caps remain; record all
failed preparation/compiler costs. Only after current unit gates PASS may the
single wheel producer and fresh metadata surface run. Public parent economic
controls still need their own finite admission; ATM-10 remains open.
