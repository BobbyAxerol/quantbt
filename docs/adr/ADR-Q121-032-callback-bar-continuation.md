# ADR-Q121-032: Callback input continuation and optional outcome retention

Status: accepted local opt-in contract; full correctness program remains open.

The existing RustReactiveSessionAdapter may opt into bounded bar input on a
pristine full prepared source starting at0. Its FullSession remains the sole
financial owner. Append prepares immutable market/calendar views and expanded
retention paths before native admission. Exact native receipts and copied native
columns must agree before the Python callback view is published. Admission does
not execute a bar; failed pre-admission leaves the previous callback view usable.
An error after admission preserves the actual receipt and poisons the adapter.

Retain pending commands, source identities, inventory/protection, history and
scalar accumulators across input generations. Common result reduction requires
all currently admitted bars to be processed, consumes the current owner market,
and exposes input receipts/finalization separately from economic completion.
Keep fixed-input automatic outcome/ambiguity bindings out of this new stream
until their own provenance contract is integrated. Reset detaches input control.

A native capacity-liquidation witness can have no pre-trigger outcome fill
count when automatic outcome capture was disabled. Live progress decoding must
preserve that absence while accepting committed reductions. Automatic outcome
source validation still refuses the missing original count. An independent
accounting audit may locate the forced suffix from a complete fill ledger only
after its population matches the actual observed native total; it records this
separate authority and leaves the native count unavailable.

The first controller does not restore complete Python callback state or support
nonzero source windows. Native checkpoint bytes alone do not restore strategy
state, command/source namespaces, callback caches, paths or score reducers.
These remain required extensions to this same adapter, not reasons to introduce
a second financial engine or replay an already completed account. Existing
fixed-tape windows, frozen legacy and declared OHLC/OLHC models retain scope.
No default promotion, CI or release is authorized by this ADR.
