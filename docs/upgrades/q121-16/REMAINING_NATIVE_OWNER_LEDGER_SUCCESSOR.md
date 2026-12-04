# Native Owner Source - Ledger Scope Successor

17 November 2026 UTC. First pure command retained 462 PASS / 1 FAIL. The new
generic row was parsed correctly, but reconciliation still marked non-target
routes unsupported in its separate scope check. No native, account, compiler
or optimizer ran. Original log/JUnit/seal and costs remain immutable.

Correct that one support check to the explicit route/unit registry already
used by the native counter consumer; do not accept unknown routes or mismatched
units. Preserve tested source preimages and seal a successor, not the old seal.
The four test modules contain unchanged 462 successful nodes; reuse them from
the original JUnit and run the failed node plus previously unexecuted nodes.
The changed reconciliation check additionally invalidates any prior successful
ledger-module nodes: run all ledger nodes against the corrected consumer.
Parser/bridge/capture PASS outside that module remain reusable after source
dependency comparison. Architecture precedes offline Rust qualification.

Controller-only correction: choose a named create-only successor seal through
an explicit environment variable; do not overwrite historical `seal.json`.
Every command still checks the entire selected source inventory and original
1,200-second cumulative cap / 14:48:28 UTC hard stop. No cap, accounting,
output field, financial request or margin gate change; no native account,
wheel build, optimizer, network or CI/release. New failures stop for diagnosis.

## Offline Compile Successor

The first Rust command stopped at compile: the new request test tried to format
`NativeExecutionResultV1`, which deliberately has no Debug implementation.
No test binary or financial fixture executed in that command. Preserve its
18.499119 seconds, source seal and complete compiler log. Correct only the test
comparison to cover each existing provenance field/header plus the complete
profile output and workload audit, using their existing contracts. Do not add
a production derive or omit output fields to satisfy compilation. Preserve its
preimage, seal a successor and resume the still-unexecuted Rust roster after
architecture; pure Python nodes are unchanged and reused. Budgets/deadline,
accounting, runtime requests and output caps remain unchanged.

## Terminal NaN Comparator Successor

The next command compiled, then engine tests retained 513 PASS / 2 FAIL.
Both new off/on tests failed solely because derived PartialEq treats the same
unavailable terminal quantity/price NaN as unequal. Complete diagnostic outputs
are retained. Correct the test comparator: compare all four terminal floating
arrays by `to_bits()` first, then normalize only those already-proven identical
arrays in temporary clones and apply the existing whole-output equality.
No production equality, mask, NaN, financial output or tolerance is changed.
Run only the two invalidated nodes; unchanged domain/engine PASS are reused,
and execution tests not reached by Cargo must still run. Keep all failures and
costs within the original grant. This is not an account/study replay.

The comparator successor itself stopped at compile: one call was applied to
the dynamic `(output, count)` tuple instead of the static off/on pair. Preserve
that source/log/8.388107 seconds. Correct only these call sites: static and
liquidation use the full-output comparator, dynamic retains its existing tuple
equality. No financial or production change; no tests executed in this attempt.
Run the affected static/dynamic/liquidation nodes after sealing again.

Execution tests retained 61 PASS / 1 FAIL. The new dynamic request fixture
reused a next-open static template, while that portfolio route explicitly
requires next-bar-close. The constructor rejected it before execution, as
required. Correct only that test template to the route's existing explicit
contract; do not weaken validation. Preserve source/log/cost, seal and run
only the failed dynamic request node. The other 61 execution nodes, including
all 12 intrabar tests, stay valid and are reused unchanged.

The first FFI compile stopped before any FFI test: its target-transport route
name formatter was non-exhaustive after the two additive route enum variants.
Add the two explicit string mappings to that formatter only. Target-runtime
bindings still accept their original two request types; this does not promote
generic/intrabar into the target-specific WFO transport or change any scorer.
Keep the 66.123007-second compile failure, seal the narrow successor and compile
the still-unqualified FFI test binary; all domain/engine/execution sources and
their valid witnesses remain unchanged. No Python native account or wheel build.
