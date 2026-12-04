# Financial Metric Source Join Admission

20November2026UTC; baseline `9e3168c`, under the
[completion authority](COMPLETION_EXECUTION_CONTRACT.md),
[16.7 plan](../../../upgrade/implement.md#q121-16-7) and linked guide15.I/37--43.
This continues R04: ordinary financial WFO measurement and report dispatches
must join their source task/window/request, without relabeling daily samples as
native execution bars or replaying completed optimizer studies.

## Source Contract
Keep the original financial ledger V1 class/layout/default JSON intact. Add a
composed opt-in V2 metric view only when a typed original neutral metric capture
is supplied; the existing `capture_actual_work(metrics=True)` supplies it.
Validate run/revision, complete source/task IDs, actual bridge/request relations,
context ancestry and alias origin. Retain unbound outer reports and explicit
incomplete/failed prefixes; do not infer absent tasks or source clocks.

Record actual canonical return inputs inside financial `_report`, after typed
observations exist and immediately before the existing MET reducer. Count is
the observed input sample support, not NAV rows, unique days, native loop visits
or completed math operations. Failed reduction retains its actual sample input
and failure; missing/invalid measurement without a reducer stays unavailable,
not a manufactured zero. Repeated reductions remain repeated work.

No change to NAV/TWR/Sharpe/annualization, native accounting, execution clocks,
Ridge, sampler, candidate ordering or default reports. The original ledger's six
counters and qualification flags remain unchanged; attached metric data is a
separate source-qualified view, not automatic whole-study attestation. Capture
off must not inspect inputs or sample counts. Foreign identities fail closed.

## Qualification And Resources
This registration admits source/cold work only: focused round-trip/ownership,
forged/missing/ambiguous context, parent/binding, failure/capacity, source-laziness
tests; existing financial ledger/work/metric tests; actual original MET reducer
on synthetic NAV evidence where feasible, with SDK/account/native/optimizer
execution blocked. Use exact namespace qualification honestly, not an installed
or native caller claim. Actual native/public integration needs a separate finite
admission after source gates, prepared in the same continuing goal.

Hard stop2026-11-20 09:45UTC; commands<=600s cumulative including publication,
each<=120s; one worker/thread/RSS512MiB. Scratch<=64MiB, retained<=48MiB plus
16MiB publication/Git forecast, disk>=5GiB plus remaining128MiB; available RAM
>=512MiB and>=10,000inodes. No finance/JIT/build/network/CI/release. Preserve
preimages and every original FAIL/cost; use narrow documented successors only.

Cleanup only the ignored inactive lane scratch
`.maturin/q121-16-7/attempt-001/financial-metric-join-01/scratch`, after host
PID/FD/maps checks and two full protected hash passes. Keep source/artifacts,
historical outputs, data/alphas, interpreter/offline dependencies. Parent custody:
`portfolio-bound-public-01/publication/final-protected-delta.json`.
