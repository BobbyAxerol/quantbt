# Reactive Callback Window And Metric-Horizon Admission

19 November 2026 UTC; baseline `cebd2cd`, continuing approved
[P0--P3](../../../upgrade/implement.md#q121-16-7-execution-p0-p3),
[Q121-15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15)
and [acceptance](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan).

## Contract Before Source Changes

Prepared callback windows are fresh/reset-flat accounts on `[start,end)` of the
existing immutable market. Do not execute callbacks, funding, fills or accounting
in the preceding preload or following suffix. Strategies keep absolute source
bar/timestamp coordinates and may use declared causal prefix features; that is
not permission to read future outcomes. Initialize and the first on-bar callback
occur at `start` after its opening account observation. Commands become eligible
at the next bar. End-close/finalize intents remain nonexecutable audit facts;
never execute at the next row merely because it exists in the parent tape.
Do not flatten positions or cancel live protection implicitly at the boundary.

Reuse the current Python/Rust account owners. Native full-session fresh seeks
already exist for numeric WFO; expose the same pristine-account operation with
a versioned callback-window capability, not a second account. Older wheels
reject requested non-full callback windows before creating their account.
Keep immutable market data shared. Retained paths allocate only window length;
public/scalar results use the requested index, while callback and ledger bars
remain explicitly absolute source coordinates, like existing numeric windows.
Liquidation bar on the public result is window-local, with its absolute source
bar retained separately. Full-range calls retain their established coordinates.

Non-full legacy callbacks require single-pass/no hidden replay and the prepared
permission for public results. Numeric R1/R2/R3 routes remain unchanged. This
does not auto-enable a new optimizer, WFO strategy family or deployed account
continuity policy: reset-flat counterfactual windows are not continuous trading.

## Suspected Defects To Reproduce First

The callback loop currently breaks at liquidation: dense arrays retain the
requested zero-equity tail, but scalar online moments may omit it. If confirmed,
continue recording committed zero-account marks through the requested horizon,
without more strategy callbacks or orders. Preserve the metric formulas and
declare the corrected sample-completion contract; do not claim unchanged
historical scalar bankruptcy scores or silently reuse their scientific receipts.

The loop also checks `max_fills` against retained ledger length, potentially
ignoring actual fills in scalar mode. If confirmed, check the account's real
counter after each committed step. An exception/cancellation must retain the
actual partial owner and original error, not rerun or fabricate a complete run.
No margin, fee, funding, liquidation predicate or order-priority relaxation.

## Gates And Evidence

Before patching financial source: at most four tiny baseline Python account
invocations, complete outputs saved first, to retain the liquidation-population
and fill-budget counterexamples. Source/pure/negative tests and architecture
precede native qualification. Reuse unchanged engine/execution evidence by exact
source/binary/log dependencies; run affected FFI nodes fresh. One completed
default native wheel, RECORD/origin/capability qualification, then at most64 tiny
Python/native runtime accounts (including expected exceptions). Count each
invocation and preserve committed outputs/prefix before assertions.

Controls span V2/V3/V4, Python/native, scalar/public, full/window/one-bar,
absolute callback schedules, causal suffix mutation, permissible preload,
end intents, margin/liquidation/funding, actual fill budgets, cancellation,
candidate/reset isolation, and prepared endpoint scoring/audit. Compare cold
segments with declared coordinate offsets, not an optimizer/study rerun.
Bankruptcy-tail statistics get independent full-horizon expected values.

## Resources And Cleanup

Planning began19November2026 10:05:38UTC; hard stop12:05:38UTC. At most2,400
guarded commandseconds,900/command; one numeric/financial worker. Source RSS
512MiB, Rust/native2GiB, RAMavailable512MiB, scratch3GiB, retained128MiB plus
8MiBpublication; disk reserve5GiB plus whole3,208MiB forecast and10,000inodes.
Lane `.maturin/q121-16-7/attempt-001/reactive-callback-window-01/`.
Only registered inactive scratch may be cleaned after host PID/FD/maps checks
and two full protected hash passes. Preserve all sources, packets, binaries,
wheel, preimages, failures and costs. No private alpha/data download, optimizer,
study, CI/push/release or automatic16.8 acceptance. New real financial failures
stop their execution lane; no account retry or threshold retuning.

## Opening-Observation Correctness Successor

Independent review after the first64 runtime invocations found a distinct
callback-visible mismatch: a nonzero fresh chronological start on a funding
boundary executes a zero settlement in Rust, while Python emits only the
opening observation. Fix this in the same native chronology state: remember
the fresh opening bar, seed its validated close marks, reject its commands,
skip financial phases there and restore this rule on reset. Ordinary later
funding remains active. Legacy full-range start0 and numeric V2/V3 are unchanged.

The in-scope auto-approval admits one bounded successor: at most one additional
default wheel (two total), affected engine/execution/FFI library regression,
then66 current-source clinical invocations, including two new event-sensitive
funding-opening cases. The earlier64 are historical, not certified under the
changed engine. Requalification is due source invalidation, not retry of a failed
financial outcome. Aggregate runtime130 plus baseline4; no optimizer or study.
Original hard stop12:05:38UTC,2,400commandseconds,all RSS/disk/output caps stay;
all original PASS/FAIL/costs retained. Core/default/venue fidelity is not expanded.
