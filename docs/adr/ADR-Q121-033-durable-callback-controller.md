# ADR-Q121-033: Complete callback projection around native root restoration

Status: implemented candidate; source/installed controls pass; terminal custody governs adoption.

Extend the existing RustReactiveSessionAdapter with QBTBC001 controller bytes
around the unchanged native QBTBS001. The native owner remains authoritative
for balances, positions, basis, pending orders, funding, capacity and financial
work. Python retains command/source identities, reporting paths, callback events,
scheduled commands, reducers and its public owner namespace.

The Python projection uses a bounded4MiB data graph with an explicit record/enum
registry. Shared object references survive; cycles, unknown object types/imports,
nonfinite numbers and excessive resources are refused. Reusable compiler storage
is scratch: preserve capacity/counters, never serialize uninitialized contents.
Caller alpha is explicit opaque native caller state with its full independent
1MiB budget. No arbitrary pickle hooks or implicit strategy reconstruction.

Restoration is a fresh-owner factory. The caller supplies the original known
root and a trusted SHA256 of the complete original controller packet. Validate
the outer/component digests, graph and native inspection before construction;
use existing native root-bound restore; recover actual input columns and shared
prepared models. Reconcile account readouts, cursors, working orders, namespaces,
retention and history before returning the new owner. Do not restore in place,
mutate an existing live owner, replay inherited bars or consume its last step
again. A failed candidate is retained explicitly and is never returned as usable.

Full retained histories pass the existing passive accounting audit plus actual
fill/fee/turnover and retained funding-event checks at each bar. Omitted histories
remain omitted; their current native facts and explicit reducer state do not
become an invented automatic closed-outcome population. Input finalization,
observation, action completion and financial closure remain distinct.

QBTBC001 is not an authenticity signature for arbitrary rehashed metadata. Its
expected whole-packet digest must come from the original exported artifact;
native root identity and internal cross-checks supplement that custody. Native
QBTBS001 alone still does not reconstruct Python callback state.

The full general outcome/restore/native margin/partial/async/FX/hedge objective
remains required. Nonzero callback stream windows and general action/ownership
compositions are not certified by this first controller contract. Preserve all
old missing Rust boundaries, frozen legacy, opt-in Nautilus and declared paths.
No default promotion, CI, release or main arbitrage/orderbook/FFI phase.
