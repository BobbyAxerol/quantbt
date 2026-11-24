# Funded Reset: One Bounded Rust Control

24 November 2026 UTC. Under the continuing
[completion contract](COMPLETION_EXECUTION_CONTRACT.md) and
[Q121-16.7/16.8](../../../upgrade/implement.md#q121-16-8). The separate source
review admission does not authorize this runtime; this prospective admission
uses the owner's standing recommendation auto-approval, without resetting any
prior grant. No new phase, algorithm or financial convention is introduced.

## Exact Missing Assertion And Contract

R121-07 has actual final dictionary/typed liquidation-reset/tiny and exception
witnesses. A current native unit separately exercises nonzero funding before
reset, but does not compare its post-reset tiny run to fresh. Add exactly one
external Rust integration test against unchanged `quantbt-engine` public APIs.
No SDK/Rust production/test source is edited and no extension wheel is rebuilt.

Two engine owners and three epochs: a dirty32-bar churn run on one64-bar
immutable market, then a same-owner four-bar tiny run after reset, compared with
one fresh owner's identical four bars. The dirty run must have actual nonzero
funding, partial liquidity and pending orders before reset. The tiny run must
also pay nonzero funding and incur both entry/exit fees, ending flat. Compare
all financial scalars, position/fill/event/order projections at every tiny bar,
and independently check final NAV from initial10,000 minus fees and funding.
Epoch/reset counters are diagnostics, not falsely equated across owner histories.

Freeze prices at100 with OHLC90/110, volume1, participation50%, fee0.0002,
funding0.001 at positive even bars, leverage5 and MM0.005. Tiny entry/exit0.25
at next-open: two fills, total fees0.01, funding0.025, terminal NAV9,999.965.
Funding observes existing engine clocks, not a new settlement convention.
`FullSession` and the selected cost model are deterministic and have no RNG;
this control does not claim arbitrary scenario/global RNG reset coverage.
The tiny comparison is a four-bar prefix, not completion of the64-bar source.

## Gated Execution And Resources

Keep source hash map before code validation/build; use an isolated external
Cargo manifest and target, offline only. First compile with `--no-run`, one
job/thread, then resolve the exact binary from Cargo's JSON artifact output.
Only if compile/source/resource gates pass execute that binary once, selecting
the exact single test and one test thread. No automatic account or test retry;
unexpected financial failure is retained and stops the lane.

New wall window at most30minutes from first execution and never beyond
02:30:25UTC. Build at most600seconds; control at most120seconds; combined
commands at most900seconds. RSS at most2GiB, RAM available at least512MiB.
Scratch at most512MiB, retained at most8MiB, initial disk reserve5GiB plus
1GiB conservative whole forecast. Full control stdout at most64KiB, checked
without truncating or dropping any field. Source/native artifacts unchanged;
no Python account, optimizer, fit, wheel build/install, network, CI or release.

## Custody And Scope Of Result

Ignored lane: `.maturin/q121-16-8/attempt-002/funded-reset-control-01`.
Retain source, lockfile, input/expected roster, exact compile artifact identity,
complete stdout and elapsed/RSS/work receipts before assertions. Inventory
and host-check only the isolated Cargo scratch target before deletion; retain
all old artifacts, targets, source and evidence. A scoped successful control
closes this named active-funding/eligibility composition, not all owner families
or unimplemented stochastic execution. Preserve prior partial and FAIL receipts.
