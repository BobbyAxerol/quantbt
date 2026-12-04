# Observed FX and closed action PnL after durable restore

28 November 2026 UTC. [Admission](RESTORED_ACTION_FX_ADMISSION.md),
[machine result](restored_action_fx_result.json) and
[general requirements](GENERAL_COMPLETION_REQUIREMENTS.md).
The scoped software tests and local scratch cleanup are complete.

The native accounting path already preserved the actual financial lifecycle.
Its restored result had reporting cash 1,040 and no foreign cash or remaining
payable. The FX outcome lens raised an attribute error because it tried to
read the stream binding as a single-request binding. The original completed
native book, work receipt and failing report command remain available.

The repaired `with_action_fx_basis` route accepts the original audited request
for a static replay or the exact ordered request tuple for a finalized
stream. Every manifest is checked against its actual before-admission
witness, including its financial economics, transport identity and
horizon. The latest complete admitted input supplies the authored FX
rows and the original native dispatch clock supplies their actual
availability. Root ownership and earlier admissions remain part of the
retained result identity. Incomplete, reordered and modified inputs
produce explicit reporting errors.

| Actual accounting boundary | Verified result |
|---|---|
| Original funding and corrected product claim | Two lots open at 100. Funding posts −5 foreign counts on the original two-lot entitlement. The product pays 15. The corrected one-lot claim is 10, so payment recovery moves five counts back. |
| Closed action without funding revision | Sale of 15 foreign counts at 3, final cash 1,043 and baseline 1,020. Closed-action net +23. |
| Closed action with later funding revision | The actual adjustment debits one more foreign count. Sale of 14 at 3 leaves cash 1,040 and net +20. |
| Actual reporting cost | The two payments use their respective prior observed quotes 2.5 and 2.6. Funding cost is 12 for the original payment and 3 for the revision. Corrected trading and conversion fees total 2. |
| Fresh-process restore | Root has cash 999 in reporting currency and 20 foreign with payable 5. The exact 1 MiB caller survives. The suffix settles the payable, consumes the new funding adjustment and adds one spot fill. |

The source, wheel and rebuilt sdist wheel read the same four original source
books with native execution denied. They join all cash buckets, original and
corrected fill quantities, claim payments, price and funding clocks. The
restored source suffix returns one winning action with +20. Reading the
completed source original again required zero financial replays. Independent
installed runs also exercise both static cases and one fresh-process restore
per installed target. The full readback covers 12 native books and 18
original fills, with three inherited fill observations across the restores.
Each target passes 3,193 strict pure tests. The exact unchanged native
artifact and replacement core artifacts are recorded in the result.

The first installed live harness imported its helper from the wrong
directory. The six affected commands stopped before constructing an owner.
The corrected harness uses the same sealed requests and preserves those
receipts. The pure regression and cold readback use separate witness paths.

This covers the authored single-action foreign linear product and funding
sequence. General imported ownership, shared physical owner strategy and
package authority, broader product and FX combinations and native margin
execution remain OPEN. Nautilus stays opt-in owned stop. Legacy V2/V3
reproduction and the missing historical Rust boundaries retain their scope.
OHLC/OLHC are declared simulation paths. CI, release, push and default
promotion await approval.

## Terminal custody and scratch cleanup

The terminal host check removed only this run's inactive scratch.
The removed inventory contained 37,125,944 logical bytes in
3,502 files. Filesystem-wide available space
changed by -188,461,056 bytes during the measured interval. This observation includes
concurrent filesystem activity. Exact current artifacts, installed consumers,
original books and offline tooling remain available.
The second full protected read matched 485,663 paths.
It still recorded 15,988 inherited missing paths and
3 external changes. Those gaps remain visible
in both passes. Full inherited custody is OPEN.
The private `corrected-funded-fx-product-41/exit-custody.json` links the receipt.
